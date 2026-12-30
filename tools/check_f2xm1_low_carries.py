# SPDX-License-Identifier: GPL-3.0-or-later
"""Own low-field carry experiments and sticky-information counterexamples."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet
from grs_shift_reference import encode


def add(parts,bits,anchor,index,jam,policy):
    exact=sum(parts)
    exponent=exact.bit_length()-1-SCALE if anchor=='normalized' else -index
    drop=SCALE+exponent-bits+1
    assert drop>=0
    words=[]
    for value in parts:
        word,tail=divmod(value,1<<drop)
        words.append(word|int(jam and bool(tail)))
    if policy=='arithmetic':result=sum(words)
    elif policy=='sticky-or':result=(sum(w>>1 for w in words)<<1)|int(any(w&1 for w in words))
    else:
        assert policy=='blocked-low-carry'
        k=bits-64;mask=(1<<k)-1
        result=(sum(w>>k for w in words)<<k)|(sum(w&mask for w in words)&mask)
    return result<<drop,drop,words


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    source=ROOT/'evidence/f2xm1-residual-pair-observations.json';capture=json.loads(source.read_text())
    assert capture['capture_checks_passed'] and capture['frozen_before_capture']
    for s,h in capture['source_git_lf_sha256'].items():assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    rows=[];alignment_checks=0
    for pair in capture['pairs']:
        r,q=m.reduction(int(pair['angle'],16));n=m.quantize(r,64,'nearest');d=denominator(n)
        rows.append((pair['angle'],pair['previous_result'],integer(n),integer(d),q))
    baseline=[]
    for angle,expected,n,d,q in rows:
        for i in reversed(q):n=quant(n+((n+d)>>i),68,'floor')
        if packet(n,d)!=expected:baseline.append(angle)
    assert len(rows)==440 and len(baseline)==21
    scores=[];best=-1;best_profiles=[]
    for bits,anchor,jam,policy,order,inner in itertools.product([67,68],['normalized','factor'],[False,True],
            ['arithmetic','sticky-or','blocked-low-carry'],['combined','separate'],[False,True]):
        if order=='separate' and inner:continue
        failures=[]
        for angle,expected,n,d,q in rows:
            for i in reversed(q):
                assert n%(1<<i)==0 and d%(1<<i)==0
                nd=quant(n+d,bits,'odd' if jam else 'floor') if inner else n+d
                assert nd%(1<<i)==0
                parts=[n,nd>>i] if order=='combined' else [n,n>>i,d>>i]
                value,drop,words=add(parts,bits,anchor,i,jam,policy)
                # Independent Fraction alignment checks; no assertion that a
                # jammed bit pattern is the exact underlying real sum.
                unit=m.F(1<<drop,1<<SCALE)
                for part,word in zip(parts,words):
                    whole,tail=divmod(m.F(part,1<<SCALE),unit)
                    assert word==(int(whole)|int(jam and bool(tail)))
                    alignment_checks+=1
                n=quant(value,68,'floor')
            actual=packet(n,d)
            if actual!=expected:failures.append(dict(angle=angle,expected=expected,actual=actual))
        failed={r['angle'] for r in failures};old=set(baseline)
        score=dict(bits=bits,anchor=anchor,jam=jam,policy=policy,order=order,inner_cut=inner,matches=440-len(failures),
                   baseline_corrected=len(old-failed),baseline_regressions=len(failed-old))
        scores.append(score)
        if score['matches']>best:best=score['matches'];best_profiles=[]
        if score['matches']==best:best_profiles.append(dict(**score,failures=failures))
    # A jammed low bit describes an interval, not a numeric bit. Identical
    # encoded operands admit three distinct encoded exact sums.
    prefixes=[0,2,4,6,1<<32,(1<<32)+2,1<<62,(1<<62)+2]
    witnesses=[];sticky_checks=0
    for pa,pb in itertools.product(prefixes,repeat=2):
        sums=[]
        for ta,tb in [(m.F(1,4),m.F(1,4)),(m.F(1,4),m.F(7,4)),(m.F(7,4),m.F(7,4))]:
            assert encode(pa+ta)==pa+1 and encode(pb+tb)==pb+1;sticky_checks+=2
            sums.append(encode(pa+ta+pb+tb));sticky_checks+=1
        assert sums==[pa+pb+1,pa+pb+2,pa+pb+3]
        witnesses.append(dict(a_word=str(pa+1),b_word=str(pb+1),possible_sum_words=list(map(str,sums))))
    sources=dict(capture['source_git_lf_sha256'])
    for s in ['tools/check_f2xm1_low_carries.py','tools/check_f2xm1_factor_transfers.py','verification/grs_shift_reference.py']:
        h=hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest();assert s not in sources or sources[s]==h;sources[s]=h
    result=dict(schema='palim8087-f2xm1-low-carries-v1',passed=True,inputs=440,baseline_matches=419,profiles=len(scores),
        best_matches=best,scores=scores,best_profiles=best_profiles,alignment_checks=alignment_checks,
        sticky_interval_checks=sticky_checks,ambiguous_sticky_pairs=witnesses,
        source_git_lf_sha256=sources,input_receipts_sha256={str(source):hashlib.sha256(source.read_bytes()).hexdigest()},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,profile_selected=False,
        qualification='Fixed own reducer/RNE64 short seed/D. Uniform field-alignment and carry hypotheses, final floor68 then exact RNE64 quotient.67/68 coordinate widths do not identify native registers or four physical GRS bits. Both arithmetic and OR treatment of two jammed sticky bits lose possible real-tail information; certificates show ambiguity, not native behavior. No candidate controls selected; twenty-one baseline errors remain open.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best=best,alignment_checks=alignment_checks,sticky_checks=sticky_checks,
        best_controls=[{k:v for k,v in p.items() if k!='failures'} for p in best_profiles])))


if __name__=='__main__':main()
