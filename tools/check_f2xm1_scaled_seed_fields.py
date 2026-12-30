# SPDX-License-Identifier: GPL-3.0-or-later
"""Own fixed-anchor residual fraction/GRS seed-transfer study."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import SHORT_B
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet

def fixed(v,anchor,bits,mode):
    drop=SCALE+anchor-bits+1
    w,t=divmod(v,1<<drop)
    if mode=='nearest':w+=2*t>(1<<drop) or (2*t==(1<<drop) and w&1)
    elif mode=='odd':w|=int(bool(t))
    else:assert mode=='floor'
    return w<<drop

def dword(linear,a,b):
    correction=-(linear<<(SCALE+70))+SHORT_B*a*b
    unit=1<<(2*SCALE+5)
    return (m.A-((-correction)//unit))<<(SCALE-66)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    scores=[];best=-1;best_profiles=[];checked=set();fixed_checks=0
    for last in [15,16]:
        prepared=[]
        for s,row in rows.items():
            r=integer(m.decode(int(s,16)));q=[]
            for v in m.constants()[1:last]:
                i=v['index'];log=(v['word']+1)<<(SCALE-66-i)
                if r>log:r-=log;q.append(i)
            if q:prepared.append((s,row['result'],r,q))
        for _,_,r,_ in prepared:
            for anchor,bits,mode in itertools.product([-last-1,-last,-last+1],[34,64],['floor','nearest']):
                v=m.F(r,1<<SCALE);unit=m.F(2)**(anchor-bits+1);w,t=divmod(v,unit)
                if mode=='nearest':w+=int(2*t>unit or (2*t==unit and int(w)&1))
                assert m.F(fixed(r,anchor,bits,mode),1<<SCALE)==w*unit
                fixed_checks+=1
        for anchor,nselect,lselect,pselect,smode,nb in itertools.product([-last-1,-last,-last+1],
                ['full','normal64','fraction64','fraction64-nearest'],['full','normal64','fraction64'],
                ['full','normal64','fraction64'],['normal34','fixed34'],[67,68,69]):
            failures=[]
            for s,expected,r,q in prepared:
                choices=dict(full=r,normal64=quant(r,64,'nearest'),fraction64=fixed(r,anchor,64,'floor'),
                             **{'fraction64-nearest':fixed(r,anchor,64,'nearest')})
                op=quant(choices[pselect],34,'floor') if smode=='normal34' else fixed(choices[pselect],anchor,34,'floor')
                n=choices[nselect];key=(choices[lselect],op,choices[pselect]);d=dword(*key)
                if key not in checked:
                    linear,aa,bb=[m.F(v,1<<SCALE) for v in key]
                    expected_d=m.quantize(m.F(m.A,1<<66)-linear/2+m.F(SHORT_B,1<<71)*aa*bb,67,'ceil')
                    assert m.F(d,1<<SCALE)==expected_d
                    checked.add(key)
                for i in reversed(q):n=quant(n+((n+d)>>i),nb,'floor')
                actual=packet(n,d)
                if actual!=expected:failures.append(dict(angle=s,expected=expected,actual=actual))
            entry=dict(last=last,anchor=anchor,numerator_source=nselect,linear_source=lselect,product_source=pselect,
                short_mode=smode,reconstruction_bits=nb,inputs=len(prepared),matches=len(prepared)-len(failures))
            scores.append(entry)
            if entry['matches']>best:best=entry['matches'];best_profiles=[]
            if entry['matches']==best:best_profiles.append(dict(**entry,failures=failures))
    sources=['tools/check_f2xm1_scaled_seed_fields.py','tools/check_f2xm1_factor_transfers.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-scaled-seed-fields-v1',passed=True,profiles=len(scores),best_matches=best,
        scores=scores,best_profiles=best_profiles,rational_fixed_transfer_checks=fixed_checks,
        rational_divisor_checks=len(checked),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Own residual field versus normalized transfers for N, linear term and multiplication. Fixed34 versus significant34, loop15/16, anchor offsets. Reduced-path calibration only; nonfactored seed path not changed or qualified by this experiment. No microprogram translated.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:8])))

if __name__=='__main__':main()
