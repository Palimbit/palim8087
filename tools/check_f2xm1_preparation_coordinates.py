# SPDX-License-Identifier: GPL-3.0-or-later
"""Own scaled-coordinate/topology hypotheses; no ROM or external code imported."""
import argparse,hashlib,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_reference import ln2_words


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    assert len(rows)==1810
    lo,hi=ln2_words();lower=F(3*(1<<192),hi)*(1<<64);upper=F(3*(1<<192),lo)*(1<<64)
    cword=lower.numerator//lower.denominator
    assert cword==upper.numerator//upper.denominator and 1<<66<=cword<1<<67
    prep=[]
    for s,row in rows.items():
        residual,q=m.reduction(int(s,16));prep.append((s,row,m.quantize(residual,64,'nearest'),q))
    scores=[]
    for cbits,coff,nbits,nmode,dbits,dmode,rbits in itertools.product([64,67],[0,1],[0,64,67],['floor','nearest'],[64,67,68],['floor','nearest','ceil'],[0,67,68]):
        if not nbits and nmode!='floor':continue
        constant_floor=cword>>(67-cbits)
        c=F(constant_floor+coff,1<<(cbits-3));failed=seed_failed=0;witnesses=[]
        for s,row,r,q in prep:
            n=m.quantize(3*r,nbits,nmode);d=m.quantize(c-3*r/2+F(3*m.B,1<<71)*r*r,dbits,dmode)
            for index in reversed(q):n=m.quantize(n+(n+d)/(1<<index),rbits,'floor')
            actual=f'{m.packet(n/d):020X}'
            if actual!=row['result']:
                failed+=1;seed_failed+=not q
                if len(witnesses)<2:witnesses.append(dict(angle=s,expected=row['result'],actual=actual))
        scores.append(dict(constant_bits=cbits,constant_offset=coff,numerator_bits=nbits,numerator_mode=nmode,denominator_bits=dbits,
            denominator_mode=dmode,reconstruction_bits=rbits,matches=len(prep)-failed,seed_failures=seed_failed,failure_witnesses=witnesses))
    assert len(scores)==540 and max(v['matches'] for v in scores if v['constant_bits']==67)==1693
    assert all(v['failure_witnesses'] for v in scores)
    topologies=[]
    for first,stop in [(1,16),(2,16),(2,15)]:
        failed=[];seed_failed=0
        for s,row in rows.items():
            r=m.decode(int(s,16));q=[]
            for item in m.constants()[first-1:stop]:
                angle=F(item['word']+1,1<<(66+item['index']))
                if r>angle:r-=angle;q.append(item['index'])
            r=m.quantize(r,64,'nearest');n=r;d=m.quantize(F(m.A,1<<66)-r/2+F(m.B,1<<71)*r*r,67,'ceil')
            for index in reversed(q):n=m.quantize(n+(n+d)/(1<<index),68,'floor')
            actual=f'{m.packet(n/d):020X}'
            if actual!=row['result']:
                failed.append(dict(angle=s,expected=row['result'],actual=actual,decisions=q));seed_failed+=not q
        topologies.append(dict(first=first,last=stop,matches=len(rows)-len(failed),seed_failures=seed_failed,failures=failed))
    assert [r['matches'] for r in topologies]==[1738,1738,1739]
    sources=['tools/check_f2xm1_preparation_coordinates.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-coordinate-preparation-study-v1',passed=True,inputs=len(rows),
        generated_constant=dict(function='3*log2(e)',floor67_word=cword,exponent=2,lower_scaled=str(lower),upper_scaled=str(upper)),
        scaled_profiles=scores,topologies=topologies,candidate_rejected=True,native_capture=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        qualification='Own algebraic scaled N/D and factor-range hypotheses suggested by qualitative published constant inventory, not its ROM words or code. All tested profiles fail existing software inputs. Fourteen listed logarithms do not prove a native microcode loop bound or qualify a replacement topology.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,scaled_profiles=len(scores),best_scaled_matches=max(v['matches'] for v in scores),
                         best64_matches=max(v['matches'] for v in scores if v['constant_bits']==64),
                         best_topology_matches=1739,total=len(rows),all_rejected=True)))


if __name__=='__main__':main()
