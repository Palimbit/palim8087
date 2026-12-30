# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exact reachability of low fields at F2XM1 factor boundaries.

Arbitrary replacement over-approximates every deterministic retained-state
rule limited to these fields. Reachability is not a proposed hardware rule.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'verification'), str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator
from check_f2xm1_factor_transfers import SCALE, integer, quant, packet


def replacements(value, bits, direction):
    drop = value.bit_length()-68
    assert drop >= 0 and value % (1 << drop) == 0
    word = value >> drop
    low = word & ((1 << bits)-1)
    prefix = word ^ low
    for field in range(1 << bits):
        if direction == 'delete' and field & ~low:
            continue
        if direction == 'insert' and low & ~field:
            continue
        yield (prefix | field) << drop


def reachable(n, d, decisions, bits, direction, scope):
    states = {n}
    transitions = 0
    max_states = 1
    if scope.startswith('entry-and-'):
        states = set(replacements(n, bits, direction))
    sizes = [len(states)]
    for j, i in enumerate(reversed(decisions)):
        nxt = set()
        for state in states:
            assert state % (1 << i) == 0 and d % (1 << i) == 0
            fresh = quant(state+((state+d) >> i), 68, 'floor')
            if scope.endswith('all-outputs') or j+1 < len(decisions):
                nxt.update(replacements(fresh, bits, direction))
            else:
                nxt.add(fresh)
            transitions += 1
        states = nxt
        assert states and len(states) < 20000
        max_states = max(max_states, len(states))
        sizes.append(len(states))
    return states, transitions, max_states, sizes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    source = ROOT/'evidence/f2xm1-residual-pair-observations.json'
    c = json.loads(source.read_text())
    assert c['capture_checks_passed'] and c['frozen_before_capture']
    for path, digest in c['source_git_lf_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest
    rows = []
    reference_checks = 0
    rational_field_checks = 0
    for pair in c['pairs']:
        r, q = m.reduction(int(pair['angle'], 16))
        assert list(q) == pair['decisions'] and q
        n = m.quantize(r, 64, 'nearest')
        d = denominator(n)
        ni, di = integer(n), integer(d)
        initial_n = ni
        for i in reversed(q):
            n = m.quantize(n+(n+d)/(1 << i), 68, 'floor')
            ni = quant(ni+((ni+di) >> i), 68, 'floor')
            assert m.F(ni, 1 << SCALE) == n
            reference_checks += 1
            unit = m.F(2) ** (m.exponent_of(n)-67)
            for bits in range(5):
                base = m.quantize(n, 68-bits, 'floor')
                expected = [base+j*unit for j in range(1 << bits)]
                actual = [m.F(v, 1 << SCALE) for v in replacements(ni, bits, 'arbitrary')]
                assert actual == expected
                rational_field_checks += len(expected)
        assert packet(ni, di) == pair['predicted_original']
        assert (initial_n >> (initial_n.bit_length()-68)) & 15 == 0
        rows.append(dict(angle=pair['angle'], expected=pair['previous_result'],
                         baseline=pair['predicted_original'], n=initial_n, d=di, q=q, final=ni,
                         exact_residual=integer(r)))
    assert len(rows) == 440
    failures = [r for r in rows if r['baseline'] != r['expected']]
    assert len(failures) == 21
    higher = [r for r in failures if int(r['baseline'], 16) > int(r['expected'], 16)]
    lower = [r for r in failures if int(r['baseline'], 16) < int(r['expected'], 16)]
    assert len(higher) == 17 and len(lower) == 4
    scores = []
    diagnostic = {r['angle']: dict(angle=r['angle'], decisions=list(r['q']),
                  expected=r['expected'], baseline=r['baseline'], boundary_reachability=[])
                  for r in failures}
    transitions = 0
    monotone_checks = 0
    nesting_checks = 0
    max_states = 0
    for scope in ['between', 'entry-and-between', 'all-outputs', 'entry-and-all-outputs']:
        previous = {}
        for bits in range(5):
            for direction in ['delete', 'insert', 'arbitrary']:
                unreachable = []
                reachable_failures = []
                for r in rows:
                    states, count, peak, sizes = reachable(r['n'], r['d'], r['q'], bits, direction, scope)
                    transitions += count
                    max_states = max(max_states, peak)
                    assert r['final'] in states
                    key = (r['angle'], direction)
                    if bits:
                        assert previous[key] <= states
                        nesting_checks += 1
                    previous[key] = states
                    if direction == 'delete':
                        assert max(states) <= r['final']
                        monotone_checks += 1
                    elif direction == 'insert':
                        assert min(states) >= r['final']
                        monotone_checks += 1
                    outputs = {packet(v, r['d']) for v in states}
                    possible = r['expected'] in outputs
                    if not possible:
                        unreachable.append(r['angle'])
                    if r['angle'] in diagnostic:
                        if possible:
                            reachable_failures.append(r['angle'])
                        diagnostic[r['angle']]['boundary_reachability'].append(
                            dict(scope=scope, bits=bits, direction=direction, reachable=possible,
                                 final_states=len(states), state_counts=sizes,
                                 output_min=min(outputs), output_max=max(outputs)))
                scores.append(dict(scope=scope, bits=bits, direction=direction,
                                   reachable_inputs=len(rows)-len(unreachable),
                                   reachable_of_21=len(reachable_failures), unreachable=unreachable))
    # Diagnose any witness outside even arbitrary post-factor low4 state.
    # These are necessary entry freedoms, NOT a per-argument correction rule.
    excluded = next(s['unreachable'] for s in scores if s['scope'] == 'all-outputs'
                    and s['bits'] == 4 and s['direction'] == 'arbitrary')
    entry_witnesses = []
    for r in rows:
        if r['angle'] not in excluded:
            continue
        unit = 1 << (r['n'].bit_length()-68)
        accepted = []
        for field in range(16):
            states, *_ = reachable(r['n']+field*unit, r['d'], r['q'], 4, 'arbitrary', 'all-outputs')
            if r['expected'] in {packet(v, r['d']) for v in states}:
                accepted.append(field)
        states, *_ = reachable(r['exact_residual'], r['d'], r['q'], 4, 'arbitrary', 'all-outputs')
        exact_entry_possible = r['expected'] in {packet(v, r['d']) for v in states}
        plain, *_ = reachable(r['exact_residual'], r['d'], r['q'], 0, 'arbitrary', 'all-outputs')
        entry_witnesses.append(dict(angle=r['angle'], decisions=list(r['q']), accepted_entry_low4=accepted,
            exact_residual_delta_in_N68_units=str(m.F(r['exact_residual']-r['n'], unit)),
            exact_residual_entry_with_free_outputs_reachable=exact_entry_possible,
            exact_residual_entry_plain_result=packet(next(iter(plain)), r['d']),
            qualification='D still computed from RNE64 residue. Accepted entry fields only witness reachability with independently arbitrary later low4 fields; no uniform deterministic control inferred.'))
    sources = ['tools/check_f2xm1_interfactor_state.py', 'tools/check_f2xm1_factor_transfers.py',
               'verification/f2xm1_short_product_reference.py', 'verification/f2xm1_reconstruction_words_reference.py',
               'verification/f2xm1_reconstruction_reference.py', 'verification/f2xm1_reciprocal_seed_reference.py',
               'verification/f2xm1_seed_constraints.py', 'verification/f2xm1_reference.py',
               'verification/f2xm1_tiny_interval_reference.py', 'verification/tangent_seed_reference.py',
               'verification/load_reference.py', 'verification/rounding_reference.py']
    single = [dict(angle=r['angle'], factor=r['q'][0], expected=r['expected'], baseline=r['baseline'])
              for r in failures if len(r['q']) == 1]
    result = dict(schema='palim8087-f2xm1-interfactor-state-v1', passed=True, inputs=len(rows),
                  original_discrepancies=len(failures), above_software=[r['angle'] for r in higher],
                  below_software=[r['angle'] for r in lower], single_factor_discrepancies=single,
                  profiles=len(scores), scores=scores, diagnostics=list(diagnostic.values()),
                  entry_witnesses=entry_witnesses,
                  transitions=transitions, peak_states=max_states, rational_reference_checks=reference_checks,
                  rational_field_checks=rational_field_checks,
                  monotonicity_checks=monotone_checks, nesting_checks=nesting_checks,
                  source_git_lf_sha256={s: hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources},
                  input_receipts_sha256={str(source): hashlib.sha256(source.read_bytes()).hexdigest()},
                  native_capture=False, original_controls_qualified=False, RTL_changed=False,
                  qualified_fix_selected=False,
                  qualification='Exact finite reachability, fixed D/reducer/short seed and normalized floor68 recurrence. Low k=0..4 bits can vary independently at permitted boundaries; no deterministic control selected. Between excludes seed entry and final transfer; entry-and-between includes initial low-field replacement; all-outputs includes final replacement but not entry; entry-and-all-outputs includes both. Initial N64 has four zero low bits; replacing them does not enforce an external RNE seed cell. Nonempty reachability is not a native rule or numerical pass. Arbitrary replacements are a superset of stateful rules confined to these fields, not all possible GRS semantics.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(profiles=len(scores), single_factor_failures=len(single), peak_states=max_states,
                         transitions=transitions, scores=[s for s in scores if s['bits']==4])))


if __name__ == '__main__':
    main()
