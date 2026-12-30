# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded counterexample-guided search of global constant aliases, offline.

This is fitting already observed software data, never blind validation or
proof of ROM identity. All controls besides the constant offsets stay fixed.
"""
import argparse,hashlib,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_constant_isolation_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--isolation',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    paths=[a.isolation,ROOT/'evidence/e8087-numerics.json',ROOT/'evidence/e8087-reconstruction-comparison.json',ROOT/'evidence/e8087-reconstruction-gaps.json']
    r,old,last,gaps=[json.loads(f.read_text(encoding='utf-8')) for f in paths]
    allrows={v['angle']:v for v in old['results'] if v['cw_requested']=='03FF' and 16367<=int(v['angle'],16)>>64<=16382}
    allrows.update({v['angle']:v for v in last['fresh_results'] if v['cohort']!='small-seed-random'})
    allrows.update({v['angle']:v for v in r['observations'] if v['cohort']=='mixed-validation'})
    angles={v['angle'] for v in gaps['cases']}|{v['angle'] for key in ['cached_crosscheck','mixed_validation'] for v in r[key]['disagreements']}
    working={k:allrows[k] for k in angles};domains={v['index']:v['offsets_still_consistent'] for v in r['validation']}
    vector=tuple(r['calibration']['representative_offsets']);events=[];evaluations=0
    def misses(vector,rows):
        nonlocal evaluations
        bad=[]
        for k,v in rows.items():
            predicted=evaluate(int(k,16),vector);evaluations+=1
            if (predicted['x'],predicted['y'])!=(v['x'],v['y']):bad.append(k)
        return bad
    for epoch in range(3):
        score=len(misses(vector,working))
        for iteration in range(18):
            best=score;chosen=None
            for i,domain in domains.items():
                for d in domain:
                    if vector[i]==d:continue
                    trial=list(vector);trial[i]=d;trial=tuple(trial);value=len(misses(trial,working))
                    if value<best:best=value;chosen=trial
            if chosen is None:
                for i,j in itertools.combinations(range(1,16),2):
                    for di,dj in itertools.product([d for d in [0,1] if d in domains[i] and d!=vector[i]],[d for d in [0,1] if d in domains[j] and d!=vector[j]]):
                        trial=list(vector);trial[i]=di;trial[j]=dj;trial=tuple(trial);value=len(misses(trial,working))
                        if value<best:best=value;chosen=trial
            if chosen is None:break
            vector=chosen;score=best;events.append(dict(epoch=epoch,iteration=iteration,working_cases=len(working),mismatches=score,offsets=vector))
            if not score:break
        remaining=misses(vector,allrows)
        if not remaining:break
        previous=len(working);working.update({k:allrows[k] for k in remaining})
        if len(working)==previous:break
    result=dict(schema='palim8087-constant-alias-search-v1',offsets=vector,events=events,cases=len(allrows),remaining=remaining,evaluations=evaluations,
        input_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths},
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in ['tools/search_e8087_constant_aliases.py','verification/fptan_constant_isolation_reference.py','verification/fptan_reconstruction_reference.py']},
        qualification='Fitting existing software answers; not held-out validation, exhaustive search, authentic constants or native 8087 controls.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(cases=len(allrows),remaining=len(remaining),offsets=vector)))


if __name__=='__main__':main()
