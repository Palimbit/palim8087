# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exact common N/D scale and final numerator-transfer controls."""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator

def cut(v,bits,mode):
    if mode!='odd':return m.quantize(v,bits,mode)
    unit=m.F(2)**(m.exponent_of(v)-bits+1);w,t=divmod(v,unit)
    return (int(w)|int(bool(t)))*unit

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    source=ROOT/'evidence/f2xm1-residual-pair-observations.json';c=json.loads(source.read_text());prepared=[]
    for pair in c['pairs']:
        r,q=m.reduction(int(pair['angle'],16));r=m.quantize(r,64,'nearest');prepared.append((pair,r,denominator(r),q))
    scores=[];best=-1;best_profiles=[];identity_checks=0
    for scale,bits,mode in itertools.product([m.F(1),m.F(3),m.F(1,3)],range(64,69),['floor','nearest','ceil','odd']):
        failures=[]
        for pair,r,d,q in prepared:
            n=r*scale;dd=d*scale;assert n/dd==r/d;identity_checks+=1
            for i in reversed(q):n=cut(n+(n+dd)/(1<<i),bits if i==q[0] else 68,mode if i==q[0] else 'floor')
            actual=f'{m.packet(n/dd):020X}'
            if actual!=pair['previous_result']:failures.append(dict(angle=pair['angle'],expected=pair['previous_result'],actual=actual))
        entry=dict(common_scale=str(scale),last_bits=bits,last_mode=mode,matches=len(prepared)-len(failures));scores.append(entry)
        if entry['matches']>best:best=entry['matches'];best_profiles=[]
        if entry['matches']==best:best_profiles.append(dict(**entry,failures=failures))
    sources=['tools/check_f2xm1_final_scaled_transfer.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-final-scaled-transfer-v1',passed=True,inputs=len(prepared),profiles=len(scores),
        best_matches=best,scores=scores,best_profiles=best_profiles,common_scale_identity_checks=identity_checks,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        input_receipts_sha256={str(source):hashlib.sha256(source.read_bytes()).hexdigest()},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Exact common scales1,3,1/3 of existing N,D, floor68 at earlier taken steps and one final64..68 transfer. Hypotheses only, not decoded original scale. All known factored inputs retained; no passing chip claim.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(profiles=len(scores),best_matches=best,total=len(prepared),best_controls=[{k:v for k,v in s.items() if k!='failures'} for s in best_profiles])))

if __name__=='__main__':main()
