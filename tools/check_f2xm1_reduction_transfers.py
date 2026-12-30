# SPDX-License-Identifier: GPL-3.0-or-later
"""Own generated-log storage and residual-transfer study; not native controls."""
import argparse, functools, hashlib, itertools, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator, SHORT_B
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet

@functools.lru_cache(None)
def divisor(r):
    # Exact common denominator 2**(2*SCALE+71); final ceil to D Q66.
    correction=-(r<<(SCALE+70))+SHORT_B*r*quant(r,34,'floor')
    unit=1<<(2*SCALE+5)
    word=m.A-((-correction)//unit)
    return word<<(SCALE-66)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prepared=[(s,row['result'],integer(m.decode(int(s,16)))) for s,row in rows.items()]
    base=[(v['index'],(v['word']+1)<<(SCALE-66-v['index'])) for v in m.constants()]
    for s,_,_ in prepared:
        r,_=m.reduction(int(s,16));r=m.quantize(r,64,'nearest')
        assert divisor(integer(r))==integer(denominator(r))
    scores=[];best=-1;best_profiles=[]
    for split,tm in itertools.product(range(17),['floor','nearest','ceil']):
        # First split logs stored at64 bits; remaining logs retain generated ceil67.
        table=[(i,quant(v,64,tm) if i<=split else v) for i,v in base]
        for bits,mode in [(0,'floor')]+list(itertools.product(range(64,73),['floor','nearest','ceil','odd'])):
            failed=[]
            for s,expected,x in prepared:
                r=x;q=[]
                for i,v in table:
                    if r>v:r=quant(r-v,bits,mode);q.append(i)
                r=quant(r,64,'nearest');n=r;d=divisor(r)
                for i in reversed(q):n=quant(n+((n+d)>>i),68,'floor')
                actual=packet(n,d)
                if actual!=expected:failed.append(dict(angle=s,expected=expected,actual=actual))
            entry=dict(first64_count=split,table_mode=tm,residual_bits=bits,residual_mode=mode,matches=len(rows)-len(failed))
            scores.append(entry)
            if entry['matches']>best:best=entry['matches'];best_profiles=[]
            if entry['matches']==best:best_profiles.append(dict(**entry,failures=failed))
    sources=['tools/check_f2xm1_reduction_transfers.py','tools/check_f2xm1_factor_transfers.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-reduction-transfers-v1',passed=True,inputs=len(rows),integer_divisor_checks=len(prepared),
        profiles=len(scores),best_matches=best,scores=scores,best_profiles=best_profiles,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Own generated ceil67 logarithms optionally shortened to64 significant bits for a prefix, and normalized residual rounding after taken reductions. No ROM word imported. Calibration only; native table contents, transfers and exceptional behavior unqualified.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(rows),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:12])))

if __name__=='__main__':main()
