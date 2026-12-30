# SPDX-License-Identifier: GPL-3.0-or-later
"""Characterize synchronous pin profiles, fractional phases and bench race sensitivity."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import random
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='c018cb09c4c35a1f56dfd178989e51ea13fbafae'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():p.error('new output under build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_slice_tb.sv','verification/context_reference.py','verification/pin_ratio_reference.py','tools/check_pin_cadence.py','tools/check_pin_ratios.py']
    sources += ['tools/build_storage.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path[:0]=[str(out/'source/verification'),str(out/'source/tools')]
    from context_reference import fixtures
    from pin_ratio_reference import PROFILES,SIGNALS,pattern_parameters,decode_events,synthetic_decoder_controls
    from check_pin_cadence import frames
    controls=synthetic_decoder_controls()
    inputs=fixtures();fixture=out/'vectors.hex'
    fixture.write_text(''.join(f'{int.from_bytes(inputs[t*32+g*4][0],"little"):0188x}\n' for t in range(8) for g in range(4)),encoding='ascii',newline='\n')
    bench=(out/'source/sim/pin_slice_tb.sv').read_text();assert bench.count('initial begin')==1
    injection='initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');'
    instrumented=bench.replace('initial begin',injection)
    git=['git','-c','safe.directory='+ROOT.as_posix()]
    old_bench=subprocess.check_output(git+['show',BASE+':sim/pin_slice_tb.sv'],cwd=ROOT)
    (out/'prior-pin-slice.sv').write_bytes(old_bench)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    baseline={};results=[];ready_results=[];random_results=[];task_controls=[];prior=[];mutants=[];rtl_baselines=[]

    class ArchivedWave:
        def __init__(self,path):self.path=path
        def read_text(self,encoding='ascii'):return gzip.decompress(self.path.read_bytes()).decode(encoding)

    def observations(folder):
        path=folder/'waves.vcd'
        return frames(path if path.exists() else ArchivedWave(folder/'waves.vcd.gz'))

    def archive(folder,row):
        path=folder/'waves.vcd';raw=path.read_bytes();compressed=gzip.compress(raw,mtime=0)
        assert sha(raw)==row['wave_sha256'] and gzip.decompress(compressed)==raw
        (folder/'waves.vcd.gz').write_bytes(compressed)
        row.update(wave_gzip_sha256=sha(compressed),wave_raw_bytes=len(raw),wave_gzip_bytes=len(compressed),wave_storage='waves.vcd.gz')
        for target in [path,folder/'sim.vvp']:
            assert target.resolve().is_relative_to(out) and target.suffix in ('.vcd','.vvp')
            target.unlink()
        row['reproducible_simulation_image_removed']=True

    def run(label,profile,start,mode,change=None,old=False,task_clock=False,prior_rtl=False,ready_stress=False,ready_seed=0x8087c047,observer_failure=None):
        folder=out/label;folder.mkdir();pattern=PROFILES[profile]
        rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        text=instrumented;parameters=[f'-Ppin_slice_tb.FREE_RUNNING_CLOCK={int(not task_clock)}',*pattern_parameters(pattern,start)]
        parameters += [f'-Ppin_slice_tb.READY_STRESS={int(ready_stress)}',f'-Ppin_slice_tb.READY_SEED=32\'h{ready_seed:08x}']
        if old:
            assert len(pattern)==1 and start==0
            text=old_bench.decode()
            for old_text,new_text in [
                ('task rise;begin cpu_rise=1;tick();cpu_rise=0;repeat(2)tick();end endtask',f'task rise;begin cpu_rise=1;tick();cpu_rise=0;repeat({pattern[0][0]-1})tick();end endtask'),
                ('task fall;begin cpu_fall=1;tick();cpu_fall=0;repeat(4)tick();end endtask',f'task fall;begin cpu_fall=1;tick();cpu_fall=0;repeat({pattern[0][1]-1})tick();end endtask')]:
                assert text.count(old_text)==1;text=text.replace(old_text,new_text)
            text=text.replace('initial begin',injection);parameters=[]
        if prior_rtl:
            path='rtl/palim8087_numeric_memory_slice.sv'
            changed=folder/Path(path).name;changed.write_bytes(subprocess.check_output(git+['show',BASE+':'+path],cwd=ROOT))
            rtl=[changed if q==out/'source'/path else q for q in rtl]
        if change:
            path,needle,replacement=change;data=(out/'source'/path).read_text();assert data.count(needle)==1,(label,needle)
            changed=folder/Path(path).name;changed.write_text(data.replace(needle,replacement),encoding='utf-8',newline='\n')
            rtl=[changed if q==out/'source'/path else q for q in rtl]
        target=folder/'bench.sv';target.write_text(text,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
        command=[str(compiler),'-g2012','-s','pin_slice_tb',f'-Ppin_slice_tb.MODE_8088={mode}',*parameters,'-o',str(binary),*map(str,rtl),str(target)]
        compiled=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        execution=subprocess.run([str(runtime),str(binary),'+vectors='+str(fixture)],cwd=folder,env=env,capture_output=True,timeout=120)
        log=execution.stdout+execution.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=label,profile=profile,start_phase=start,mode=mode,pattern=pattern,free_running_clock=not(task_clock or old),prior_RTL=prior_rtl,
            READY_stress=ready_stress,READY_seed=f'{ready_seed:08X}',exit_code=execution.returncode,
            bench_sha256=sha(target.read_bytes()),log_sha256=sha(log),wave_sha256=sha((folder/'waves.vcd').read_bytes()))
        if old:
            assert execution.returncode!=0 and b'FATAL' in log and b'pause on first checked rejection precedes physical lease close' in log
            assert b'timeout' not in log and b'watchdog' not in log
            row.update(expected_bench_race_reproduced=True,failure=next(l for l in log.decode(errors='replace').splitlines() if 'FATAL:' in l));archive(folder,row);return row
        passed=re.search(rb'PASS pin slice: (\d+) checks, (\d+) commands',log)
        assert execution.returncode==0 and passed,log.decode(errors='replace')
        row.update(functional_pass=True,checks=int(passed[1]),commands=int(passed[2]));assert row['commands']==74
        if observer_failure:
            try:decode_events(observations(folder),pattern,start)
            except AssertionError as error:
                assert observer_failure in str(error),str(error)
                row.update(expected_observer_failure=True,observer_failure=str(error));archive(folder,row);print(json.dumps(row),flush=True);return row
            raise AssertionError('undetected observer defect '+label)
        decoded=decode_events(observations(folder),pattern,start,exact_clock_spacing=not task_clock)
        assert decoded['physical_cycles']==(772 if mode else 413) and decoded['leases']==52
        assert decoded['return_after_T4_end_clocks']=={1:52}
        rejected=re.findall(rb'REJECT_RETURN header=(\d+) clocks_after_t4=(\d+)',log);assert len(rejected)==17 and all(int(clocks)==1 for _,clocks in rejected)
        if profile=='legacy8' and not change and not prior_rtl and not ready_stress:baseline[mode]=decoded['signature']
        assert decoded['signature']==baseline[mode],'physical transaction order changed'
        if ready_stress:
            assert decoded['active_strobe_READY_low_rises']>0 and decoded['terminal_READY_low_after_valid_sample']>0,'missing READY sampling challenge'
            assert decoded['four_clock_unstalled_cadence'] in (True,None),'extra unstalled interval'
        elif change:assert not decoded['four_clock_unstalled_cadence'],'undetected timing defect '+label
        elif prior_rtl and profile!='legacy8':
            delay=7 if profile=='two' else 6
            assert decoded['unstalled_intercycle_clocks']=={4:(717 if mode else 358),delay:2},'missing exact prior T4 preparation delay'
        else:assert decoded['four_clock_unstalled_cadence'],'profile lost four-clock cadence'
        raw=(json.dumps(decoded,indent=2)+'\n').encode();(folder/'decoded.json').write_bytes(raw)
        row.update(decoded_sha256=sha(raw),public_transaction_signature_sha256=sha(json.dumps(decoded['signature']).encode()),
            **{k:v for k,v in decoded.items() if k not in ('cycles','releases','gaps','signature')})
        archive(folder,row)
        print(json.dumps({k:row[k] for k in ['name','functional_pass','commands','physical_cycles','unstalled_intercycle_clocks','four_clock_unstalled_cadence']}),flush=True)
        return row

    for profile,pattern in PROFILES.items():
        for start in range(len(pattern)):
            for mode in [0,1]:results.append(run(f'{profile}-{start}-{mode}',profile,start,mode))
    for profile,pattern in PROFILES.items():
        for start in range(len(pattern)):
            for mode in [0,1]:
                for seed in [0,0x8087c047]:
                    ready_results.append(run(f'READY-{profile}-{start}-{mode}-{seed:08x}',profile,start,mode,ready_stress=True,ready_seed=seed))
    rng=random.Random(0x8087c10c)
    for index in range(64):
        name=f'random-{index:03d}';pattern=tuple((rng.randrange(1,5),rng.randrange(1,5)) for _ in range(rng.randrange(1,9)))
        PROFILES[name]=pattern;start=rng.randrange(len(pattern));seed=0 if index%8==0 else rng.getrandbits(32)
        for mode in [0,1]:random_results.append(run(f'{name}-{mode}',name,start,mode,ready_stress=True,ready_seed=seed))
    for profile in ('three','four-balanced'):
        for mode in [0,1]:
            task_label=f'task-pair-{profile}-{mode}';old_label=f'prior-bench-{profile}-{mode}'
            task_row=run(task_label,profile,0,mode,task_clock=True)
            prior_row=run(old_label,profile,0,mode,old=True)
            old_events=list(observations(out/old_label));cutoff=old_events[-1][0]
            current_events=[event for event in observations(out/task_label) if event[0]<=cutoff]
            old_prefix=[event for event in old_events if event[0]<cutoff]
            current_prefix=[event for event in current_events if event[0]<cutoff]
            assert current_prefix==old_prefix,'bench fix changed public trace before original failure'
            outputs='ad_out ad_oe a_status_out bhe_out status_out status_oe controller_ale controller_mrdc_n controller_mwtc_n rq0_drive_low response_valid'.split()
            assert all(current_events[-1][1].get(k)==old_events[-1][1].get(k) for k in outputs),'different DUT output at failure time'
            # The fixed test continues at the old failure timestamp and may
            # immediately raise its next CPU phase. Compare all inputs/outputs
            # strictly before that timestamp, plus DUT outputs at that time.
            for row in [task_row,prior_row]:
                row.update(public_prefix_identical_strictly_before_failure=True,public_outputs_identical_at_failure_time=True,
                    prior_failure_time_ps=cutoff,compared_prefix_frames=len(old_prefix),public_prefix_sha256=sha(json.dumps(old_prefix).encode()))
            task_row['compared_prior_name']=old_label;task_controls.append(task_row);prior.append(prior_row)
    for profile in ('legacy8','four-high3','two'):
        for mode in [0,1]:
            label=f'prior-RTL-{profile}-{mode}';row=run(label,profile,0,mode,prior_rtl=True)
            if profile=='legacy8':
                assert list(observations(out/label))==list(observations(out/f'legacy8-0-{mode}')),'selected legacy profile public waveform changed'
                row['public_waveform_identical_to_current']=True
            rtl_baselines.append(row)
    mutations={
        'disabled-preparation':('rtl/palim8087_pin_word_bridge.sv','assign prepare_valid=healthy',"assign prepare_valid=1'b0 && healthy"),
        'disabled-context-preview':('rtl/palim8087_context_transfer.sv','wire look_request=PREPARE_WRITES',"wire look_request=1'b0 && PREPARE_WRITES"),
    }
    for name,change in mutations.items():mutants.append(run(name,'legacy8',0,0,change))
    live_ready=run('live-READY-instead-of-rise-sample','legacy8',0,0,
        ('rtl/palim8087_pin_word_master.sv','T3,TW:if(ready_sample)','T3,TW:if(ready_pin)'),ready_stress=True,ready_seed=0,observer_failure='terminal duration/READY sample')
    result=dict(schema='palim8087-pin-ratios-v1',passed=True,base_commit=BASE,profiles=results,READY_profiles=ready_results,random_profiles=random_results,random_pattern_seed='8087C10C',
        task_clock_controls=task_controls,prior_bench_race_reproductions=prior,prior_RTL_profiles=rtl_baselines,READY_sample_mutant=live_ready,
        timing_mutants=mutants,decoder_controls_rejected=controls,prior_bench_git_sha256=sha(old_bench),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256=sha(fixture.read_bytes()),
        tools_sha256={q.name:sha(q.read_bytes()) for q in [compiler,runtime]},
        RTL_changed=True,only_RTL_changed='rtl/palim8087_numeric_memory_slice.sv',hardware_executed=False,original_timing_qualified=False,FPGA_fit_or_frequency_qualified=False,
        qualification='Own continuous synchronous digital pulse schedules and synthetic CPU/memory bench. Existing74-command functional oracle retained; first rejection observation moved to exact post-edge sample to avoid caller-task race, registered rejection and acknowledgement guards retained. Four task-clock pairs reproduce the old bench failure with identical public trace prefixes and current completion. Complete physically captured positive header check now prepares without waiting for the separate rejection register, reducing selected prior6/7-clock gaps to4 with identical transaction order; legacy8 public waves identical. Public clock/bus decoder checks exact free-running spacing, READY, four-clock intervals and one-clock returns; task pairs explicitly allow administrative stretching. Fraction24/5 is only a ratio example for service48/CPU10, not MHz measured or fitted, CDC or native-clock qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,free_running_profiles=len(results),READY_profiles=len(ready_results),random_profiles=len(random_results),task_clock_pairs=len(task_controls),prior_bench_races=len(prior),timing_mutants=len(mutants),decoder_controls=len(controls))))


if __name__=='__main__':main()
