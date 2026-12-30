# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify existing cumulative DOS campaign already covers numerical witnesses."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['rtl-result','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);receipt_path=ROOT/'evidence/dos-campaign-f2xm1-seed-pair.json'
    dos=json.loads(receipt_path.read_text());folder=Path(dos['delivery_directory'])
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for f,h in dos['delivery_sha256'].items():assert sha(folder/f)==h,f
    manifest=json.loads((folder/'manifest.json').read_text());assert manifest['suite_id']==dos['suite_id']
    cases=[r for module in manifest['modules'] for r in module.get('cases',[]) if r['code']==['d9 f0'] and len(r['stack80'])==1]
    present={(r['stack80'][0],r['cw']) for r in cases}
    rtl=json.loads(a.rtl_result.read_text());assert rtl['passed'] and rtl['candidate_rejected']
    for key,count in [('0',72),('1',103)]:
        witnesses=rtl['numerical_failures'][key];assert len(witnesses)==count
        assert all((angle,'03FF') in present for angle in witnesses),key
    result=dict(schema='palim8087-f2xm1-quotient-DOS-coverage-v1',passed=True,suite_id=dos['suite_id'],
        original_hardware=False,new_campaign_needed=False,main_witnesses_covered=72,quadratic32_witnesses_covered=103,
        expected_rows=dos['expected_rows'],modules=dos['modules'],allocated_720k_bytes=dos['allocated_720k_bytes'],
        source_git_lf_sha256={'tools/check_f2xm1_quotient_coverage.py':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()},
        input_receipts_sha256={str(receipt_path):sha(receipt_path),str(a.rtl_result):sha(a.rtl_result)},
        manifest_sha256=sha(folder/'manifest.json'),
        qualification='Existing PC3/RC0 raw cases cover all known numerical failures of both current profiles. No execution, native numeric result or claim of hardware coverage beyond this input/CW check.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,main_witnesses=72,rejected_control_witnesses=103,new_campaign_needed=False)))


if __name__=='__main__':main()
