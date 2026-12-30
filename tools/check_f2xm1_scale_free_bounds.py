# SPDX-License-Identifier: GPL-3.0-or-later
"""Own rational, scale-free outer bounds for positive N/D reconstruction.

For x>0, floor_p(x) lies in [x*(1-2**(1-p)),x]. Consequently a positive
common exact scaling of N,D cannot escape the ratio recurrence envelope.
This is not a proof that an 8087 uses the hypothesized reconstruction.
"""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from check_f2xm1_residual_pairs import cell

def envelope(lo,hi,decisions,bits,overrides=None):
    al=ah=m.F(1);bl=bh=m.F(0)
    for i in reversed(decisions):
        precision=(overrides or {}).get(i,bits)
        factor=1-m.F(1,1<<(precision-1))
        alpha=1+m.F(1,1<<i);beta=m.F(1,1<<i)
        lo=(alpha*lo+beta)*factor;hi=alpha*hi+beta
        al*=alpha*factor;bl=(alpha*bl+beta)*factor
        ah*=alpha;bh=alpha*bh+beta
    return lo,hi,al,bl,ah,bh

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    capture=ROOT/'evidence/f2xm1-residual-pair-observations.json'
    paired=ROOT/'evidence/f2xm1-residual-pair-check.json'
    c=json.loads(capture.read_text());pcheck=json.loads(paired.read_text());observed={(r['angle'],r['rc']):r['result'] for r in c['results']}
    prepared=[]
    for pair in c['pairs']:
        seed=int(observed[pair['residual_input'],0],16);low,high=cell(seed)
        t0,t1=cell(int(pair['previous_result'],16));prepared.append((pair,seed,low,high,t0,t1))
    scores=[];local_checks=0;enclosure_checks=0;cases68=[]
    for bits in range(64,73):
        excluded=[]
        for pair,seed,low,high,t0,t1 in prepared:
            lo,hi,al,bl,ah,bh=envelope(low,high,pair['decisions'],bits)
            assert lo==al*low+bl and hi==ah*high+bh
            required_low=max(m.F(0),(t0-bh)/ah);required_high=(t1-bl)/al
            disjoint=hi<t0 or t1<lo
            gap=max(m.F(0),low-required_high,required_low-high)
            assert (gap>0)==disjoint
            entry=dict(angle=pair['angle'],residual_input=pair['residual_input'],
                external_tiny_domain=(int(pair['residual_input'],16)>>64)<=16319,
                seed_cell=[str(low),str(high)],necessary_initial_ratio=[str(required_low),str(required_high)],
                output_outer=[str(lo),str(hi)],target_cell=[str(t0),str(t1)],
                gap_in_seed_cell_widths=str(gap/(high-low)),disjoint=disjoint)
            if disjoint:excluded.append(entry)
            if bits==68:cases68.append(entry)
            # Validate independent exact rational states with changing common scales.
            for fraction in [m.F(1,4),m.F(1,2),m.F(3,4)]:
                n=low+(high-low)*fraction;d=m.F(1)
                for step,i in enumerate(reversed(pair['decisions'])):
                    scale=[m.F(1),m.F(3),m.F(1,3),m.F(17,16)][step%4]
                    n*=scale;d*=scale;exact=n+(n+d)/(1<<i)
                    rounded=m.quantize(exact,bits,'floor')
                    assert exact*(1-m.F(1,1<<(bits-1)))<=rounded<=exact
                    n=rounded;local_checks+=1
                assert lo<=n/d<=hi;enclosure_checks+=1
        scores.append(dict(bits=bits,excluded=len(excluded),excluded_cases=excluded,
            qualification='Nonempty outer intersections are inconclusive, never numerical passes.'))
    # Precision>=68 cannot enlarge the68 envelope; verify nesting at all inputs.
    nesting=0
    for pair,seed,low,high,t0,t1 in prepared:
        lo68,hi68,*_=envelope(low,high,pair['decisions'],68)
        for bits in range(69,73):
            lo,hi,*_=envelope(low,high,pair['decisions'],bits)
            assert lo68<=lo<=hi<=hi68;nesting+=1
    relaxations=[]
    for entry in [v for v in cases68 if v['disjoint']]:
        pair=next(v for v in c['pairs'] if v['angle']==entry['angle'])
        low,high=cell(int(observed[pair['residual_input'],0],16));t0,t1=cell(int(pair['previous_result'],16))
        allowed=[]
        for i in pair['decisions']:
            lo,hi,*_=envelope(low,high,pair['decisions'],68,{i:67})
            if not (hi<t0 or t1<lo):allowed.append(i)
        relaxations.append(dict(angle=pair['angle'],decisions=pair['decisions'],one67_step_not_excluded=allowed,
            qualification='Necessary outer-envelope compatibility only, not attainable outputs or a selected control.'))
    sources=['tools/check_f2xm1_scale_free_bounds.py','tools/check_f2xm1_residual_pairs.py',
        'verification/f2xm1_residual_pair_reference.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_precision_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
        'verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-scale-free-bounds-v1',passed=True,pairs=len(prepared),precision_bounds=scores,
        cases68=cases68,one_step_relaxations=relaxations,local_rational_checks=local_checks,enclosure_checks=enclosure_checks,nesting_checks=nesting,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        input_receipts_sha256={str(s):hashlib.sha256(s.read_bytes()).hexdigest() for s in [capture,paired]},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Outer relative-error envelopes cover any positive D and arbitrary exact common rescaling before each floor_p reconstruction step. Same modeled factor decisions and standalone seed-cell equivalence assumed. Additional rounding on rescale, altered seed/reduction or other arithmetic are outside the family. Excludes three68+-bit cases, two with ordinary external seeds; not original hardware proof.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(pairs=len(prepared),exclusions={r['bits']:r['excluded'] for r in scores},checks=local_checks+enclosure_checks+nesting)))

if __name__=='__main__':main()
