# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate PC24 correction activation using exact inverted residual cells."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_first_rotation_cuts import operands
from fpatan_reduced_vectoring_reference import J,vector,pack_residue,residue

SEED=0x8087F322


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    out.mkdir(parents=True)
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring_activation.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);ref=load_reference(start=0x72800,segment_gap=256);rng=Random(SEED);results=[];cache={}
    def probe(target,family,repeat=False):
        if not repeat and target in cache:return cache[target]
        for attempt in range(8):
            p=operands(target,rng)
            if p is not None and vector(*p,15)[0]==target:break
        else:raise RuntimeError((target,'cannot invert'))
        a,b=p;anchor=rng.choice((-16367,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-15,b-J);rc=len(results)%4
        row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=0,rc=rc,control=f'{0xff|rc<<10:04X}',family=family,raw_q=f'{target:017X}')
        obs=observe(ref,row);cell=target>>40;unadjusted=pack_residue(cell<<41,(15,));adjusted=pack_residue((cell-1)<<41,(15,))
        assert cell>0 and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and int(obs['result'],16) in (unadjusted,adjusted)
        active=int(obs['result'],16)==adjusted
        n,_,_=residue(target);results.append(dict(row,**obs,active=active,n=n));cache[target]=active
        return active
    lo,hi=0x16a0a00000002,1<<49
    assert not probe(lo,'initial') and probe(hi,'initial')
    while lo+1<hi:
        q=(lo+hi)//2
        if probe(q,'bisection'):hi=q
        else:lo=q
    cut=hi
    # Freeze independent probes around the inferred cut at both scales,
    # varying absolute exponents, RC and inverted coordinates.
    for delta in (-4096,-1024,-16,-8,-4,-3,-2,-1,0,1,2,3,4,8,16,1024,4096):
        for _ in range(8):probe(cut+delta,'cut-holdout',True)
    for _ in range(128):probe(rng.randrange(1<<48,1<<50),'range-holdout',True)
    mismatch=[r for r in results if r['active']!=(int(r['raw_q'],16)>=cut)];counts=Counter(r['family'] for r in results)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-reduced-vectoring-activation-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,cut=f'{cut:017X}',distance_from_2pow49=(1<<49)-cut,mismatches=mismatch,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(cut,hex(cut),'distance',(1<<49)-cut,'mismatches',len(mismatch),counts,flush=True)
if __name__=='__main__':main()
