# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce own short-product calibration and challenge surviving aliases.

This public replay is authored after capture; the chosen uniform34 model and
its prediction plan were separately frozen before the independent observations.
"""
import argparse,hashlib,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_seed_constraints import encode_ratio
from f2xm1_reciprocal_seed_reference import constants
from f2xm1_short_product_reference import evaluate


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def quant(v,bits,mode):
    if mode!='odd':return m.quantize(v,bits,mode)
    unit=F(2)**(m.exponent_of(v)-bits+1);n,d=(v/unit).as_integer_ratio();word,tail=divmod(n,d)
    return (word|int(bool(tail)))*unit


def product_code(r,p1,p2,bits):
    b=(m.B>>(67-bits))<<(67-bits)
    product=quant(r,p1,'floor')*quant(r,p2,'floor')
    d=quant(F(m.A,1<<66)-r/2+F(b,1<<71)*product,67,'ceil')
    return f'{m.packet(r/d):020X}'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['observations','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    allrows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
             16320<=int(r['angle'],16)>>64<=16382}
    rows=[(s,row,m.decode(int(s,16))) for s,row in allrows.items() if not m.reduction(int(s,16))[1]]
    assert len(rows)==1370
    xy=[];short_square=[];joint=[]
    def score_controls(controls,fn):
        failed=[];matches=0
        for s,row,r in rows:
            actual=fn(r)
            if actual==row['result']:matches+=1
            elif len(failed)<2:failed.append(dict(angle=s,expected=row['result'],actual=actual))
        return dict(**controls,matches=matches,failure_witnesses=failed)
    for xb,xm,db,dm in itertools.product([64,67,68,69,70,71,72],['floor','nearest','ceil','odd'],[64,67,68],['floor','nearest','ceil','odd']):
        def run(r):
            x=quant(F(m.A,1<<66)+F(m.B,1<<71)*r*r,xb,xm);d=quant(x-r/2,db,dm)
            return f'{m.packet(r/d):020X}'
        xy.append(score_controls(dict(x_bits=xb,x_mode=xm,d_bits=db,d_mode=dm),run))
    for bits,mode,both in itertools.product(range(28,41),['floor','nearest','ceil'],[False,True]):
        def run(r):
            short=quant(r,bits,mode);product=short*(short if both else r)
            d=quant(F(m.A,1<<66)-r/2+F(m.B,1<<71)*product,67,'ceil')
            return f'{m.packet(r/d):020X}'
        short_square.append(score_controls(dict(bits=bits,mode=mode,both=both),run))
    for p1,p2,bits in itertools.product(range(32,37),list(range(32,41))+[64],[32,33,34,35,36,40,64,67]):
        if p2<p1:continue
        joint.append(score_controls(dict(p1=p1,p2=p2,coefficient_bits=bits),lambda r:product_code(r,p1,p2,bits)))
    fit=[r for r in joint if r['matches']==len(rows)]
    assert len(xy)==336 and max(r['matches'] for r in xy)==1304
    assert len(short_square)==78 and max(r['matches'] for r in short_square)==1353
    assert len(joint)==320 and len(fit)==16
    assert any(r['p1']==34 and r['p2']==64 and r['coefficient_bits']==34 for r in fit)
    fresh=json.loads(a.observations.read_text());assert fresh['short_mismatches']==0 and fresh['cases']==2048
    fresh_rows={r['angle']:r for r in fresh['results'] if r['rc']==0}
    alias_challenge=[]
    for profile in fit:
        failures=[]
        for s,row in fresh_rows.items():
            actual=product_code(m.decode(int(s,16)),profile['p1'],profile['p2'],profile['coefficient_bits'])
            if actual!=row['result']:failures.append(s)
        alias_challenge.append(dict(p1=profile['p1'],p2=profile['p2'],coefficient_bits=profile['coefficient_bits'],failures=failures))
    # Invert A per input exponent and unrestricted B globally. This excludes
    # a simple exponent-only A switch or a scalar-B fix within the old kernel.
    groups={};bl=bu=None;blw=buw=None;bhi=constants('nearest','ceil')[1]
    for s,row,r in rows:
        target=int(row['result'],16)
        def code(k):return encode_ratio(r.numerator<<66,r.denominator*k)
        lo,hi=1,1<<67
        while lo<hi:
            mid=(lo+hi)//2
            if code(mid)<=target:hi=mid
            else:lo=mid+1
        first=lo;lo,hi=1,1<<67
        while lo<hi:
            mid=(lo+hi+1)//2
            if code(mid)>=target:lo=mid
            else:hi=mid-1
        last=lo;assert first<=last and code(first)==target and code(last)==target
        lower=first-1+r*(1<<65)-F(bhi,32)*r*r;upper=last+r*(1<<65)-F(m.B,32)*r*r
        exponent=(int(s,16)>>64)-16383;g=groups.setdefault(exponent,dict(lower=lower,upper=upper,lower_witness=s,upper_witness=s,count=0));g['count']+=1
        if lower>g['lower']:g.update(lower=lower,lower_witness=s)
        if upper<g['upper']:g.update(upper=upper,upper_witness=s)
        lower_b=(first-1-m.A+r*(1<<65))*32/(r*r);upper_b=(last-m.A+r*(1<<65))*32/(r*r)
        if bl is None or lower_b>bl:bl,blw=lower_b,s
        if bu is None or upper_b<bu:bu,buw=upper_b,s
    assert groups[-16]['lower']>groups[-16]['upper'] and bl>bu
    grouped=[dict(exponent=e,count=g['count'],empty=g['lower']>=g['upper'],lower_minus_A=str(g['lower']-m.A),
             upper_minus_A=str(g['upper']-m.A),lower_witness=g['lower_witness'],upper_witness=g['upper_witness']) for e,g in sorted(groups.items())]
    # Existing full-domain data still reject general reconstruction.
    failures=[s for s,r in allrows.items() if evaluate(int(s,16))['result']!=r['result']]
    assert len(failures)==21
    sources=['tools/check_f2xm1_short_product_study.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-short-product-study-v1',passed=True,calibration_seed_inputs=len(rows),
        xy_transfer_profiles=xy,short_square_profiles=short_square,coupled_operand_profiles=joint,
        fitting_labels=16,fresh_alias_challenge=alias_challenge,
        selection='Fewest cuts: keep second square operand64; uniform34-bit truncation for the other multiplicand of each product. Coefficient32..35 labels have identical numeric value. Not a unique native control identification.',
        per_exponent_A_cells=grouped,global_B_cells=dict(empty=True,lower_minus_B=str(bl-m.B),upper_minus_B=str(bu-m.B),lower_witness=blw,upper_witness=buw),
        general_failures=failures,general_profile_rejected=True,native_capture=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in inputs+[a.observations]},
        qualification='Public replay of own pre-capture exploration, authored afterwards. Chosen model/source/plan were separately frozen before fresh512-input capture. Empty coefficient cells constrain the old exact-square kernel only; no source microcode/ROM or later-FPU gold.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,training=len(rows),fitting_labels=16,fresh_alias_survivors=sum(not r['failures'] for r in alias_challenge),general_failures=len(failures))))


if __name__=='__main__':main()
