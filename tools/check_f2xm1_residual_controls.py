# SPDX-License-Identifier: GPL-3.0-or-later
"""Own paired PC/RC audit and seed-independent factor-contribution bound."""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_tiny_precision_reference import evaluate as tiny
from f2xm1_residual_pair_reference import seed_prediction

GAMMA = 1-m.F(1,1 << 23)


def literal(raw):
    assert 0 < raw >> 64 < 32767
    return m.F(raw & ((1 << 64)-1))*m.F(2)**((raw >> 64)-16383-63)


def contribution(decisions):
    product = m.F(1)
    for i in decisions:
        product *= 1+m.F(1,1 << i)
    # Any order, nonnegative initial seed, correct per-step/final rounding
    # at p>=24 and arbitrary exact common positive N/D rescaling.
    return GAMMA**(len(decisions)+1)*(product-1)


def rounded(v,bits,mode):
    if mode != 'odd':
        return m.quantize(v,bits,mode)
    unit = m.F(2)**(m.exponent_of(v)-bits+1)
    word,tail = divmod(v,unit)
    return (int(word) | int(bool(tail)))*unit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a = p.parse_args(); out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    current_path = ROOT/'evidence/f2xm1-residual-controls.json'
    originals_path = ROOT/'evidence/f2xm1-control-witnesses.json'
    c = json.loads(current_path.read_text()); original = json.loads(originals_path.read_text())
    assert c['capture_checks_passed'] and c['frozen_before_capture']
    keys = ['angle','pc','rc','cw','PC3_same_RC_baseline','external_domain']
    plan = [{k:r[k] for k in keys} for r in c['results']]
    assert hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest() == c['plan_sha256']
    sources = dict(c['source_git_lf_sha256'])
    for s,h in sources.items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() == h
    for s,h in c['input_receipts_sha256'].items():
        assert hashlib.sha256(Path(s).read_bytes()).hexdigest() == h
    rows = c['results']; lookup = {(r['angle'],r['pc'],r['rc']):r for r in rows}
    prior = {(r['angle'],r['pc'],r['rc']):r for r in original['results']}
    assert len(rows) == len(lookup) == 336 and len(c['selected_pairs']) == 28
    stats = []; tiny_checks = ordinary_checks = 0
    for domain,pc in itertools.product(['ordinary','tiny'],[0,2,3]):
        selected = [r for r in rows if r['external_domain'] == domain and r['pc'] == pc]
        angles = {r['angle'] for r in selected}
        varying = sum(len({lookup[s,pc,rc]['result'] for rc in range(4)}) > 1 for s in angles)
        noncanonical = sum(not int(r['result'],16) & (1 << 63) for r in selected)
        stats.append(dict(domain=domain,pc=pc,angles=len(angles),observations=len(selected),
                          RC_varying_angles=varying,nonzero_exponent_without_integer_bit=noncanonical))
        for r in selected:
            if domain == 'tiny':
                expected = tiny(int(r['angle'],16),r['rc'],pc)
                assert not expected['unsupported'] and f'{expected["data"]:020X}' == r['result']
                tiny_checks += 1
            elif pc == 3:
                assert seed_prediction(int(r['angle'],16)) == r['result']
                ordinary_checks += 1
    assert tiny_checks == 72 and ordinary_checks == 88
    assert sum(r['pc'] == 3 and r['same_as_PC3'] for r in rows) == 112
    cases = []; checks = local_checks = final_checks = 0
    for pair in c['selected_pairs']:
        q = pair['decisions']; lower = contribution(q)
        # Independent local quantizers and changing N/D scales exercise the
        # bound; the algebraic derivation, not these finite seeds, covers all.
        orders = [list(reversed(q)),list(q),list(q[1:])+list(q[:1])]
        for order,seed,bits,mode in itertools.product(orders,[m.F(0),m.F(1,1 << 100),m.F(1,1 << 16),m.F(1)],
                                                     [24,53,64,68],['floor','nearest','ceil','odd']):
            n,d = seed,m.F(1); product = m.F(1)
            for j,i in enumerate(order):
                scale = [m.F(1),m.F(3),m.F(1,3),m.F(17,16)][j % 4]
                n *= scale; d *= scale
                exact = n+(n+d)/(1 << i)
                n = rounded(exact,bits,mode)
                assert n >= GAMMA*exact
                product *= 1+m.F(1,1 << i)
                assert n/d >= GAMMA**(j+1)*(product-1)
                local_checks += 1
            final = rounded(n/d,bits,mode)
            assert final >= GAMMA*n/d and final >= lower
            checks += 1; final_checks += 1
        by_PC = []
        for pc in [0,2,3]:
            response = prior[pair['angle'],pc,0]
            raw = int(response['result'],16)
            normal = bool(raw & (1 << 63))
            value = literal(raw)
            by_PC.append(dict(pc=pc,result=response['result'],normal_encoding=normal,
                              value=str(value),below_bound=normal and value < lower,
                              gap=str(max(m.F(0),lower-value)) if normal else None))
        cases.append(dict(angle=pair['angle'],residual_input=pair['residual_input'],decisions=q,
                          factor_only_lower_bound=str(lower),PC_results=by_PC))
    exclusions = []
    for pc in [0,2,3]:
        excluded = [case['angle'] for case in cases if next(r for r in case['PC_results'] if r['pc'] == pc)['below_bound']]
        noncanonical = [case['angle'] for case in cases if not next(r for r in case['PC_results'] if r['pc'] == pc)['normal_encoding']]
        exclusions.append(dict(pc=pc,below_factor_contribution=excluded,noncanonical_original_results=noncanonical))
    assert [len(s['below_factor_contribution']) for s in exclusions] == [0,10,0]
    # Current native-test delivery already contains every original/residue CW.
    delivery_path = ROOT/'evidence/dos-campaign-f2xm1-residual-pairs.json'
    delivery = json.loads(delivery_path.read_text()); directory = Path(delivery['delivery_directory'])
    manifest_path = directory/'manifest.json'; manifest = json.loads(manifest_path.read_text())
    present = {(v['stack80'][0],v['cw']) for mod in manifest['modules'] if mod['kind'] == 'suite'
               for v in mod['cases'] if len(v['code']) == 1 and v['code'][0].replace(' ','').lower() == 'd9f0'
               and len(v['stack80']) == 1}
    assert all((r['angle'],r['cw']) in present for r in rows+original['results'])
    for name,h in delivery['delivery_sha256'].items():
        assert hashlib.sha256((directory/name).read_bytes()).hexdigest() == h
    for s in ['tools/check_f2xm1_residual_controls.py','verification/f2xm1_tiny_precision_reference.py',
              'verification/f2xm1_tiny_interval_reference.py']:
        h = hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        assert s not in sources or sources[s] == h
        sources[s] = h
    inputs = [current_path,originals_path,delivery_path,manifest_path]
    result = dict(schema='palim8087-f2xm1-residual-control-analysis-v1',passed=True,
                  residual_observations=336,original_observations=336,PC3_replays=112,PC3_replays_stable=True,
                  changed_residual_PC_observations=sum(not r['same_as_PC3'] for r in rows),
                  residue_stats=stats,unchanged_tiny_profile_checks=tiny_checks,ordinary_PC3_short_seed_checks=ordinary_checks,
                  bound_minimum_precision=24,bound_gamma=str(GAMMA),bound_cases=cases,exclusions=exclusions,
                  bound_executions=checks,local_rational_checks=local_checks,final_rational_checks=final_checks,
                  prepared_F2XM1_observations=672,current_delivery_files_verified=len(delivery['delivery_sha256']),
                  current_DOS_suite=manifest['suite_id'],source_git_lf_sha256=sources,
                  input_receipts_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
                  native_capture=False,original_controls_qualified=False,RTL_changed=False,
                  qualification='Ten normal PC2 software outputs lie below the factor-only lower bound for any nonnegative seed, any order of the fixed own-model factors, arbitrary exact common positive N/D rescaling, one correct rounding after each complete factor update and one final rounding at precision>=24, with normalized arithmetic without exponent limits. Additional intermediate losses, exponent-limit effects, other reduction, negative seed, different arithmetic/scales or software artifacts are outside this family. This does not identify a native PC-sensitive factor mask or prove standalone/internal seed equivalence. Twenty-one PC3/RC0 discrepancies remain open; no profile selected.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(stats=stats,tiny_checks=tiny_checks,ordinary_checks=ordinary_checks,
                         below_bound=[len(e['below_factor_contribution']) for e in exclusions],
                         bound_executions=checks,local_checks=local_checks,final_checks=final_checks)))


if __name__ == '__main__':
    main()
