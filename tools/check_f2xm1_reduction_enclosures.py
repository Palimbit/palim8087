# SPDX-License-Identifier: GPL-3.0-or-later
"""Own interval reduction with all rounding directions; not native controls."""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from check_f2xm1_residual_controls import contribution,literal


def enclosure(value,bits):
    return m.quantize(value,bits,'floor'),m.quantize(value,bits,'ceil')


def reduce_outer(value,table,bits,rounded_logs):
    states = {():enclosure(value,bits)}
    branches = 0
    peak = 1
    for index,log in table:
        ll,lh = enclosure(log,bits) if rounded_logs else (log,log)
        new = {}
        for mask,(rl,rh) in states.items():
            if rl <= lh:
                # A skipped branch can retain only residual<=some table value.
                new[mask] = (rl,min(rh,lh))
            if rh > ll:
                # Closed outer lower endpoint retains even strict-comparison ties.
                low,high = max(m.F(0),rl-lh),rh-ll
                new[mask+(index,)] = (enclosure(low,bits)[0],enclosure(high,bits)[1])
            branches += 1
        assert new and all(lo <= hi for lo,hi in new.values())
        states = new
        peak = max(peak,len(states))
    return states,branches,peak


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a = p.parse_args(); out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    observations = ROOT/'evidence/f2xm1-control-witnesses.json'
    paired = ROOT/'evidence/f2xm1-residual-controls.json'
    c = json.loads(observations.read_text()); pairs = json.loads(paired.read_text())['selected_pairs']
    lookup = {(r['angle'],r['pc'],r['rc']):r for r in c['results']}
    table = [(v['index'],m.F(v['word']+1,1 << (66+v['index']))) for v in m.constants()]
    scores = []; checks = branches = peak = 0
    for bits,round_logs in itertools.product([24,53,64],[False,True]):
        cases = []
        for pair in pairs:
            raw = int(pair['angle'],16); x = m.decode(raw)
            states,count,maximum = reduce_outer(x,table,bits,round_logs)
            branches += count; peak = max(peak,maximum)
            # All higher precisions must also fit within this outer reduction.
            for actual_bits,imode,smode,lmode in itertools.product([bits,67],['floor','nearest','ceil'],
                                                                   ['floor','nearest','ceil'],
                                                                   ['floor','nearest','ceil'] if round_logs else ['floor']):
                r = m.quantize(x,actual_bits,imode); decisions = []
                for i,log in table:
                    l = m.quantize(log,actual_bits,lmode) if round_logs else log
                    if r > l:
                        r = m.quantize(r-l,actual_bits,smode); decisions.append(i)
                assert tuple(decisions) in states
                lo,hi = states[tuple(decisions)]
                assert lo <= r <= hi
                checks += 1
            # Lowest possible positive reconstruction contribution across all
            # enclosed masks; seed is unrestricted nonnegative, not observed seed.
            bound = min(contribution(mask) for mask in states)
            targets = []
            for pc in [0,2,3]:
                answer = lookup[pair['angle'],pc,0]['result']; result = int(answer,16)
                normal = bool(result & (1 << 63))
                targets.append(dict(pc=pc,result=answer,normal_encoding=normal,
                                    excluded=normal and literal(result) < bound))
            cases.append(dict(angle=pair['angle'],possible_masks=[list(mask) for mask in states],
                              residual_outers=[dict(mask=list(mask),lower=str(v[0]),upper=str(v[1])) for mask,v in states.items()],
                              minimum_reconstruction_bound=str(bound),targets=targets))
        excluded = {str(pc):[case['angle'] for case in cases if next(t for t in case['targets'] if t['pc']==pc)['excluded']]
                    for pc in [0,2,3]}
        scores.append(dict(minimum_reduction_precision=bits,table_rounding_allowed=round_logs,
                           excluded_original_PC_results=excluded,cases=cases))
    sources = dict(json.loads(paired.read_text())['source_git_lf_sha256'])
    for s in ['tools/check_f2xm1_reduction_enclosures.py','tools/check_f2xm1_residual_controls.py',
              'verification/f2xm1_tiny_precision_reference.py','verification/f2xm1_tiny_interval_reference.py']:
        h = hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        assert s not in sources or sources[s] == h
        sources[s] = h
    for s,h in sources.items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() == h
    result = dict(schema='palim8087-f2xm1-reduction-enclosures-v1',passed=True,inputs=len(pairs),families=len(scores),
                  scores=scores,deterministic_inclusion_checks=checks,interval_state_visits=branches,peak_states=peak,
                  source_git_lf_sha256=sources,
                  input_receipts_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in [observations,paired]},
                  native_capture=False,original_controls_qualified=False,RTL_changed=False,new_numeric_profile_selected=False,
                  qualification='Own generated ceil67 logs and strict positive subtraction reducer, input/log/subtraction rounding in any direction at precision>=24/53/64, normalized without exponent limits. Closed branch outers over-approximate correlated states. Final seed-independent reconstruction bound assumes one correct24+-bit rounding per complete positive factor update/final, no additional intermediate losses. Exclusions apply to this mathematical family, not all algorithms or native PC-sensitive controls. No new capture or table bits selected; twenty-one PC3/RC0 discrepancies remain open.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(checks=checks,peak_states=peak,scores=[dict(bits=s['minimum_reduction_precision'],round_logs=s['table_rounding_allowed'],
                         excluded={pc:len(v) for pc,v in s['excluded_original_PC_results'].items()}) for s in scores])))


if __name__ == '__main__':
    main()
