# SPDX-License-Identifier: GPL-3.0-or-later
"""Project numerical residue/numerator/divisor transfers during E8087 log factor reduction."""
import argparse,json
from collections import defaultdict,Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,display80,fp,real80,word
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from log_precision_reference import truncate
from unicorn import UC_HOOK_MEM_WRITE
J=1<<63


def quant(v,unit,mode):
    if not v:return v
    n,t=divmod((v/unit).numerator,(v/unit).denominator)
    if mode=='nearest':n+=int(2*t>(v/unit).denominator or (2*t==(v/unit).denominator and n&1))
    if mode=='odd' and t:n|=1
    return n*unit


def fold(delta,mode):
    if delta<0:return -delta
    if mode=='exact':return delta/(1+delta)
    f=exponent_of(delta);p=F(2)**f;u=(1+delta)*(1<<66);den=F(int(u)|int(u.denominator!=1),1<<66)
    return truncate(delta/p/den,66)*p


def reduce(delta,fold_mode,width,kind,mode):
    r=fold(delta,fold_mode);anchor=exponent_of(r);path=[]
    for k in range(2,16):
        step=F(1,1<<k)
        if kind in ('shift','complement'):
            unit=F(2)**(exponent_of(r)+1-width) if r else F(2)**(anchor+1-width)
            trial=r+quant(r*step,unit,mode)-step if kind=='shift' else r-quant((1-r)*step,unit,mode)
        else:trial=r+r*step-step
        if trial>=0:
            path.append(k)
            if trial and kind in ('normalized','scaled','anchor','absolute'):
                unit=F(2)**(exponent_of(trial)+1-width if kind=='normalized' else -k-width if kind=='scaled' else anchor+1-width if kind=='anchor' else -width)
                trial=quant(trial,unit,mode)
            r=trial
    return r,tuple(path)


def fields(r):
    if not r:return None
    f=exponent_of(r);p=F(2)**f;m=r/p
    n=2*m-truncate(m*r,65);base=3-truncate(2*r,65);d=truncate(base-truncate(n*p/2,66),65);q=truncate(n/(2*d),67)
    # Positions calibrated by the previously qualified small-offset transfer probe.
    return f,int(n*(1<<78)),int(base*(1<<78)),int(d*(1<<78)),int(q*(1<<80))


def observe(ref,x,targets):
    m=ExponentialMachine(ref);seg,size=ref[2];base=seg*16;written={};projected=defaultdict(list)
    def hook(_,access,address,width,value,user):
        if m.phase!='f2xm1' or not base<=address<base+size:return
        off=address-base
        for i in range(width):written[off+i]=(value>>(8*i))&255
        for s in range(max(0,off-9),min(size-9,off+width)):
            if s&1:continue
            b=[written.get(s+i) for i in range(10)]
            if None in b:continue
            v=int.from_bytes(bytes(b),'little')
            if v in targets and (not projected[v] or projected[v][-1][0]!=m.instructions):projected[v].append((m.instructions,s))
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(f'{x:020X}'));m.put(0x120,real80('3FFF8000000000000000'));m.put(0x140,word(0x3ff));m.run(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf9)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110));assert not m.events
    return projected,display80(m.get(0x110,10))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_log_factor_transfers.py','verification/log_precision_reference.py');hashes=source_hashes(sources);rng=Random(0x8087F361);xs=[0xbff0a50291ff5534c001,0x3ff1d8eeb8ce73658001]+[normal(e,rng.randrange(J),sx) for e,sx in product((-15,-14,-12,-8,-4,-3),range(2))];frozen=canonical_json([f'{x:020X}' for x in xs]);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);refs=[load_reference(start=0x75400,segment_gap=256),load_reference(start=0x75600,segment_gap=240)];rows=[];scores=Counter()
    for x in xs:
        delta=decode_extended(x);variants=defaultdict(list)
        for fm,width,kind,mode in product(('pc','exact'),range(63,73),('normalized','scaled','anchor','absolute','shift','complement','exact'),('truncate','nearest','odd')):
            r,path=reduce(delta,fm,width,kind,mode);v=fields(r)
            if v is not None:variants[(str(r),path,v)].append(f'{fm}/{width}/{kind}/{mode}')
        targets={n for _,_,v in variants for n in v[1:] if 0<=n<1<<80};obs,z=observe(refs[0],x,targets);obs2,z2=observe(refs[1],x,targets);assert obs==obs2 and z==z2
        matches=[];nmatch=[]
        for (r,path,v),names in variants.items():
            f,n,base,d,q=v
            if n in obs:nmatch.append(dict(residue=r,path=list(path),modes=names,fields=[f,*[f'{k:020X}' for k in v[1:]]],numerator_steps=obs[n]))
            after=-1
            for token in (n,base,d,q):
                step=next((t for t,off in obs.get(token,[]) if t>after),None)
                if step is None:break
                after=step
            else:
                matches.append(dict(residue=r,path=list(path),modes=names,fields=[f,*[f'{k:020X}' for k in v[1:]]],steps=after));scores.update(names)
        rows.append(dict(x=f'{x:020X}',result=z,variants=len(variants),target_count=len(targets),numerator_matches=nmatch,chain_matches=matches));print(f'{x:020X}',len(variants),'numerators',len(nmatch),'chains',len(matches),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-factor-transfer-projection-v1',native_capture=False,rtl_changed=False,numeric_data_only=True,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_images_sha256=[r[1]['derived_image_sha256'] for r in refs],rows=rows,chain_scores=scores);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print('best chains',scores.most_common(10),flush=True)
if __name__=='__main__':main()
