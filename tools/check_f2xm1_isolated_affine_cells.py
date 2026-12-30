# SPDX-License-Identifier: GPL-3.0-or-later
"""Own all-real affine inverse-factor cells, fixed seed/D; not native controls."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator
from check_f2xm1_residual_pairs import cell


def constraints(rows):
    lower=upper=None; lw=uw=None; same=None
    for i,r in enumerate(rows):
        for j,s in enumerate(rows):
            dy=s['y']-r['y']; gap=s['high']-r['low']
            if not dy:
                if gap<0:same=[i,j]
            elif dy>0:
                bound=gap/dy
                if upper is None or bound<upper:upper=bound;uw=[i,j]
            else:
                bound=gap/dy
                if lower is None or bound>lower:lower=bound;lw=[i,j]
    return lower,upper,lw,uw,same


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    source=ROOT/'evidence/f2xm1-residual-pair-observations.json';capture=json.loads(source.read_text())
    assert capture['capture_checks_passed'] and capture['frozen_before_capture']
    for s,h in capture['source_git_lf_sha256'].items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    groups={}; inverse_checks=0; no_grid=[]
    for pair in capture['pairs']:
        r,q=m.reduction(int(pair['angle'],16))
        if len(q)!=1:continue
        r=m.quantize(r,64,'nearest');d=denominator(r)
        low,high=cell(int(pair['previous_result'],16))
        first=m.quantize(low*d,68,'ceil');last=m.quantize(high*d,68,'floor')
        if first>last:
            no_grid.append(pair['angle']);continue
        successor=last+m.F(2)**(m.exponent_of(last)-67)
        assert m.quantize(first,68,'floor')==first and m.quantize(last,68,'floor')==last
        assert m.quantize(successor,68,'floor')==successor
        for fraction in [m.F(1,4),m.F(1,2),m.F(3,4)]:
            x=first+(successor-first)*fraction
            assert low*d<=m.quantize(x,68,'floor')<=high*d
            inverse_checks+=1
        groups.setdefault(q[0],[]).append(dict(angle=pair['angle'],expected=pair['previous_result'],
            y=r/d,low=first/d,high=successor/d,d=d,factor=q[0]))
    assert sum(map(len,groups.values()))+len(no_grid)==134
    profiles=[]; certificate_checks=0
    shared=[]
    for rows in groups.values():
        for r in rows:
            scale=m.F(1,1 << r['factor'])
            shared.append({**r,'base':r['y'],'scale':scale,
                           'low':(r['low']-r['y'])/scale,'high':(r['high']-r['y'])/scale})
    for index,rows in list(sorted(groups.items()))+[('shared-shift-gains',shared)]:
        lo,hi,lw,uw,same=constraints(rows)
        rejected=bool(same or (lo is not None and hi is not None and lo>hi))
        core=sorted(set(same or ((lw or [])+(uw or [])))) if rejected else []
        if rejected:
            a,b,_,_,equal=constraints([rows[i] for i in core])
            assert equal or (a is not None and b is not None and a>b)
            certificate_checks+=1
        witness=None
        if not rejected:
            gain=(lo+hi)/2 if lo is not None and hi is not None else lo if lo is not None else hi if hi is not None else m.F(0)
            bl=max(r['low']-gain*r['y'] for r in rows);bh=min(r['high']-gain*r['y'] for r in rows)
            assert bl<=bh
            offset=(bl+bh)/2
            assert all(r['low']<=gain*r['y']+offset<=r['high'] for r in rows)
            # Only report whether the convenient outer witness happens to pack;
            # its coefficients are not adopted as a fitted implementation.
            matches=sum(f'{m.packet(m.quantize((r.get("base",0)+(gain*r["y"]+offset)*r.get("scale",1))*r["d"],68,"floor")/r["d"]):020X}'==r['expected'] for r in rows)
            witness=dict(gain=str(gain),offset=str(offset),forward_matches=matches,total=len(rows),selected=False)
        def record(r):return dict(angle=r['angle'],expected=r['expected'],seed_ratio=str(r['y']),lower=str(r['low']),upper=str(r['high']))
        profiles.append(dict(index=index,inputs=len(rows),
            form='floor68(N+2^-i*(g*N+h*D))' if isinstance(index,str) else 'floor68(a*N+b*D)',
            all_real_affine_family_excluded=rejected,
            gain_lower=str(lo) if lo is not None else None,gain_upper=str(hi) if hi is not None else None,
            lower_pair=[rows[i]['angle'] for i in lw] if lw else None,
            upper_pair=[rows[i]['angle'] for i in uw] if uw else None,
            exclusion_core=[record(rows[i]) for i in core],outer_witness=witness,cells=[record(r) for r in rows]))
    sources=['tools/check_f2xm1_isolated_affine_cells.py','tools/check_f2xm1_residual_pairs.py',
        'verification/f2xm1_tiny_precision_reference.py','verification/f2xm1_residual_pair_reference.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
        'verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-isolated-affine-cells-v1',passed=True,isolated_inputs=134,
        profiles=profiles,no_grid_cases=no_grid,excluded_indices=[p['index'] for p in profiles if p['all_real_affine_family_excluded']],
        inverse_cell_checks=inverse_checks,exclusion_certificate_checks=certificate_checks,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        input_receipts_sha256={str(source):hashlib.sha256(source.read_bytes()).hexdigest()},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,profile_selected=False,
        qualification='Fixed own reducer/RNE64 seed/short D, isolated step floor68(a*N+b*D), final RNE64. All real a,b separately per index, plus one common real g,h in floor68(N+2^-i*(g*N+h*D)) across all indices. Inverse cells closed outer at ties/successor. Fourier-Motzkin pair bounds eliminate the offset exactly for the outer family. Empty intersections prove exclusion only under fixed seed/D/operation order. Feasible per-index witnesses are calibration, not original controls, unseen-data validation or selected implementation. Twenty-one general PC3/RC0 errors remain open.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(inputs=134,excluded=result['excluded_indices'],no_grid=no_grid,checks=inverse_checks,
                          cores=[dict(index=p['index'],inputs=len(p['exclusion_core'])) for p in profiles if p['all_real_affine_family_excluded']])))


if __name__=='__main__':main()
