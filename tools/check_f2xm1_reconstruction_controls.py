# SPDX-License-Identifier: GPL-3.0-or-later
"""Own negative reconstruction/table experiments with the frozen short seed."""
import argparse,hashlib,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator


def fixed(v,unit,mode):
    n,d=(v/unit).as_integer_ratio();word,tail=divmod(n,d)
    if mode=='nearest':word+=2*tail>d or (2*tail==d and word&1)
    elif mode=='ceil':word+=bool(tail)
    elif mode=='odd':word|=int(bool(tail))
    return word*unit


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
    table_scores=[]
    for bits,mode,offset in itertools.product(range(64,68),['floor','nearest','ceil','odd'],range(-1,3)):
        table=[]
        for row in m.constants():
            scale=1<<(bits-1+row['index']);lo=F(row['lower'])*scale;hi=F(row['upper'])*scale
            if mode=='nearest':lo+=F(1,2);hi+=F(1,2)
            word=lo.numerator//lo.denominator;assert word==hi.numerator//hi.denominator
            if mode=='ceil':word+=1
            if mode=='odd':word|=1
            word=(word<<(67-bits))+offset;table.append((row['index'],F(word,1<<(66+row['index']))))
        failures=[]
        for s,row in rows.items():
            r=m.decode(int(s,16));q=[]
            for index,angle in table:
                if r>angle:r-=angle;q.append(index)
            r=m.quantize(r,64,'nearest');n=r;d=denominator(r)
            for index in reversed(q):n=m.quantize(n+(n+d)/(1<<index),68,'floor')
            actual=f'{m.packet(n/d):020X}'
            if actual!=row['result']:failures.append(s)
        table_scores.append(dict(bits=bits,mode=mode,offset=offset,matches=len(rows)-len(failures),failures=failures))
    prepared=[]
    for s,row in rows.items():
        r,q=m.reduction(int(s,16))
        if not q:continue
        r=m.quantize(r,64,'nearest');prepared.append((s,row,r,denominator(r),q))
    fixed_scores=[]
    for anchor,mode,always,last in itertools.product(range(-70,-62),['floor','nearest','ceil','odd'],[False,True],[1,2]):
        failures=[]
        for s,row,r,d,q in prepared:
            n=r
            for index in range(16,last-1,-1):
                if index in q:n+=(n+d)/(1<<index)
                if always or index in q:n=fixed(n,F(2)**(anchor-index),mode)
            if f'{m.packet(n/d):020X}'!=row['result']:failures.append(s)
        fixed_scores.append(dict(anchor=anchor,mode=mode,always=always,last=last,matches=len(prepared)-len(failures),failures=failures))
    assert len(table_scores)==64 and max(r['matches'] for r in table_scores)==1791
    assert len(prepared)==440 and len(fixed_scores)==128 and max(r['matches'] for r in fixed_scores)==419
    sources=['tools/check_f2xm1_reconstruction_controls.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-reconstruction-controls-v1',passed=True,inputs=1810,factored_inputs=440,
        table_profiles=table_scores,fixed_window_profiles=fixed_scores,candidate_rejected=True,
        native_capture=False,original_controls_qualified=False,RTL_table_changed=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        qualification='Own uniform generated-table precision/offset and fixed-window reconstruction experiments. Best table still fails19 known inputs and is not selected from fit; no imported ROM words, native loop/GRS assignment or new capture qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,table_profiles=64,best_table_matches=1791,table_total=1810,fixed_profiles=128,best_fixed_matches=419,fixed_total=440)))


if __name__=='__main__':main()
