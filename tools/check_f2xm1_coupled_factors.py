# SPDX-License-Identifier: GPL-3.0-or-later
"""Own coupled log/transfer/reconstruction study, not original control decode."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_reference import ideal,rank
from check_f2xm1_factor_transfers import SCALE,integer,quant,packet
from check_f2xm1_reduction_transfers import divisor

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    originals=[(s,row['result'],integer(m.decode(int(s,16)))) for s,row in rows.items()]
    scores=[];best=-1;best_profiles=[]
    # Joint changes are necessary to test compensation; no table chosen from fit.
    for tb,tm,offset in itertools.product(range(64,70),['floor','nearest','ceil','odd'],range(-1,3)):
        table=[]
        for row in m.constants():
            i=row['index'];lo=m.F(row['lower'])*(1<<(tb-1+i));hi=m.F(row['upper'])*(1<<(tb-1+i))
            if tm=='nearest':lo+=m.F(1,2);hi+=m.F(1,2)
            w=lo.numerator//lo.denominator;assert w==hi.numerator//hi.denominator
            if tm=='ceil':w+=1
            elif tm=='odd':w|=1
            table.append((i,(w+offset)<<(SCALE-tb+1-i)))
        prepared=[]
        for s,expected,x in originals:
            r=x;q=[]
            for i,v in table:
                if r>v:r-=v;q.append(i)
            r=quant(r,64,'nearest');prepared.append((s,expected,r,divisor(r),q))
        for ib,ob,om in itertools.product([0,67,68],[66,67,68,69],['floor','nearest','ceil','odd']):
            failures=[];seed_failures=0
            for s,expected,n,d,q in prepared:
                for i in reversed(q):n=quant(n+(quant(n+d,ib,'floor')>>i),ob,om)
                actual=packet(n,d)
                if actual!=expected:
                    failures.append(dict(angle=s,expected=expected,actual=actual));seed_failures+=not q
            entry=dict(table_bits=tb,table_mode=tm,table_offset=offset,addition_bits=ib,
                numerator_bits=ob,numerator_mode=om,matches=len(rows)-len(failures),seed_failures=seed_failures)
            scores.append(entry)
            if entry['matches']>best:best=entry['matches'];best_profiles=[]
            if entry['matches']==best:best_profiles.append(dict(**entry,failures=failures))
    failures=json.loads((ROOT/'evidence/f2xm1-short-product-rtl.json').read_text())['general_failures']
    math=[]
    for r in failures:
        exact=ideal(int(r['angle'],16));e=int(r['expected'],16);v=int(r['prediction']['result'],16)
        math.append(dict(angle=r['angle'],ideal_rne64=f'{exact:020X}',software_distance=rank(e)-rank(exact),RTL_profile_distance=rank(v)-rank(exact)))
    sources=['tools/check_f2xm1_coupled_factors.py','tools/check_f2xm1_reduction_transfers.py','tools/check_f2xm1_factor_transfers.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-coupled-factors-v1',passed=True,inputs=len(rows),profiles=len(scores),
        best_matches=best,scores=scores,best_profiles=best_profiles,certified_math_for_21_failures=math,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs+[ROOT/'evidence/f2xm1-short-product-rtl.json']},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Own coupled generated-log quantization, pre-addition precision and numerator precision calibration. A mathematical nearest result is not original8087 gold; E8087 is a software observation. No ROM, firmware or third-party arithmetic code imported.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(rows),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles][:12])))

if __name__=='__main__':main()
