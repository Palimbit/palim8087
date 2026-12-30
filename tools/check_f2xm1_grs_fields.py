# SPDX-License-Identifier: GPL-3.0-or-later
"""Own GRS field/anchor finite study with rational shift certificates."""
import argparse,hashlib,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet
from check_f2xm1_reduction_transfers import divisor
from f2xm1_grs_fields_reference import field,reconstruct
from grs_shift_reference import encode,witnesses

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prep=[];checks=0;ambiguities=[]
    for s,row in rows.items():
        r,q=m.reduction(int(s,16))
        if not q:continue
        n=integer(m.quantize(r,64,'nearest'));d=divisor(n);prep.append((s,row['result'],n,d,q))
        for i in q:
            for exponent in [-i,-i+1]:
                drop=SCALE+exponent-66
                for v in [n,n>>i,d>>i]:
                    for jam in [False,True]:
                        z,info=field(v,drop,jam,7);scaled=F(v,1<<drop)
                        w=int(scaled);tail=scaled-w
                        expected=(w|int(bool(tail))) if jam else w
                        assert z==expected<<drop;checks+=1
                        if jam:
                            assert encode(scaled)==expected
                            prefix=expected&~1
                            assert (scaled==prefix if not expected&1 else prefix<scaled<prefix+2)
                    word=info['word']
                    if word&1 and len(ambiguities)<12:
                        a,b=witnesses(word)[0],witnesses(word)[-1]
                        assert encode(2*a)!=encode(2*b)
                        ambiguities.append(dict(angle=s,index=i,word=str(word),left_scale=1,
                            lower_witness=str(a),upper_witness=str(b),lower_encoding=str(encode(2*a)),upper_encoding=str(encode(2*b))))
    assert len(prep)==440
    scores=[];best=-1;best_profiles=[]
    for bits,anchor,jam,mask,site,order,norm in itertools.product(range(65,70),
            ['factor','factor-plus-one','sum'],[False,True],range(8),['operands','result'],['combined','separate'],[False,True]):
        c=dict(bits=bits,anchor=anchor,jam=jam,mask=mask,site=site,order=order,normalize=norm);failed=[]
        for s,expected,n,d,q in prep:
            n,_=reconstruct(n,d,q,c);actual=packet(n,d)
            if actual!=expected:failed.append(dict(angle=s,expected=expected,actual=actual))
        entry=dict(**c,matches=len(prep)-len(failed));scores.append(entry)
        if entry['matches']>best:best=entry['matches'];best_profiles=[]
        if entry['matches']==best:best_profiles.append(dict(**entry,failures=failed))
    failure_rows=json.loads((ROOT/'evidence/f2xm1-short-product-rtl.json').read_text())['general_failures']
    controls=dict(bits=67,anchor='factor',jam=True,mask=7,site='operands',order='separate',normalize=False)
    traces=[]
    for r in failure_rows:
        raw=int(r['angle'],16);rem,q=m.reduction(raw);n=integer(m.quantize(rem,64,'nearest'));d=divisor(n)
        answer,states=reconstruct(n,d,q,controls,True)
        traces.append(dict(angle=r['angle'],software=r['expected'],current_profile=r['prediction']['result'],
            diagnostic_result=packet(answer,d),controls=controls,states=states))
    sources=['tools/check_f2xm1_grs_fields.py','verification/f2xm1_grs_fields_reference.py',
        'tools/check_f2xm1_factor_transfers.py','tools/check_f2xm1_reduction_transfers.py',
        'verification/grs_shift_reference.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-grs-fields-v1',passed=True,inputs=len(rows),factored_inputs=len(prep),
        profiles=len(scores),best_matches=best,scores=scores,best_profiles=best_profiles,
        rational_alignment_checks=checks,sticky_left_ambiguities=ambiguities,diagnostic_traces=traces,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs+[ROOT/'evidence/f2xm1-short-product-rtl.json']},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Own fixed/common-anchor alignment, bitwise OR-tail and low3-bit masks. Jammed bit patterns are not exact real values; twelve interval witnesses show irreversible left scaling. Calibration only, no original control selection.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(prep),checks=checks,best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:8])))

if __name__=='__main__':main()
