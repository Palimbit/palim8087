# SPDX-License-Identifier: GPL-3.0-or-later
"""Own raw-quotient normalization and GRS/anchor hypothesis study."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet
from check_f2xm1_reduction_transfers import divisor
from check_f2xm1_division_order import quotient
from f2xm1_grs_fields_reference import field

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup','f2xm1-short-product-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prepared=[];normalization_counts={0:0,-1:0}
    for s,row in rows.items():
        r,q=m.reduction(int(s,16));n=integer(m.quantize(r,64,'nearest'));d=divisor(n)
        eq=n.bit_length()-d.bit_length()
        if (n<<max(0,-eq))<(d<<max(0,eq)):eq-=1
        en=n.bit_length()-1-SCALE;delta=eq-en
        assert delta in [0,-1];normalization_counts[delta]+=1
        prepared.append((s,row['result'],n,d,q,delta))
    scores=[];best=-1;best_profiles=[]
    for qb,qm in itertools.product(range(65,72),['floor','nearest','ceil','odd']):
        prep=[(s,expected,quotient(n,d,qb+delta,qm),q) for s,expected,n,d,q,delta in prepared]
        for bits,anchor,mode in itertools.product([66,67,68,69],['normalized','factor','factor-plus-one'],['floor','nearest','ceil','odd']):
            failures=[];seed_failed=0
            for s,expected,n,q in prep:
                for i in reversed(q):
                    assert n%(1<<i)==0
                    n+=((n+(1<<SCALE))>>i)
                    if anchor=='normalized':n=quant(n,bits,mode)
                    else:
                        drop=SCALE-i+int(anchor=='factor-plus-one')-bits+1
                        w,t=divmod(n,1<<drop)
                        if mode=='nearest':w+=2*t>(1<<drop) or (2*t==(1<<drop) and w&1)
                        elif mode=='ceil':w+=bool(t)
                        elif mode=='odd':w|=int(bool(t))
                        n=w<<drop
                actual=packet(n,1<<SCALE)
                if actual!=expected:failures.append(dict(angle=s,expected=expected,actual=actual));seed_failed+=not q
            entry=dict(raw_quotient_bits=qb,quotient_mode=qm,output_bits=bits,anchor=anchor,output_mode=mode,
                       matches=len(rows)-len(failures),seed_failures=seed_failed)
            scores.append(entry)
            if entry['matches']>best:best=entry['matches'];best_profiles=[]
            if entry['matches']==best:best_profiles.append(dict(**entry,failures=failures))
    sources=['tools/check_f2xm1_grs_division.py','verification/f2xm1_grs_fields_reference.py',
        'tools/check_f2xm1_factor_transfers.py','tools/check_f2xm1_reduction_transfers.py','tools/check_f2xm1_division_order.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-grs-division-v1',passed=True,inputs=len(rows),normalization_delta_counts=normalization_counts,
        profiles=len(scores),best_matches=best,scores=scores,best_profiles=best_profiles,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Own pre-factor quotient precision anchored to normalized numerator, losing one bit when quotient normalization needs a left shift. Output normalized or factor-scaled. Not a decoded native J14 or rounding predicate; finite calibration only.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(rows),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:8])))

if __name__=='__main__':main()
