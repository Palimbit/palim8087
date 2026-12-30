# SPDX-License-Identifier: GPL-3.0-or-later
"""Own finite factor-transfer experiments; no original control identification."""
import argparse, hashlib, itertools, json, sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator

SCALE=192
def integer(v):
    v*=1<<SCALE
    assert v.denominator==1
    return v.numerator

def quant(v,bits,mode):
    if not v or not bits:return v
    drop=max(0,v.bit_length()-bits);w,t=divmod(v,1<<drop)
    if mode=='nearest':w+=2*t>(1<<drop) or (2*t==(1<<drop) and w&1)
    elif mode=='ceil':w+=bool(t)
    elif mode=='odd':w|=int(bool(t))
    else:assert mode=='floor'
    return w<<drop

def packet(v,d):return f'{m.encode_ratio(v,d):020X}' if v else '0'*20

def step(n,d,i,order,bits,mode):
    # All pre-rounded values remain exact on Q192; don't silently discard shifts.
    assert n%(1<<i)==0 and d%(1<<i)==0
    if order=='combined':return n+(quant(n+d,bits,mode)>>i)
    if order=='n-first':return quant(n+(n>>i),bits,mode)+(d>>i)
    if order=='d-first':return quant(n+(d>>i),bits,mode)+(n>>i)
    if order=='separate':return n+quant(n>>i,bits,mode)+quant(d>>i,bits,mode)
    raise ValueError(order)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prepared=[]
    for s,row in rows.items():
        r,q=m.reduction(int(s,16))
        if not q:continue
        r=m.quantize(r,64,'nearest');prepared.append((s,row['result'],integer(r),integer(denominator(r)),q))
    assert len(prepared)==440
    # Validate all quantizer modes against independent Fraction arithmetic.
    checks=0
    for _,_,n,d,q in prepared:
        for v in [n,d,n+d]:
            for bits,mode in itertools.product([64,67,68,70],['floor','nearest','ceil','odd']):
                exact=F(v,1<<SCALE)
                if mode=='odd':
                    unit=F(2)**(m.exponent_of(exact)-bits+1);w,t=divmod(exact,unit)
                    expected=(int(w)|int(bool(t)))*unit
                else:expected=m.quantize(exact,bits,mode)
                assert F(quant(v,bits,mode),1<<SCALE)==expected
                checks+=1
    scores=[]
    for order,ib,im,ob,om in itertools.product(['combined','n-first','d-first','separate'],[0,64,65,66,67,68,69,70],
            ['floor','nearest','ceil','odd'],[0,64,65,66,67,68,69,70],['floor','nearest','ceil','odd']):
        # Canonicalize inactive quantizer aliases.
        if (not ib and im!='floor') or (not ob and om!='floor'):continue
        failed=[]
        for s,expected,n,d,q in prepared:
            for i in reversed(q):n=quant(step(n,d,i,order,ib,im),ob,om)
            actual=packet(n,d)
            if actual!=expected:failed.append(dict(angle=s,expected=expected,actual=actual))
        scores.append(dict(order=order,intermediate_bits=ib,intermediate_mode=im,output_bits=ob,output_mode=om,
                           matches=len(prepared)-len(failed),failures=failed))
    best=max(s['matches'] for s in scores)
    sources=['tools/check_f2xm1_factor_transfers.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-factor-transfers-v1',passed=True,inputs=len(rows),factored_inputs=len(prepared),
        rational_quantizer_checks=checks,profiles=len(scores),best_matches=best,
        scores=[{k:v for k,v in s.items() if k!='failures'} for s in scores],
        best_profiles=[s for s in scores if s['matches']==best],
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Own exact Q192 finite transfer-order/precision survey with frozen short seed and unchanged generated ceil67 logs. Calibration evidence, not native control decode or independent numerical qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(prepared),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in result['best_profiles']][:12])))

if __name__=='__main__':main()
