# SPDX-License-Identifier: GPL-3.0-or-later
"""Check both P87NEXT gaps using pinned, scanned Intel E8087 1.3.
This is a software-only experiment, distinct from the capture on MiSTer
and the pending original PCS 86 observation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random

from build_storage import is_build_output
from check_mister_p87next import ROOT, J, oracle, atan_word
from probe_binary_transcendentals import normal, observe, SOURCE_FILES
from probe_f2xm1_neighborhood import canonical_json, source_hashes
from run_e8087_reference import Machine, load_reference, fp, word


def plan():
    rng=random.Random(0x80873284)
    rows=[dict(op=0,pc=3,rc=0,a='3FFF8000000000000000',b='00000000000000000001')]
    for n in range(600):
        pc=(0,2,3)[n%3]
        rc=(n//3)%4
        op=(n//12)%2
        reverse=(n//24)%2
        e=(70,71,127,16383,32764,32765)[n%6]
        prec={0:24,2:53,3:64}[pc]
        unit=1<<(64-prec)
        sig=(J,J+1,J+(unit//2),J+(unit//2)+1,2*J-1,J|rng.getrandbits(63))[n//48%6]
        den=(1,J//2,J-1,2,rng.randrange(1,J))[n%5]
        a=(e<<64)|sig|(rng.randrange(2)<<79)
        b=den|(rng.randrange(2)<<79)
        if reverse:
            a,b=b,a
        rows.append(dict(op=op,pc=pc,rc=rc,a=f'{a:020X}',b=f'{b:020X}'))
    atan=[dict(operation='fpatan',x='40008000000000000000',y='3FE18000000000000000',
               control='03FF',gap=31,rc=0)]
    for i in range(256):
        d=26+i%8
        rc=i//8%4
        e=rng.choice([-16382+d,-1024,0,4096,16383])
        sig=J|rng.getrandbits(63)
        x=normal(e,sig-J)
        y=normal(e-d,sig-J)
        atan.append(dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0x3ff|(rc<<10):04X}',gap=d,rc=rc))
    for r in rows:
        data,tag,flags,unsupported,_=oracle(r['op'],int(r['a'],16),int(r['b'],16),r['pc'],r['rc'],63)
        assert not unsupported
        r.update(expected=f'{data:020X}', tag=tag, flags=flags)
    for r in atan:
        r['expected']=f'{atan_word(r["gap"]):020X}'
    return rows,atan


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new build output required')
    out.mkdir(parents=True)
    files=[*SOURCE_FILES,'tools/check_mister_p87next.py','tools/probe_mister_p87next.py',
           'verification/arithmetic_reference.py','verification/arithmetic-encodings.json']
    hashes=source_hashes(files)
    denorm,atan=plan()
    payload=canonical_json(dict(denormal=denorm,fpatan=atan))
    (out/'plan.json').write_bytes(payload)
    ref=load_reference()
    denorm_obs=[]
    for i,r in enumerate(denorm):
        a,b=int(r['a'],16),int(r['b'],16)
        cw=0xff|r['pc']<<8|r['rc']<<10
        tag_a=2 if not a>>64&32767 else 0
        tag_b=2 if not b>>64&32767 else 0
        tags=0xfff|tag_a<<12|tag_b<<14
        image=word(cw)+word(0x3000)+word(tags)+bytes(8)+a.to_bytes(10,'little')+b.to_bytes(10,'little')+bytes(60)
        m=Machine(ref)
        m.put(0x100,image)
        m.run(fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)
              +fp(0xd8,0xc1 if r['op']==0 else 0xe1)+fp(0xdd,0x36,0x200))
        copied=m.get(0x300,94)
        assert copied[:6]==image[:6] and copied[14:]==image[14:]
        actual=m.get(0x200,94)
        sw=int.from_bytes(actual[2:4],'little')
        tw=int.from_bytes(actual[4:6],'little')
        value=int.from_bytes(actual[14:24],'little')
        assert actual[:2]==image[:2] and actual[24:]==image[24:]
        assert sw&0x3800==0x3000 and tw==(tags&~(3<<12))|(r['tag']<<12)
        denorm_obs.append(dict(r,observed=f'{value:020X}',observed_flags=sw&63,
                              match=(value==int(r['expected'],16) and sw&63==r['flags'])))
    print('denormal',len(denorm_obs),sum(x['match'] for x in denorm_obs),flush=True)
    atan_obs=[]
    for r in atan:
        got=observe(ref,r)
        atan_obs.append(dict(r,**got,match=(got['result']==r['expected'] and
                              int(got['sw'],16)&0x383f==0x3820 and got['tag']=='3FFF')))
    print('fpatan',len(atan_obs),sum(x['match'] for x in atan_obs),flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==payload
    passed=all(r['match'] for r in denorm_obs+atan_obs)
    result=dict(schema='palim8087-p87next-software-v1',passed=passed,
                original_chip_tested=False,native_timing=False,
                runtime_version='1.3',linked_image_sha256=ref[1]['derived_image_sha256'],
                intake_sha256=hashlib.sha256((ROOT/'private/e8087/intake.json').read_bytes()).hexdigest(),
                source_sha256=hashes,plan_sha256=hashlib.sha256(payload).hexdigest(),
                denormal=denorm_obs,fpatan=atan_obs)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
