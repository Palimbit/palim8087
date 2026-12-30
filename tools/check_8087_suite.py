# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise compiled DOS collectors with synthetic FPU responses, never chip answers."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path);parser.add_argument('--unicorn-path',type=Path)
    parser.add_argument('--run-label',default='synthetic-only')
    args=parser.parse_args()
    if args.unicorn_path:sys.path.insert(0,str(args.unicorn_path.resolve()))
    sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
    import unicorn
    from suite_dos_harness import DOSHarness
    from analyze_8087_suite import analyze_module,analyze_directory
    from suite_batch_harness import check as check_batch
    p=args.build.resolve();manifest=json.loads((p/'manifest.json').read_text())
    for filename,info in manifest['files'].items():
        assert hashlib.sha256((p/'DOS'/filename).read_bytes()).hexdigest()==info['sha256'],filename
    if not args.run_label.replace('-','').isalnum():parser.error('simple run label required')
    output=p/args.run_label;output.mkdir(exist_ok=False)
    (output/'SUITE.ID').write_bytes((manifest['suite_id']+'\r\n').encode())
    results=[];status=['module,status']
    pointer_markers=0
    control_snapshots=0
    for module in manifest['modules']:
        tag=module['tag'];folder=p/(tag if module['kind']=='suite' else 'bcd')
        harness=DOSHarness((p/'DOS'/(tag+'.COM')).read_bytes(),folder/(tag+'.lst'))
        # This stub copies restored SW literally. Its deliberately supplied
        # B=1,IR=0 cases must exercise bounded INIT recovery, not be mistaken
        # for observed 8087 timeout behavior or silently accepted failures.
        expected_timeouts=[]
        for case in module.get('cases',[]):
            if case['name'].startswith('RESTORE-B1-IR0-'):
                image=bytes.fromhex(case['memory_le']);cw=int.from_bytes(image[:2],'little');sw=int.from_bytes(image[2:4],'little')
                assert case['group']=='ENV' and not case['timing'] and (sw&0x8080)==0x8000 and cw==0x3ff
                expected_timeouts.append(case['id'])
        text=harness.run();assert harness.exit==(2 if expected_timeouts else 0),(tag,harness.exit,expected_timeouts)
        (output/(tag+'.TXT')).write_bytes(text.encode('ascii'))
        if module['kind']=='suite':
            result=analyze_module(text,manifest,module)
            assert result['timeouts']==expected_timeouts and not result['recovery_failures'],(tag,result['timeouts'],expected_timeouts)
            assert harness.port_reads==sum(4 for c in module['cases'] if c['timing'])
            cases_by_id={c['id']:c for c in module['cases']}
            for row in result['raw_results']:
                case=cases_by_id[row['case']]
                if case['name'].startswith('PTR-'):
                    data=bytes.fromhex(row['memory_le']);offset=94 if case['name']=='PTR-FNSAVE' else 28
                    assert int.from_bytes(data[offset:offset+2],'little')==harness.symbols['op_buffer']
                    assert result['cs']=='1000'  # synthetic DOS segment, not a chip answer
                    pointer_markers+=1
                if case['group']=='IEM':
                    # Assert the deliberately synthetic stub's values only.
                    # This validates assembled stores/offsets, not the 8087.
                    cw=int(case['cw'],16)
                    sw=0 if cw&63==63 else 0x8080 | next(1<<b for b in range(6) if not cw&(1<<b))
                    after_cw,after_sw=cw,sw
                    action=case['name'].rsplit('-',1)[1]
                    if action=='FNDISI':after_cw|=128
                    elif action=='FNENI':after_cw&=~128
                    elif action=='FNCLEX':after_sw=0
                    elif action=='FNINIT':after_cw,after_sw=0x3ff,0
                    else:assert action=='NOP'
                    expected=b''.join(v.to_bytes(2,'little') for v in [sw,cw,after_sw,after_cw,0xa55a])
                    assert bytes.fromhex(row['memory_le'])==expected,(case['name'],row['memory_le'],expected.hex())
                    control_snapshots+=1
        results.append(dict(tag=tag,exit_code=harness.exit,fpu_instructions_intercepted=harness.fpu_instructions,
                            waits_intercepted=harness.waits,pending_exception_polls=harness.pending_observed,
                            expected_synthetic_timeouts=expected_timeouts,bytes=len(text)))
        status.append(tag+(',timeout' if expected_timeouts else ',collected'))
    (output/'STATUS.CSV').write_bytes(('\r\n'.join(status)+'\r\n').encode())
    (output/'DONE.TXT').write_bytes(b'collection-finished\r\n')
    collection=analyze_directory(output,manifest,'SYNTHETIC HARNESS - NOT HARDWARE')
    batch_checks=check_batch((p/'DOS/P87ALL.BAT').read_text(),manifest['modules'])
    assert collection['complete'] and collection['numerical_pass'] is None
    first=manifest['modules'][0];tag=first['tag'];binary=(p/'DOS'/(tag+'.COM')).read_bytes();listing=p/tag/(tag+'.lst')
    failures=[]
    for kwargs,exit_code in [(dict(absent=True),1),(dict(write_error=True),3),(dict(timeout_case=5),2)]:
        h=DOSHarness(binary,listing,**kwargs);text=h.run();assert h.exit==exit_code,(kwargs,h.exit)
        if 'timeout_case' in kwargs:
            r=analyze_module(text,manifest,first);assert r['timeouts']==['0005']
        failures.append(dict(injection=kwargs,exit_code=h.exit))
    text=(output/(tag+'.TXT')).read_text(encoding='ascii')
    # Integrity faults must be rejected independently of numerical values.
    lines=text.splitlines();row=lines[2].split(',');row[1]='0000' if row[1]!='0000' else 'FFFF'
    bad_crc='\n'.join(lines[:2]+[','.join(row)]+lines[3:])
    for name,bad in [('CRC',bad_crc),('duplicate',text+'\n'+lines[2]),('missing','\n'.join(lines[:-1])),
                     ('suite-ID',text.replace(manifest['suite_id'],'0'*16,1)),('truncated-save',text.replace(lines[2],lines[2][:-2],1))]:
        try:analyze_module(bad,manifest,first)
        except ValueError:failures.append(dict(rejected=name))
        else:raise AssertionError('accepted damaged log: '+name)
    dependency=Path(unicorn.__file__).parent
    dependency_hashes={str(f.relative_to(dependency)):hashlib.sha256(f.read_bytes()).hexdigest()
                       for f in dependency.rglob('*') if f.is_file() and f.suffix in ['.dll','.so','.dylib']}
    evidence=dict(schema='palim8087-suite-runner-check-v1',passed=True,synthetic_only=True,pointer_markers_checked=pointer_markers,
                  control_snapshots_checked=control_snapshots,
                  original_hardware=False,numerical_oracle=False,all_fpu_instructions_intercepted=True,
                  guard_delay_accelerated=True,batch_executed=False,batch_subset_model_checks=batch_checks,unicorn_version=unicorn.__version__,
                  unicorn_native_sha256=dependency_hashes,manifest_sha256=hashlib.sha256((p/'manifest.json').read_bytes()).hexdigest(),
                  modules=results,fault_checks=failures,rows=sum(m['case_count'] for m in manifest['modules']))
    (p/'runner-check.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=True,synthetic_only=True,modules=len(results),rows=evidence['rows'],fault_checks=len(failures))))


if __name__=='__main__':main()
