# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the frozen software hypothesis and summarize unmodeled observations."""
import argparse,collections,hashlib,json,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny_precision_reference import evaluate
from f2xm1_tiny_interval_reference import evaluate as old
from f2xm1_reference import PRECISIONS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--observations',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    d=json.loads(a.observations.read_text());assert d['capture_checks_passed'] and d['frozen_before_capture']
    checks=0;admitted=ambiguous=0;faults=collections.Counter();groups=collections.defaultdict(list)
    for row in d['results']:
        raw=int(row['angle'],16);actual=int(row['result'],16);pc=row['pc'];rc=row['rc']
        if not row['modeled']:groups[(row['angle'],pc)].append(row);continue
        predicted=evaluate(raw,rc,pc);assert predicted==row['prediction'];checks+=1
        if predicted['unsupported']:
            assert predicted['ambiguous'] and predicted['lower']<=actual<=predicted['upper'];checks+=1;ambiguous+=1;continue
        assert predicted['data']==actual;checks+=1;admitted+=1
        if pc!=3:
            faults['ignore-PC']+=evaluate(raw,rc,3)['data']!=actual
            sig=actual&((1<<64)-1);mask=(1<<(64-PRECISIONS[pc]))-1
            faults['final-PC-grid']+=bool(sig&mask)
            faults['drop-reduced-sticky']+=rc==2 and bool(sig&1)
        faults['old-domain-limit']+=raw>>64==16319
    rng=random.Random(0x8087c0)
    for _ in range(5000):
        raw=(rng.randrange(2,16319)<<64)|rng.randrange(1<<63,1<<64)
        for rc in range(4):assert evaluate(raw,rc,3)==old(raw,rc);checks+=1
    assert len(faults)==4 and all(faults.values())
    summary=[]
    for pc in [0,2,3]:
        values=[rows for (_,group_pc),rows in groups.items() if group_pc==pc]
        flat=[r for rows in values for r in rows]
        summary.append(dict(pc=pc,angles=len(values),observations=len(flat),
            RC_invariant_angles=sum(len({r['result'] for r in rows})==1 for rows in values),
            encodings=dict(collections.Counter(r['mathematical_comparison']['output_encoding'] for r in flat)),
            within_mathematical_three_units64=sum(r['mathematical_comparison']['relative_error_less_than_three'] for r in flat)))
    sources=['verification/f2xm1_tiny_precision_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/f2xm1_reference.py','tools/check_f2xm1_precision_profile.py']
    receipt=dict(schema='palim8087-f2xm1-precision-profile-check-v1',passed=True,checks=checks,admitted=admitted,ambiguous=ambiguous,
        deliberate_model_fault_witnesses=dict(faults),unmodeled_survey=summary,
        observations_sha256=hashlib.sha256(a.observations.read_bytes()).hexdigest(),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        original_controls_qualified=False,native_capture=False,
        qualification='New software validation only. PC3 equivalence is checked in the old range. Unmodeled survey does not determine silicon results or permit extending the linear profile above exponent -64.')
    a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,checks=checks,admitted=admitted,ambiguous=ambiguous)))


if __name__=='__main__':main()
