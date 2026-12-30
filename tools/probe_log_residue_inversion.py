# SPDX-License-Identifier: GPL-3.0-or-later
"""Infer exact Q66 residue from observed numerical numerator/divisor transfers."""
import argparse,json
from collections import defaultdict,Counter
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,display80,fp,real80,word
from load_reference import decode_extended
from f2xm1_reconstruction_reference import exponent_of
from probe_log_factor_transfers import reduce,fields
from unicorn import UC_HOOK_MEM_WRITE


def capture(ref,x):
    m=ExponentialMachine(ref);seg,size=ref[2];base=seg*16;written={};values=defaultdict(list);slot={}
    def hook(_,access,address,width,value,user):
        if m.phase!='f2xm1' or not base<=address<base+size:return
        off=address-base
        for i in range(width):written[off+i]=(value>>(8*i))&255
        for s in range(max(0,off-9),min(size-9,off+width)):
            if s&1:continue
            b=[written.get(s+i) for i in range(10)]
            if None in b:continue
            v=int.from_bytes(bytes(b),'little')
            if slot.get(s)!=v:values[v].append((m.instructions,s));slot[s]=v
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(f'{x:020X}'));m.put(0x120,real80('3FFF8000000000000000'));m.put(0x140,word(0x3ff));m.run(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf9)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110));assert not m.events
    return values,display80(m.get(0x110,10))


def invert(n,e):
    lo,hi=1<<66,1<<67;value=lambda m:m-(m*m>>(67-e))
    while lo<hi:
        mid=(lo+hi)//2
        if value(mid)<n:lo=mid+1
        else:hi=mid
    while lo<1<<67 and value(lo)==n:
        yield lo;lo+=1


def locate(values,delta):
    base,path=reduce(delta,'pc',67,'shift','truncate');expected=fields(base);assert expected
    e0,n0=expected[:2];options=[]
    for token,steps in values.items():
        if token&8191 or abs(token-n0)>1<<40:continue
        at=[t for t,s in steps if s==248]
        if not at:continue
        n=token>>13
        for e in (e0-1,e0,e0+1):
            for m in invert(n,e):
                denom0=(3<<65)-(m>>-e);tail=n>>-e;denom=denom0-((tail+1)>>1);q=(n<<66)//denom
                for t in at:
                    chain=[t];pos=[]
                    for v in (denom0<<13,denom<<13,q<<13):
                        item=next(((z,s) for z,s in values.get(v,[]) if z>chain[-1]),None)
                        if item is None:break
                        chain.append(item[0]);pos.append(item[1])
                    # A quotient is stored normalized to another scale; use
                    # the three exact numeric fields (n, base, complete divisor).
                    if len(chain)>=3:
                        residue=F(m)*F(2)**(e-66);options.append(dict(e=e,m=f'{m:017X}',residue=str(residue),path=list(path),n=f'{token:020X}',base=f'{denom0<<13:020X}',divisor=f'{denom<<13:020X}',steps=chain,offsets=[248,*pos],baseline_delta_units=str((residue-base)*F(2)**(66-e))))
                        break
    # Deduplicate step-level representations of the same residue.
    unique={}
    for v in sorted(options,key=lambda x:(-len(x['steps']),x['steps'][0])):unique.setdefault((v['e'],v['m']),v)
    return list(unique.values())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prior','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    prior=a.prior.read_bytes();old=json.loads(prior);xs=[int(r['x'],16) for r in old['rows']];sources=(*SOURCE_FILES,'tools/probe_log_factor_transfers.py','tools/probe_log_residue_inversion.py','verification/log_precision_reference.py');hashes=source_hashes(sources);refs=[load_reference(start=0x75800,segment_gap=144),load_reference(start=0x75a00,segment_gap=192)];out.mkdir(parents=True);rows=[]
    for x in xs:
        delta=decode_extended(x);atoms=[];result=[]
        for ref in refs:
            v,z=capture(ref,x);atoms.append(locate(v,delta));result.append(z)
        assert atoms[0]==atoms[1] and result[0]==result[1]
        rows.append(dict(x=f'{x:020X}',result=result[0],candidates=atoms[0]));print(f'{x:020X}',len(atoms[0]),[(v['e'],v['m'],v['baseline_delta_units']) for v in atoms[0][:3]],flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-log-residue-inversion-v1',native_capture=False,rtl_changed=False,numeric_data_only=True,source_sha256=hashes,prior_sha256=sha256(prior).hexdigest(),linked_images_sha256=[ref[1]['derived_image_sha256'] for ref in refs],rows=rows,identified=sum(len(r['candidates'])==1 for r in rows));(out/'result.json').write_bytes(canonical_json(report)+b'\n');print('unique residues',report['identified'],'/',len(rows),flush=True)
if __name__=='__main__':main()
