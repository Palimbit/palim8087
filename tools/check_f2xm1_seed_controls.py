# SPDX-License-Identifier: GPL-3.0-or-later
"""Finite own denominator-control hypotheses; not a decode of native microcode."""
import argparse,hashlib,itertools,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain',
        'f2xm1-reconstruction-observations','f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results']
          if r['pc']==3 and r['rc']==0 and 16320<=int(r['angle'],16)>>64<=16367}
    rows={s:r for s,r in rows.items() if not m.reduction(int(s,16))[1]}
    stages=lambda widths:[(0,'floor')]+[(bits,mode) for bits in widths for mode in ['floor','nearest','ceil']]
    profiles=list(itertools.product(stages([67,68]),stages([32,64,67,68]),stages([67,68])))
    prepared=[]
    for s,r in rows.items():
        x=m.decode(int(s,16));linear=F(m.A,1<<66)-x/2;quad=F(m.B,1<<71)*x*x
        prepared.append((s,r,x,{c:m.quantize(linear,*c) for c in stages([67,68])},
                                {c:m.quantize(quad,*c) for c in stages([32,64,67,68])}))
    scores=[];comparisons=0
    for pre,quad,post in profiles:
        failures=[];matches=0
        for s,r,x,ls,qs in prepared:
            d=m.quantize(ls[pre]+qs[quad],*post);code=f'{m.packet(x/d):020X}';comparisons+=1
            if code==r['result']:matches+=1
            elif len(failures)<3:failures.append(dict(angle=s,expected=r['result'],actual=code,denominator=str(d)))
        scores.append(dict(linear=pre,quadratic=quad,final=post,matches=matches,total=len(prepared),failure_witnesses=failures))
    scores.sort(key=lambda v:-v['matches'])
    sources=['tools/check_f2xm1_seed_controls.py','verification/f2xm1_reconstruction_words_reference.py',
             'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
             'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
             'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
             'verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-denominator-control-survey-v1',passed=True,
        unique_seed_inputs=len(prepared),profiles=len(profiles),comparisons=comparisons,scores=scores,
        fitting_profiles=sum(v['matches']==len(prepared) for v in scores),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_profile_changed=False,
        qualification='Calibration of finite own staged denominator families on existing software observations. No source microcode/ROM imported, no proof excluding other algorithms, no independent prediction or physical control selection.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(inputs=len(prepared),profiles=len(profiles),fitting=result['fitting_profiles'],best=scores[:2])))


if __name__=='__main__':main()
