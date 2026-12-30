# SPDX-License-Identifier: GPL-3.0-or-later
"""Inverse output cells for two global numerator-bias families, not native rules."""
import argparse,hashlib,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_reciprocal_seed_reference import constants


def value(raw):
    return F(raw&((1<<64)-1))*F(2)**((raw>>64)-16383-63)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16367 and not m.reduction(int(r['angle'],16))[1]}
    assert len(rows)==1370
    bhi=constants('nearest','ceil')[1];accum={name:dict(lower=None,upper=None,lc=True,uc=True) for name in ['normalized_increment','multiplicative_bias']};checks=0
    for s,row in rows.items():
        raw=int(s,16);x=m.decode(raw);target=int(row['result'],16);sig=target&((1<<64)-1);biased=target>>64
        previous=target-1 if sig>1<<63 else ((biased-1)<<64)|((1<<64)-1)
        following=target+1 if sig<(1<<64)-1 else ((biased+1)<<64)|(1<<63)
        yl,yu=(value(previous)+value(target))/2,(value(target)+value(following))/2
        closed=not sig&1
        assert m.packet(yl)==(target if closed else previous)
        assert m.packet(yu)==(target if closed else following);checks+=2
        ds=[m.quantize(F(m.A,1<<66)-x/2+F(b,1<<71)*x*x,67,'ceil') for b in [m.B,bhi]]
        nl,nu=yl*ds[0],yu*ds[1]
        unit=F(2)**((raw>>64)-16383-66)
        intervals={'normalized_increment':((nl-x)/unit,(nu-x)/unit),
                   'multiplicative_bias':(nl/x,nu/x)}
        for name,(lower,upper) in intervals.items():
            a=accum[name];w=dict(angle=s,result=row['result'],lower=str(lower),upper=str(upper),closed=bool(closed))
            if a['lower'] is None or lower>a['lower']:a.update(lower=lower,lc=closed,lower_witness=w)
            elif lower==a['lower']:
                if a['lc'] and not closed:a['lower_witness']=w
                a['lc'] &=closed
            if a['upper'] is None or upper<a['upper']:a.update(upper=upper,uc=closed,upper_witness=w)
            elif upper==a['upper']:
                if a['uc'] and not closed:a['upper_witness']=w
                a['uc'] &=closed
    profiles=[]
    for name,a in accum.items():
        empty=a['lower']>a['upper'] or (a['lower']==a['upper'] and not(a['lc'] and a['uc']))
        profiles.append(dict(family=name,rejected=bool(empty),lower=str(a['lower']),upper=str(a['upper']),
            lower_closed=bool(a['lc']),upper_closed=bool(a['uc']),lower_witness=a['lower_witness'],upper_witness=a['upper_witness']))
    sources=['tools/check_f2xm1_numerator_cells.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-numerator-cells-v1',passed=True,checks=checks,seed_inputs=len(rows),profiles=profiles,
        B_lower=m.B,B_upper=bhi,native_capture=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        qualification='Necessary outer all-real bias intervals with fixed A, exact quadratic, ceil67 D and B in generated neighbor interval; N=x+delta*2^(exponent_x-66) or N=alpha*x before RNE64 quotient. Does not exclude joint A/N changes, conditional transfers or other algorithms. Nonempty outer interval would require independent validation.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,profiles=profiles,checks=checks)))


if __name__=='__main__':main()
