# SPDX-License-Identifier: GPL-3.0-or-later
"""Own shift-scaled real gain cells; no fitted native controls or RTL."""
import argparse
import hashlib
import itertools
import json
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from check_f2xm1_isolated_affine_cells import constraints


def certificate(rows):
    lo,hi,lw,uw,same=constraints(rows)
    rejected=bool(same or (lo is not None and hi is not None and lo>hi))
    core=sorted(set(same or ((lw or [])+(uw or [])))) if rejected else []
    if core:
        cl,ch,_,_,equal=constraints([rows[i] for i in core])
        assert equal or (cl is not None and ch is not None and cl>ch)
    def record(r):return dict(angle=r['angle'],index=r['index'],x=str(r['y']),lower=str(r['low']),upper=str(r['high']))
    return dict(inputs=len(rows),excluded=rejected,lower=str(lo) if lo is not None else None,
                upper=str(hi) if hi is not None else None,core=[record(rows[i]) for i in core])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    source=ROOT/'evidence/f2xm1-isolated-affine-cells.json';base=json.loads(source.read_text())
    for s,h in base['source_git_lf_sha256'].items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    indices={c['angle']:p['index'] for p in base['profiles'] if isinstance(p['index'],int) for c in p['cells']}
    original=next(p['cells'] for p in base['profiles'] if p['index']=='shared-shift-gains')
    assert len(original)==len(indices)==134
    profiles=[];checks=0
    for en,ed in itertools.product([-1,0,1],repeat=2):
        rows=[]
        for c in original:
            i=indices[c['angle']];y=F(c['seed_ratio']);fn=F(2)**(en*i);fd=F(2)**(ed*i)
            l,h=F(c['lower']),F(c['upper'])
            x=fn*y/fd;lo=(l-y-1)/fd;hi=(h-y-1)/fd
            for alpha,beta in itertools.product([F(0),F(1),F(-1),F(1,1<<66)],repeat=2):
                raw=(1+alpha*fn)*y+(1+beta*fd)
                transformed=alpha*x+beta
                assert raw-y-1==fd*transformed
                assert (l<=raw<=h)==(lo<=transformed<=hi)
                checks+=1
            rows.append(dict(angle=c['angle'],index=i,y=x,low=lo,high=hi))
        profiles.append(dict(N_scale_exponent=en,D_scale_exponent=ed,**certificate(rows)))
    parity=[]
    for bit in [0,1]:
        rows=[dict(angle=c['angle'],index=indices[c['angle']],y=F(c['seed_ratio']),low=F(c['lower']),high=F(c['upper']))
              for c in original if indices[c['angle']]%2==bit]
        parity.append(dict(parity=bit,**certificate(rows)))
    assert all(p['excluded'] for p in profiles) and parity[0]['excluded']
    sources=dict(base['source_git_lf_sha256'])
    sources['tools/check_f2xm1_shift_gain_cells.py']=hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    result=dict(schema='palim8087-f2xm1-shift-gain-cells-v1',passed=True,isolated_inputs=134,
        form='floor68(N+2^-i*((1+alpha*2^(en*i))*N+(1+beta*2^(ed*i))*D))',
        scaled_families=profiles,parity_groups=parity,independent_parity_gain_family_excluded=any(p['excluded'] for p in parity),
        transformation_checks=checks,exclusion_core_checks=sum(p['excluded'] for p in profiles+parity),
        source_git_lf_sha256=sources,input_receipts_sha256={str(source):hashlib.sha256(source.read_bytes()).hexdigest()},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,profile_selected=False,
        qualification='Fixed own seed/D/reduction, floor68 isolated transfer and final RNE64 cells. Nine all-real alpha/beta families, en/ed independently -1/0/1; plus common gains independently by index parity. Empty closed outer cells are conditional exclusions, not original shift/control semantics. The feasible odd-index outer group does not validate a complete model. No new observations, per-index correction table or selected hardware constants; twenty-one general PC3/RC0 errors remain open.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(excluded_scaled=sum(p['excluded'] for p in profiles),parity=[dict(parity=p['parity'],inputs=p['inputs'],excluded=p['excluded']) for p in parity],checks=checks)))


if __name__=='__main__':main()
