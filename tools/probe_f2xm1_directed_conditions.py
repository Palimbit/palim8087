# SPDX-License-Identifier: GPL-3.0-or-later
"""Check final C1 on masked F2XM1 and explicit FDIV/FSCALE sequences."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_division_boundary import BIAS, EXP, LIFT, display80, fp, load_reference, real80, word
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, source_hashes
from probe_f2xm1_reference import ExponentialMachine
from context_reference import pack_environment
from f2xm1_division_exact_reference import DIVISORS
from f2xm1_masked_grid_reference import admission
from f2xm1_nearest_divisor_reference import product_bounds
from f2xm1_reference import PRECISIONS


def candidate(raw, pc, rc):
    if admission(raw, pc, rc) is None:
        return None
    if rc in (1,3):
        return 0
    low, high, quantum = product_bounds(raw, pc)
    if low // quantum == high // quantum and high % quantum <= quantum // 2:
        return 1
    return None


def plan(directed,reduced):
    rng = Random(0x8724_5364)
    for pc,rc in product((0,2),(1,2,3)):
        source = reduced if rc == 3 else directed
        eligible = [r for r in source if (r['pc'],r['rc']) == (pc,rc)
                    and admission(int(r['raw'],16),pc,rc) is not None]
        for require_stable in ((False,True) if rc == 2 else (True,)):
            group = [r for r in eligible if (candidate(int(r['raw'],16),pc,rc) is not None) == require_stable]
            for row in rng.sample(group,24):
                cw = 0xff | pc << 8 | rc << 10
                yield dict(raw=row['raw'],pc=pc,rc=rc,cw=f'{cw:04X}',
                           candidate_c1=candidate(int(row['raw'],16),pc,rc))


def observe(reference, row, c1, divisor=None, earlier_pc=None):
    machine = ExponentialMachine(reference)
    cw = int(row['cw'],16)
    raw = int(row['raw'],16)
    two_registers = divisor is not None
    top, tags = (6,0x0fff) if two_registers else (7,0x3fff)
    seeded_sw = top << 11 | c1 << 9
    machine.put(0x120,word(cw if earlier_pc is None else cw & ~0x300 | earlier_pc << 8))
    machine.put(0x178,pack_environment(cw,seeded_sw,tags,0x12345,0x1f0,0x45678))
    machine.put(0x1a0,bytes([0xa5])*14)
    body = b'\xcd\xf6' + fp(0xd9,0x2e,0x120)
    if two_registers:
        machine.put(0x130,real80(f'{BIAS * EXP + divisor:020X}'))
        machine.put(0x140,real80('C0048000000000000000'))
        body += fp(0xdb,0x2e,0x140) + fp(0xdb,0x2e,0x130)
        raw += LIFT * EXP
    machine.put(0x100,real80(f'{raw:020X}'))
    body += fp(0xdb,0x2e,0x100)
    if two_registers:
        body += fp(0xd8,0xf1) + fp(0xdd,0xd9)
    body += (fp(0xd9,0x26,0x178) + fp(0xd9,0x36,0x1a0)
             + (fp(0xd9,0xfd) if two_registers else fp(0xd9,0xf0)) + fp(0xdd,0x36,0x200))
    machine.run(body)
    assert not machine.events
    initial, final = machine.get(0x1a0,14), machine.get(0x200,94)
    assert int.from_bytes(initial[2:4],'little')==seeded_sw
    status = int.from_bytes(final[2:4],'little')
    assert status & 0x3800 == top << 11
    assert int.from_bytes(final[:2],'little') == cw
    return dict(result=display80(final[14:24]),flags=status&63,c1=status>>9&1,
                tags=f'{int.from_bytes(final[4:6],"little"):04X}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ('output','directed','reduced'):
        cli.add_argument('--'+option,type=Path,required=True)
    args = cli.parse_args()
    out = args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES,'tools/probe_f2xm1_directed_conditions.py','tools/probe_f2xm1_division_boundary.py',
             'verification/f2xm1_division_exact_reference.py','verification/f2xm1_masked_grid_reference.py',
             'verification/context_reference.py')
    hashes = source_hashes(files)
    directed, reduced = (json.loads(p.read_bytes()) for p in (args.directed,args.reduced))
    for receipt in (directed,reduced):
        assert receipt['passed'] and not receipt['native_capture']
        assert source_hashes(receipt['sources_sha256'])==receipt['sources_sha256']
    frozen = canonical_json(list(plan(directed['results'],reduced['results'])))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference = load_reference()
    counts = Counter()
    results = []
    for row in json.loads(frozen):
        raw,pc,rc = int(row['raw'],16),row['pc'],row['rc']
        outputs = [observe(reference,row,c1) for c1 in (0,1)]
        assert outputs[0]==outputs[1]
        output=outputs[0]
        assert int(output['result'],16)==admission(raw,pc,rc)
        assert output['flags']==(48 if rc==3 else 32) and output['tags']=='BFFF'
        if row['candidate_c1'] is not None:
            assert output['c1']==row['candidate_c1']
        controls = {}
        for earlier in (pc,3):
            name=f'PC{PRECISIONS[earlier]}'
            controls[name]=[]
            for divisor in DIVISORS:
                pair = [observe(reference,row,c1,divisor,earlier) for c1 in (0,1)]
                assert pair[0]==pair[1], (row,pair)
                assert pair[0]['result']==output['result']
                controls[name].append(pair[0])
                if row['candidate_c1'] is not None:
                    assert pair[0]['c1']==row['candidate_c1'], (row,pair)
                counts[rc, name, pair[0]['c1']==output['c1']]+=1
        counts[rc,'F2XM1',row['candidate_c1'] is not None]+=1
        results.append(dict(row,native=False,f2xm1=output,controls=controls))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    result=dict(schema='palim8087-f2xm1-directed-conditions-v1',passed=True,native_capture=False,
                sources_sha256=hashes, cases=len(results),plan_sha256=sha256(frozen).hexdigest(),
                captures_sha256={name:sha256(p.read_bytes()).hexdigest()
                                 for name,p in (('directed',args.directed),('reduced',args.reduced))},
                linked_image_sha256=reference[1]['derived_image_sha256'],
                counts={f'RC{rc}-{method}-{match}': count for (rc,method,match),count in sorted(counts.items())},
                results=results)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(result['counts']))


if __name__ == '__main__':
    main()
