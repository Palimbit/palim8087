# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact outer A cells for explicit divisor quantizers, not native controls."""
import argparse,hashlib,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as model
from f2xm1_seed_constraints import encode_ratio
from f2xm1_reciprocal_seed_reference import constants


def cells(first,last,mode):
    if mode=='floor':return F(first),F(last+1),True,False
    if mode=='ceil':return F(first-1),F(last),False,True
    if mode=='nearest':return F(2*first-1,2),F(2*last+1,2),not first&1,not last&1
    if mode=='odd':return F(first-int(bool(first&1))),F(last+int(bool(last&1))),not first&1,not last&1
    raise ValueError(mode)


def check_cell_rules():
    checks=0
    for first in range(1,9):
        for last in range(first,first+5):
            for mode in ['floor','nearest','ceil','odd']:
                lower,upper,lc,uc=cells(first,last,mode)
                for tick in range(max(0,8*(first-2)),8*(last+2)+1):
                    x=F(tick,8);n,r=divmod(x.numerator,x.denominator)
                    if mode=='nearest':n+=2*r>x.denominator or (2*r==x.denominator and n&1)
                    elif mode=='ceil':n+=bool(r)
                    elif mode=='odd':n|=int(bool(r))
                    inside=(x>lower or (lc and x==lower)) and (x<upper or (uc and x==upper))
                    assert inside==(first<=n<=last),(first,last,mode,x);checks+=1
    return checks


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16367 and not model.reduction(int(r['angle'],16))[1]}
    assert len(rows)==1370
    blo,bhi=model.B,constants('nearest','ceil')[1];assert bhi==blo+1
    profiles=[];cell_rule_checks=check_cell_rules();checks=cell_rule_checks
    for bits in range(64,73):
        accum={m:dict(lower=None,upper=None,lower_closed=True,upper_closed=True) for m in ['floor','nearest','ceil','odd']}
        impossible=None
        for s,r in rows.items():
            x=model.decode(int(s,16));target=int(r['result'],16)
            def code(k):return encode_ratio(x.numerator<<(bits-1),x.denominator*k)
            assert code(1<<(bits-1))>target>code(1<<bits);checks+=1
            lo,hi=1,1<<bits
            while lo<hi:
                mid=(lo+hi)//2
                if code(mid)<=target:hi=mid
                else:lo=mid+1
            first=lo;lo,hi=1,1<<bits
            while lo<hi:
                mid=(lo+hi+1)//2
                if code(mid)>=target:lo=mid
                else:hi=mid-1
            last=lo
            if first>last or code(first)!=target or code(last)!=target:
                assert first==last+1 and code(last)>target>code(first);checks+=1
                impossible=dict(angle=s,result=r['result'],first=first,last=last);break
            assert code(first-1)>target and code(last+1)<target;checks+=4
            for mode,acc in accum.items():
                lower,upper,lc,uc=cells(first,last,mode)
                scale=F(2)**(67-bits)
                lower=lower*scale+x*(1<<65)-F(bhi,32)*x*x
                upper=upper*scale+x*(1<<65)-F(blo,32)*x*x
                witness=dict(angle=s,result=r['result'],D_first=first,D_last=last,
                    A_lower=str(lower),A_upper=str(upper),lower_closed=bool(lc),upper_closed=bool(uc))
                if acc['lower'] is None or lower>acc['lower']:
                    acc.update(lower=lower,lower_closed=lc,lower_witness=witness)
                elif lower==acc['lower']:
                    if acc['lower_closed'] and not lc:acc['lower_witness']=witness
                    acc['lower_closed'] &=lc
                if acc['upper'] is None or upper<acc['upper']:
                    acc.update(upper=upper,upper_closed=uc,upper_witness=witness)
                elif upper==acc['upper']:
                    if acc['upper_closed'] and not uc:acc['upper_witness']=witness
                    acc['upper_closed'] &=uc
        for mode,acc in accum.items():
            if impossible:
                profiles.append(dict(bits=bits,mode=mode,rejected=True,reason='no_integer_divisor',witness=impossible));continue
            lower,upper=acc['lower'],acc['upper']
            empty=lower>upper or (lower==upper and not (acc['lower_closed'] and acc['upper_closed']))
            profiles.append(dict(bits=bits,mode=mode,rejected=bool(empty),reason='empty_outer_A_cells' if empty else 'nonempty_outer_A_cells',
                lower_minus_A=str(lower-model.A),upper_minus_A=str(upper-model.A),
                lower_closed=bool(acc['lower_closed']),upper_closed=bool(acc['upper_closed']),
                lower_witness=acc['lower_witness'],upper_witness=acc['upper_witness']))
        print(json.dumps(dict(bits=bits,nonempty=[p['mode'] for p in profiles if p['bits']==bits and not p['rejected']])),flush=True)
    sources=['tools/check_f2xm1_denominator_cells.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-denominator-cells-v1',passed=True,checks=checks,cell_rule_checks=cell_rule_checks,seed_inputs=len(rows),
        profiles=profiles,B_lower=blo,B_upper=bhi,native_capture=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        qualification='Outer all-real global-A cells, exact quadratic with B in generated neighbor interval and exact input numerator. Positive normal D quantizers64..72 and RNE64 quotient only; not other N transfers, quadratic controls or native algorithms. Nonempty outer cells would be necessary, not sufficient for one fixed B.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,profiles=len(profiles),rejected=sum(p['rejected'] for p in profiles),checks=checks)))


if __name__=='__main__':main()
