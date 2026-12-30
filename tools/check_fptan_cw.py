# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic integrity/interpretation checks; no emulated or physical 8087 answers."""
import argparse
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

from analyze_8087_suite import FIELDS
from analyze_fptan_cw import groups, study

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT / 'build'):
        parser.error('test output must be below build')
    args.output.mkdir(parents=True,exist_ok=False)
    original = json.loads(args.manifest.read_text(encoding='utf-8'))
    plan = study(original)
    assert plan['eligible_cases'] == 156 and plan['input_groups'] == 69
    assert plan['counts']['PC_comparisons'] == 72 and plan['counts']['RC_comparisons'] == 146
    assert plan['counts']['full_3PC_4RC_groups'] == 6 and not plan['counts']['compared_pairs']
    source = next(cells for cells in groups(original).values() if len(cells) == 12 and all(len(c) == 1 for c in cells.values()))
    original_cases = {(mod['tag'],c['id']):c for mod in original['modules'] for c in mod.get('cases',[])}
    cases = [deepcopy(original_cases[(cell[0]['module'],cell[0]['id'])]) for cell in source.values()]
    manifest = dict(schema='palim8087-suite-v1',suite_id='53594E5448435731',
        modules=[dict(tag='CWSYN',kind='suite',case_count=12,cases=cases)])
    rows = []
    for case in cases:
        env = struct.pack('<7H',int(case['cw'],16),0x3020,0x0FFF,0,0,0,0)
        payload = b''.join(v.to_bytes(10,'little') for v in [0x3FFF8000000000000000,0x3FFC8000000000000000])
        rows.append(dict(case=case['id'],crc16=case['crc16'],cw=case['cw'],poll_sw='3020',status='00',
            pit_start='FFFF',pit_end='FFFF',env_le=env.hex().upper(),save_le=(env+payload+bytes(60)).hex().upper(),
            memory_le='00'*case['capture']))
    collection = dict(suite_id=manifest['suite_id'],modules=[dict(tag='CWSYN',raw_results=rows)],
        declared_origin='SYNTHETIC ANALYZER FIXTURE - NOT HARDWARE',log_sha256={})
    checks = []
    def record(name,condition):
        assert condition, name
        checks.append(name)
    def comparisons(result):
        return result['groups'][0]['comparisons']
    def mutate_word(row,field,offset,xor):
        data=bytearray.fromhex(row[field]);value=int.from_bytes(data[offset:offset+2],'little')^xor
        data[offset:offset+2]=value.to_bytes(2,'little');row[field]=data.hex().upper()
    base = study(manifest,collection)
    record('complete-grid-compares-30-pairs',base['counts']['compared_pairs']==30)
    record('constant-fixture-is-only-equality-on-these-inputs',all(c['coordinates_equal'] for c in comparisons(base)))
    record('no-fidelity-or-origin-certification',base['numerical_pass'] is None and not base['hardware_origin_verified'])
    # A common factor on BOTH coordinates must still register a difference.
    changed = deepcopy(collection)
    for offset in [22,32]:
        data=bytearray.fromhex(changed['modules'][0]['raw_results'][0]['save_le'])
        data[offset:offset+2]=(int.from_bytes(data[offset:offset+2],'little')+1).to_bytes(2,'little')
        changed['modules'][0]['raw_results'][0]['save_le']=data.hex().upper()
    record('common-factor-two-is-visible',study(manifest,changed)['counts']['coordinate_differences']==5)
    changed=deepcopy(collection)
    for field in ['env_le','save_le']:
        mutate_word(changed['modules'][0]['raw_results'][0],field,2,0x20)
    result=study(manifest,changed)
    record('exception-difference-separated-from-data',result['counts']['exception_differences']==5 and result['counts']['coordinate_differences']==0)
    changed=deepcopy(collection)
    mutate_word(changed['modules'][0]['raw_results'][0],'save_le',2,0xC780)
    mutate_word(changed['modules'][0]['raw_results'][0],'env_le',6,0x4321)
    record('undefined-CC-and-pointers-ignored',study(manifest,changed)['counts']['coordinate_differences']==0 and study(manifest,changed)['counts']['compared_pairs']==30)
    for name,mutation in [
        ('timeout',lambda r:r.update(status='01')),
        ('recovery-failure',lambda r:r.update(status='03')),
        ('captured-CW-mismatch',lambda r:mutate_word(r,'env_le',0,0x100)),
        ('snapshot-flags-mismatch',lambda r:mutate_word(r,'save_le',2,1)),
        ('unexpected-TOP',lambda r:[mutate_word(r,f,2,0x800) for f in ['env_le','save_le']]),
        ('empty-ST0-tag',lambda r:[mutate_word(r,f,4,0x3000) for f in ['env_le','save_le']]),
    ]:
        changed=deepcopy(collection);mutation(changed['modules'][0]['raw_results'][0])
        record(name+'-never-counted-as-equality',study(manifest,changed)['counts']['compared_pairs']==25)
    changed=deepcopy(collection);changed['modules'][0]['raw_results'].pop(0)
    record('missing-row-never-counted-as-equality',study(manifest,changed)['counts']['compared_pairs']==25)
    for name,mutation in [
        ('CRC',lambda c:c['modules'][0]['raw_results'][0].update(crc16='0000')),
        ('CW',lambda c:c['modules'][0]['raw_results'][0].update(cw='FFFF')),
        ('duplicate-row',lambda c:c['modules'][0]['raw_results'].append(deepcopy(rows[0]))),
        ('suite-ID',lambda c:c.update(suite_id='WRONG')),
    ]:
        changed=deepcopy(collection);mutation(changed)
        try:study(manifest,changed)
        except ValueError:checks.append(name+'-rejected')
        else:raise AssertionError(name+' was accepted')
    repeated=deepcopy(manifest);replica=deepcopy(cases[0]);replica['id']='FFFE'
    repeated['modules'][0]['cases'].append(replica);repeated['modules'][0]['case_count']+=1
    changed=deepcopy(collection);replica_row=deepcopy(rows[0]);replica_row['case']='FFFE'
    mutate_word(replica_row,'save_le',14,1);changed['modules'][0]['raw_results'].append(replica_row)
    result=study(repeated,changed)
    record('unstable-same-CW-repetition-blocks-attribution',result['counts']['compared_pairs']==25 and any(c['state']=='unstable' for c in result['groups'][0]['cells'].values()))
    # Exercise the public CLI through the existing strict raw-suite validator.
    raw=args.output/'synthetic-raw';raw.mkdir()
    (raw/'SUITE.ID').write_text(manifest['suite_id']+'\n',encoding='ascii')
    (raw/'STATUS.CSV').write_text('module,status\nCWSYN,collected\n',encoding='ascii')
    (raw/'DONE.TXT').write_text('collection-finished\n',encoding='ascii')
    with (raw/'CWSYN.TXT').open('w',encoding='ascii',newline='') as stream:
        stream.write(f'PALIM8087_SUITE_V1,{manifest["suite_id"]},CWSYN,000C,1234,0005,0000\n')
        writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    fixture=args.output/'synthetic-manifest.json';fixture.write_text(json.dumps(manifest),encoding='utf-8')
    output=args.output/'synthetic-analysis.json'
    command=[sys.executable,str(ROOT/'tools/analyze_fptan_cw.py'),'--manifest',str(fixture),'--collection',str(raw),
        '--origin',collection['declared_origin'],'--output',str(output)]
    run=subprocess.run(command,capture_output=True,text=True,timeout=30)
    (args.output/'cli.log').write_text(run.stdout+run.stderr,encoding='utf-8');assert run.returncode==0
    parsed=json.loads(output.read_text());record('raw-suite-CLI-integrity-path',parsed['counts']['compared_pairs']==30 and len(parsed['raw_log_sha256'])==4)
    result=dict(schema='palim8087-fptan-cw-check-v1',passed=True,checks=checks,check_count=len(checks),
        hardware_observations=False,synthetic_answers_only=True,DOS_campaign_modified=False,
        prepared_counts=plan['counts'],eligible_cases=plan['eligible_cases'],input_groups=plan['input_groups'],
        manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
        source_git_lf_sha256={p:hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in
            ['tools/analyze_fptan_cw.py','tools/check_fptan_cw.py','tools/analyze_8087_suite.py','tools/analyze_8087_probe.py']})
    (args.output/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['passed','check_count','prepared_counts']}))


if __name__=='__main__':main()
