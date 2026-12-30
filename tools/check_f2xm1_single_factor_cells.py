# SPDX-License-Identifier: GPL-3.0-or-later
"""Finite generated-log correction cells for isolated factors; not ROM values."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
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
    grouped={i:[] for i in range(2,17)}
    for s,row in rows.items():
        _,q=m.reduction(int(s,16))
        if len(q)==1:grouped[q[0]].append((s,row['result'],integer(m.decode(int(s,16)))))
    table={v['index']:(v['word']+1)<<(SCALE-66-v['index']) for v in m.constants()};results=[]
    for i,group in grouped.items():
        intersection=set(range(-64,65));cells=[]
        for s,expected,x in group:
            allowed=[]
            for offset in range(-64,65):
                v=table[i]+(offset<<(SCALE-66-i)) if offset>=0 else table[i]-((-offset)<<(SCALE-66-i))
                r=x;decisions=[]
                for j in range(1,17):
                    log=v if j==i else table[j]
                    if r>log:r-=log;decisions.append(j)
                if decisions!=[i]:continue
                n=quant(r,64,'nearest');d=divisor(n);n=quant(n+((n+d)>>i),68,'floor')
                if packet(n,d)==expected:allowed.append(offset)
            cells.append(dict(angle=s,expected=expected,allowed_offsets=allowed));intersection.intersection_update(allowed)
        # Retain an explicit small unsatisfiable core when there is no common offset.
        core=[];remaining=set(range(-64,65))
        for cell in sorted(cells,key=lambda c:len(c['allowed_offsets'])):
            narrowed=remaining.intersection(cell['allowed_offsets'])
            if narrowed!=remaining:core.append(cell);remaining=narrowed
            if not remaining:break
        assert remaining==intersection or not intersection
        if not intersection:
            for cell in list(core):
                trial=[v for v in core if v is not cell]
                common=set(range(-64,65))
                for v in trial:common.intersection_update(v['allowed_offsets'])
                if not common:core=trial
            assert len(core)>=1
        results.append(dict(index=i,observations=len(group),common_offsets=sorted(intersection),empty=not intersection,
                            cells=cells,exclusion_witnesses=core if not intersection else []))
    sources=['tools/check_f2xm1_single_factor_cells.py','tools/check_f2xm1_factor_transfers.py','tools/check_f2xm1_reduction_transfers.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-single-factor-cells-v1',passed=True,offset_range=[-64,64],
        factors=results,isolated_inputs=sum(len(g) for g in grouped.values()),empty_factors=[r['index'] for r in results if r['empty']],
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Finite integer offsets around independently generated ceil67 logs. Other logs, single-decision path, RNE64 transfer, short seed and floor68 reconstruction fixed. Empty cells exclude only this bounded correction family, not all possible constants or original datapath sequences.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(isolated_inputs=result['isolated_inputs'],empty_factors=result['empty_factors'],common_offsets={r['index']:r['common_offsets'] for r in results})))

if __name__=='__main__':main()
