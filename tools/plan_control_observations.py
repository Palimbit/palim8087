# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate compiled control probes and prepare a bounded native capture plan.

No status/pin values from this plan are original-chip expected answers.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(manifest):
    cases = [(module['tag'], c) for module in manifest['modules']
             for c in module.get('cases', []) if c['group'] == 'IEM']
    expected = {}
    for fault, flag in [('zero-divide', 2), ('invalid', 0)]:
        for state, cw in [('pending-IEM1', 0x3ff ^ (1 << flag)),
                          ('masked-IEM1', 0x3ff), ('masked-IEM0', 0x37f)]:
            for action, opcode in [('FNDISI', b'\xdb\xe1'), ('NOP', b'\x90\x90'),
                                   ('FNCLEX', b'\xdb\xe2'), ('FNINIT', b'\xdb\xe3')]:
                expected[f'{fault}-{state}-{action}'] = (cw, b'\xd8\xf1', opcode)
    for iem, cw in [(0, 0x37f), (1, 0x3ff)]:
        for action, opcode in [('FNDISI', b'\xdb\xe1'), ('FNENI', b'\xdb\xe0'), ('NOP', b'\x90\x90')]:
            expected[f'quiet-IEM{iem}-{action}'] = (cw, b'\x90\x90', opcode)
    assert len(cases) == 30 and {c['name'] for _, c in cases} == set(expected), 'control inventory'
    rows = []
    for tag, c in cases:
        cw, instruction, action = expected[c['name']]
        code = bytes.fromhex(c['compiled_code_le'])
        assert int(c['cw'], 16) == cw and not c['timing'] and c['capture'] == 10, 'control window'
        assert len(code) == 31 and code[:2] == instruction and code[2] == 0xbb, 'entry'
        assert code[17:19] == action, 'action'
        assert all(code[i:i+2] == b'\xff\xd3' for i in [5, 15, 19, 29]), 'guard calls'
        assert code[7:9] == code[21:23] == b'\xdd\x3e', 'status stores'
        assert code[11:13] == code[25:27] == b'\xd9\x3e', 'control stores'
        offsets = [int.from_bytes(code[i:i+2], 'little') for i in [9, 13, 23, 27]]
        assert offsets == [offsets[0]+i for i in [0, 2, 4, 6]] and offsets[0]+10 <= 65536, 'snapshot offsets'
        rows.append(dict(module=tag, id=c['id'], name=c['name'], crc16=c['crc16'], cw=c['cw'],
                         compiled_bytes=len(code), record_sha256=c['record_sha256']))
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new output below build required')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    rows = verify(manifest)
    mutations = ['missing-case', 'WAIT-entry', 'IEM-cleared-pending', 'wrong-action',
                 'missing-guard', 'overlap-snapshots', 'short-capture', 'unmasked-FNENI']
    for mutation in mutations:
        damaged = copy.deepcopy(manifest)
        cases = next(m['cases'] for m in damaged['modules'] if m['tag'] == rows[0]['module'])
        c = cases[0]
        code = bytearray.fromhex(c['compiled_code_le'])
        if mutation == 'missing-case':cases.pop(0)
        elif mutation == 'WAIT-entry':code[0] = 0x9b
        elif mutation == 'IEM-cleared-pending':c['cw'] = f'{int(c["cw"],16)&~128:04X}'
        elif mutation == 'wrong-action':code[18] = 0xe2
        elif mutation == 'missing-guard':code[19:21] = b'\x90\x90'
        elif mutation == 'overlap-snapshots':code[23:25] = code[9:11]
        elif mutation == 'short-capture':c['capture'] = 8
        elif mutation == 'unmasked-FNENI':
            next(c for c in cases if c['name'] == 'quiet-IEM1-FNENI')['cw'] = '03FE'
        c['compiled_code_le'] = code.hex()
        try:verify(damaged)
        except AssertionError:pass
        else:raise AssertionError('undetected '+mutation)
    sources = ['tools/plan_control_observations.py', 'verification/probe_suite_cases.py',
               'diagnostics/suite_runner.asm', 'tools/build_8087_suite.py', 'tools/check_8087_suite.py',
               'verification/suite_dos_harness.py']
    result = dict(schema='palim8087-control-observation-plan-v1', suite_id=manifest['suite_id'],
        manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
        cases=rows, corruption_controls_rejected=mutations,
        capture_layout=dict(before_SW=0, before_CW=2, after_SW=4, after_CW=6, sentinel=8),
        physical_questions=[
            dict(id='IEM-pending-BUSY', conditions='Execution finished; unmasked exception/IR confirmed, IEM=1, CPU outside WAIT.',
                 hypotheses={'manual-1980-1981':'BUSY remains asserted', 'AP113-description':'Error BUSY inhibited'},
                 required='Observe actual BUSY/INT pins plus CLK/QS and completed before/after SW/CW stores; do not infer BUSY pin from SW.B.'),
            dict(id='FNINIT-READY-abort', conditions='Prefetched DB E3 during a confirmed 8087-owned cycle held in Tw.',
                 hypotheses={'conservative-project-policy':'Announced physical cycle drains after READY',
                             'early-abort-candidate':'Strobe may end while READY still prohibits normal completion'},
                 required='Record QS/E3, CLK, status/ALE, strobes, READY, RQGT, BUSY and committed bytes. Repeat phases; QS consumption is not internal acceptance.')],
        native_verdict='INCONCLUSIVE', hardware_executed=False, pin_capture_prepared=False,
        limitations='DOS cases are compiled and collector-tested only. Pin matrix is a capture specification, not an executable board fixture. No WAIT/FNENI with pending unmasked faults; no native flank or frequency inferred.',
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources})
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x', encoding='utf-8', newline='\n') as f:f.write(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(cases=len(rows), corruption_controls_rejected=len(mutations), native_verdict='INCONCLUSIVE')))


if __name__ == '__main__':main()
