# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exact division-before-factors/GRS transport study; not native controls."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet
from check_f2xm1_reduction_transfers import divisor

def quotient(n,d,bits,mode):
    if not n:return 0
    e=n.bit_length()-d.bit_length()
    if (n<<max(0,-e))<(d<<max(0,e)):e-=1
    shift=bits-1-e
    a,b=(n<<shift,d) if shift>=0 else (n,d<<(-shift))
    w,t=divmod(a,b)
    if mode=='nearest':w+=2*t>b or (2*t==b and w&1)
    elif mode=='ceil':w+=bool(t)
    elif mode=='odd':w|=int(bool(t))
    else:assert mode=='floor'
    assert SCALE+e-bits+1>=0
    return w<<(SCALE+e-bits+1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup','f2xm1-short-product-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prepared=[]
    for s,row in rows.items():
        r,q=m.reduction(int(s,16));r=integer(m.quantize(r,64,'nearest'));prepared.append((s,row['result'],r,divisor(r),q))
    assert len(prepared)==2322
    scores=[];best=-1;best_profiles=[];checks=0
    for qb,qm in itertools.product(range(64,81),['floor','nearest','ceil','odd']):
        prep=[]
        for s,expected,n,d,q in prepared:
            v=quotient(n,d,qb,qm)
            exact=m.F(n,d)
            if qm=='odd':
                unit=m.F(2)**(m.exponent_of(exact)-qb+1);w,t=divmod(exact,unit);ref=(int(w)|int(bool(t)))*unit
            else:ref=m.quantize(exact,qb,qm)
            assert m.F(v,1<<SCALE)==ref;checks+=1
            prep.append((s,expected,v,q))
        for nb,nm in itertools.product(range(64,73),['floor','nearest','ceil','odd']):
            failures=[];seed_failures=0
            for s,expected,n,q in prep:
                for i in reversed(q):
                    assert n%(1<<i)==0
                    n=quant(n+((n+(1<<SCALE))>>i),nb,nm)
                actual=packet(n,1<<SCALE)
                if actual!=expected:failures.append(dict(angle=s,expected=expected,actual=actual));seed_failures+=not q
            entry=dict(quotient_bits=qb,quotient_mode=qm,numerator_bits=nb,numerator_mode=nm,
                       matches=len(prepared)-len(failures),seed_failures=seed_failures)
            scores.append(entry)
            if entry['matches']>best:best=entry['matches'];best_profiles=[]
            if entry['matches']==best:best_profiles.append(dict(**entry,failures=failures))
    sources=['tools/check_f2xm1_division_order.py','tools/check_f2xm1_factor_transfers.py','tools/check_f2xm1_reduction_transfers.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-division-order-v1',passed=True,inputs=len(rows),quotient_fraction_checks=checks,
        profiles=len(scores),best_matches=best,scores=scores,best_profiles=best_profiles,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Exact seed quotient before factors with64..80-bit quantization including sticky-as-odd, then64..72-bit factor arithmetic. Fraction validation; whole corpus includes1882 nonfactored inputs. Finite calibration, not native division order or GRS identification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(rows),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:12])))

if __name__=='__main__':main()
