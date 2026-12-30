# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise Exact dominant-unnormal sum through CPU/QS, RQ/GT and memory pins."""
import argparse,gzip,hashlib,json,os,re,subprocess,sys
from itertools import zip_longest
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
BASE='9e27656f00e4fc5c92a0fd006a92e49e754161f0'
PREPARATION_BASE='ada7d8b80c96c0ff4be6fa1caab8b6fade840e4b'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--service-mhz', type=int, choices=(48, 50), default=48)
    p.add_argument('--compare-previous', action='store_true', help='Compare public waves with the frozen arithmetic kernel')
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():p.error('new output below build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_nan_c2_tb.sv','verification/context_reference.py','verification/remainder_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/unnormal_dominant_reference.py','verification/unnormal_dominant_observations.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/arithmetic_reference.py','verification/unnormal_add_reference.py','verification/pin_ratio_reference.py','tools/check_pin_cadence.py','tools/check_unnormal_dominant_pins.py']
    sources += ['tools/build_storage.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path[:0]=[str(out/'source/verification'),str(out/'source/tools')]
    from unnormal_dominant_reference import contexts as vectors
    from pin_ratio_reference import PROFILES,SIGNALS,pattern_parameters,decode_events
    from check_pin_cadence import frames
    corpus=list(vectors());indices=[(i*17)%1536 for i in range(96)];rows=[corpus[i] for i in indices];assert len(corpus)==1536 and len(set(indices))==96
    fixture=out/'empty.hex';fixture.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n')
    bench=(out/'source/sim/pin_nan_c2_tb.sv').read_text();assert bench.count('initial begin')==1
    old='if(empty_write)empty_tags[2*empty_top+:2]=2;'
    new="if(empty_write)empty_tags[2*empty_top+:2]=pair_result[78:0]==0 ? 2'd1 : pair_result[78:64]==0 || pair_result[78:64]==15'h7fff ? 2'd2 : 2'd0;"
    assert bench.count(old)==1;bench=bench.replace(old,new)
    old="empty_sw=(empty_sw&~pair_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&pair_mask);"
    new="empty_sw=(empty_sw&~(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask))|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask));"
    assert bench.count(old)==1;bench=bench.replace(old,new)
    if a.compare_previous:
        SIGNALS += (' busy interrupt_pin interrupt_pending response_code response_numeric'
                    ' response_word response_defined_mask response_exceptions response_cycles'
                    ' response_cycles_saturated tag_word control_word status_word status_defined_mask'
                    ' instruction_address operand_address instruction_opcode pointer_defined_mask'
                    ' inspect_response_valid inspect_response_data inspect_response_error')
    bench=bench.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');')
    env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[];baseline={}
    profiles = dict(PROFILES)
    profiles['fractional50over8'] = ((2, 4), (2, 4), (2, 4), (2, 5))
    if a.service_mhz == 48:
        selected = [('legacy8', 0), ('six', 0), ('fractional48over10', 0)]
        ratio_mhz = {'six': 8, 'fractional48over10': 10}
    else:
        selected = [('five', 0)] + [('fractional50over8', phase) for phase in range(4)]
        ratio_mhz = {'fractional50over8': 8, 'five': 10}
    jobs = [(f'{profile}-phase{phase}-m{mode}-READY{ready}', profile, phase, mode, ready, None)
            for profile, phase in selected for mode in [0, 1] for ready in [0, 1]]
    jobs.append(('prior-policy', 'legacy8', 0, 0, 0, 'prior'))
    arithmetic_path = 'rtl/palim8087_arithmetic.sv'
    previous = None
    if a.compare_previous:
        previous = out/'baseline'/arithmetic_path
        previous.parent.mkdir(parents=True)
        previous.write_bytes(subprocess.check_output(
            ['git', '-c', 'safe.directory='+ROOT.as_posix(), 'show',
             PREPARATION_BASE+':'+arithmetic_path], cwd=ROOT))
    for name,profile,phase,mode,ready,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='prior':
                target='rtl/palim8087_arithmetic.sv';blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT)
            else:
                target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            changed=folder/Path(target).name;changed.write_bytes(blob);rtl=[changed if f==out/'source'/target else f for f in rtl]
        driver=folder/'bench.sv';driver.write_text(bench,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
        command=[str(iv),'-g2012','-s','pin_nan_c2_tb','-Ppin_nan_c2_tb.NUMERIC_SPECIAL_ONLY=1','-Ppin_nan_c2_tb.FREE_RUNNING_CLOCK=1',
            f'-Ppin_nan_c2_tb.MODE_8088={mode}',f'-Ppin_nan_c2_tb.READY_STRESS={ready}',*[p.replace('pin_slice_tb.','pin_nan_c2_tb.') for p in pattern_parameters(profiles[profile],phase)],
            '-o',str(binary),*map(str,rtl),str(driver)]
        c=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(vvp),str(binary),'+empty='+str(fixture),'+count='+str(len(rows))],cwd=folder,env=env,capture_output=True,timeout=300)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,profile=profile,start_phase=phase,mode=mode,READY_stress=bool(ready),exit_code=run.returncode,expected_rejection=bool(change),
            log_sha256=sha(log),bench_sha256=sha(driver.read_bytes()))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=next(l for l in log.decode(errors='replace').splitlines() if 'FATAL:' in l)
        else:
            match=re.search(rb'PASS pin NaN C2: (\d+) checks, (\d+) scenarios, (\d+) commands',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            row.update(zip(['checks','scenarios','commands'],map(int,match.groups())));assert row['scenarios']==96 and row['commands']==288
            decoded=decode_events(frames(folder/'waves.vcd'),profiles[profile],phase)
            signature=decoded['signature']
            if mode not in baseline:baseline[mode]=signature
            assert signature==baseline[mode],'physical numeric transaction order changed'
            expected=8832 if mode else 4512
            assert decoded['physical_cycles']==expected and decoded['leases']==96,(decoded['physical_cycles'],expected)
            assert decoded['return_after_T4_end_clocks']=={1:decoded['leases']}
            raw=(json.dumps(decoded,indent=2)+'\n').encode();(folder/'decoded.json').write_bytes(raw)
            row.update(physical_cycles=decoded['physical_cycles'],leases=decoded['leases'],decoded_sha256=sha(raw),public_transaction_signature_sha256=sha(json.dumps(signature).encode()),
                active_strobe_READY_low_rises=decoded['active_strobe_READY_low_rises'],terminal_READY_low_after_valid_sample=decoded['terminal_READY_low_after_valid_sample'])
            if ready:assert row['active_strobe_READY_low_rises']>0 and row['terminal_READY_low_after_valid_sample']>0
            if previous is not None:
                old_dir = folder/'baseline'
                old_dir.mkdir()
                old_image = old_dir/'sim.vvp'
                old_command = [str(previous) if arg == str(out/'source'/arithmetic_path)
                               else str(old_image) if arg == str(binary) else arg for arg in command]
                built = subprocess.run(old_command, env=env, capture_output=True, timeout=120)
                old_compile_log = built.stdout+built.stderr
                (old_dir/'compile.log').write_bytes(old_compile_log)
                assert built.returncode == 0, str(old_dir/'compile.log')
                captured = subprocess.run([str(vvp), str(old_image), '+empty='+str(fixture), '+count='+str(len(rows))],
                                          cwd=old_dir, env=env, capture_output=True, timeout=300)
                old_log = captured.stdout+captured.stderr
                (old_dir/'run.log').write_bytes(old_log)
                assert captured.returncode == 0 and b'PASS pin NaN C2' in old_log, str(old_dir/'run.log')
                old_wave = old_dir/'waves.vcd'
                compared = 0
                for candidate_frame, prior_frame in zip_longest(frames(folder/'waves.vcd'), frames(old_wave)):
                    assert candidate_frame == prior_frame, (name, compared, candidate_frame, prior_frame)
                    compared += 1
                assert compared > 0
                old_packed = gzip.compress(old_wave.read_bytes(), mtime=0)
                (old_dir/'waves.vcd.gz').write_bytes(old_packed)
                row.update(public_frames_equal=compared, previous_wave_gzip_sha256=sha(old_packed),
                           previous_run_log_sha256=sha(old_log), previous_compile_log_sha256=sha(old_compile_log))
                old_image.unlink()
                old_wave.unlink()
        wave=(folder/'waves.vcd').read_bytes();packed=gzip.compress(wave,mtime=0);assert gzip.decompress(packed)==wave
        (folder/'waves.vcd.gz').write_bytes(packed);row.update(wave_sha256=sha(wave),wave_gzip_sha256=sha(packed),wave_raw_bytes=len(wave),wave_gzip_bytes=len(packed))
        for f in [folder/'waves.vcd',binary]:assert f.resolve().is_relative_to(out);f.unlink()
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-pin-unnormal-dominant-v1',passed=True,base_commit=BASE,selected_cases=96,selected_indices=indices,profiles=sum(not row['expected_rejection'] for row in steps),steps=steps,
        prior_policy_failed=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        fixture_sha256={fixture.name:sha(fixture.read_bytes())},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},
        hardware_executed=False, nominal_service_mhz=a.service_mhz, external_ratio_profiles_mhz=ratio_mhz,
        paired_arithmetic_commit=PREPARATION_BASE if previous else None,
        paired_arithmetic_sha256=sha(previous.read_bytes()) if previous else None,
        paired_signals=SIGNALS.split() if previous else None,
        original_instruction_timing_qualified=False,
        qualification='Synthetic CPU/QS/bus with FRSTOR, poisoned first CPU word and exact stack/pointer/flag results. '
                      'Profiles describe service-edge ratios. Native bus and instruction timing remain unqualified.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,profiles=result['profiles'],scenarios=96,prior_failed=True)))


if __name__=='__main__':main()
