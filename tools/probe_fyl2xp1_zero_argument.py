# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze and observe exact FYL2XP1 signed zeros across PC, RC and masks."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from fyl2xp1_zero_reference import SIGN, evaluate


def plan():
    magnitudes = {0}
    for exponent in (-16382, -64, -1, 0, 15, 16383):
        magnitudes.add(normal(exponent, 0))
        magnitudes.add(normal(exponent, (1 << 63)-1))
    for x_sign, y_sign, y_data, pc, rc, pm, iem in product(
            (0,1),(0,1),sorted(magnitudes),(0,2,3),range(4),(0,1),(0,1)):
        x, y = x_sign*SIGN, y_sign*SIGN | y_data
        cw = 0x5f | pc<<8 | rc<<10 | pm<<5 | iem<<7
        word = evaluate(x,y,pc)
        assert word is not None
        yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',control=f'{cw:04X}',
                   result_expected=f'{word:020X}',zero_y=y_data==0,
                   pc=pc,rc=rc,pm=pm,iem=iem)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path)
    out=cli.parse_args().output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_fyl2xp1_zero_argument.py','verification/fyl2xp1_zero_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    counts=Counter()
    results=[]
    for i,row in enumerate(json.loads(frozen),1):
        observation=observe(reference,row)
        assert observation['result']==row['result_expected'],row
        assert int(observation['sw'],16)&0x383f==0x3800 and observation['tag']=='7FFF',row
        counts['zero-Y' if row['zero_y'] else 'normal-Y']+=1
        counts['negative-result' if observation['result'][0]=='8' else 'positive-result']+=1
        results.append(dict(row,**observation))
        if i%1024==0:
            print(i,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    result=dict(schema='palim8087-fyl2xp1-zero-argument-software-v1',passed=True,native_capture=False,
                cases=len(results),counts=counts,sources_sha256=hashes,
                plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=reference[1]['derived_image_sha256'],
                results=results)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),counts=counts)))


if __name__=='__main__':
    main()
