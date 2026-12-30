# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare interval and independently observed CORDIC constants, retaining failures."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,source_hashes
from fpatan_pc64_fixed_vector_reference import J,MASK,C,vector,residue,pack


def observed_word(q,path,table):
    total=residue(q)[2]+sum(table[i]<<(15-i) for i in path)
    carry=total.bit_length()-67;v=(total+(4<<carry))>>(3+carry)
    if v==2*J:v=J;carry+=1
    return (16383-16+carry)<<64|v


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','constants','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    scout=json.loads(a.scout.read_bytes());obs=json.loads(a.constants.read_bytes());assert obs['passed'] and obs['counts']==240 and not scout['native_capture']
    hashes=source_hashes(('tools/compare_fpatan_pc64_vector_constants.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_first_rotation_reference.py'))
    table={int(k):int(v,16) for k,v in obs['observed_table'].items()};assert set(table)==set(C) and all(abs(table[i]-C[i])<=1 for i in C)
    counts=Counter();results=[];fails=[]
    for row in scout['results']:
        x,y=(int(row[k],16)&MASK for k in ('x','y'));q,path=vector(x,y,row['gap']);actual=int(row['result'],16);math=pack(q,path);new=observed_word(q,path,table)
        assert math==int(row['predicted'],16) and tuple(row['rotations'])==path
        key=f'{row["source"]}/{row["gap"]}';counts[key]+=1;counts[key+'-math']+=math==actual;counts[key+'-observed']+=new==actual
        record=dict(row,raw_q=f'{q:017X}',observed_constants_prediction=f'{new:020X}');results.append(record)
        if new!=actual:fails.append(record)
    assert source_hashes(hashes)==hashes
    report=dict(schema='palim8087-pc64-fixed-vector-constant-compare-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,scout_sha256=sha256(a.scout.read_bytes()).hexdigest(),constants_sha256=sha256(a.constants.read_bytes()).hexdigest(),counts=counts,results=results,failures=fails)
    out.mkdir(parents=True);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print('math',sum(v for k,v in counts.items() if k.endswith('-math')),'observed',len(results)-len(fails),'fail',len(fails),'total',len(results),'gaps',dict(Counter(r['gap'] for r in fails)),flush=True)
if __name__=='__main__':main()
