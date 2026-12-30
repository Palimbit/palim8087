# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise FPREM canonical D dividend through CPU/QS, RQ/GT and memory pins."""
import argparse,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
BASE='2b650bec725bf74fa15a24db3ef9764a03e87cd6'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--service-mhz',type=int,choices=[48,50],default=48)
    p.add_argument('--start-phase',type=int,default=0)
    a=p.parse_args();out=a.output.resolve()
    if not 0<=a.start_phase<(5 if a.service_mhz==48 else 4):p.error('start phase outside fractional clock pattern')
    if not is_build_output(out, ROOT) or out.exists():p.error('new output below build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_nan_c2_tb.sv','verification/context_reference.py','verification/remainder_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/remainder_denormal_reference.py','verification/rounding_reference.py','verification/pin_ratio_reference.py','tools/check_pin_cadence.py','tools/check_remainder_denormal_pins.py']
    sources += ['tools/build_storage.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path[:0]=[str(out/'source/verification'),str(out/'source/tools')]
    from remainder_denormal_reference import contexts as vectors
    from pin_ratio_reference import PROFILES,SIGNALS,pattern_parameters,decode_events
    from check_pin_cadence import frames
    corpus=list(vectors());indices=[(i*131)%13968 for i in range(96)];rows=[corpus[i] for i in indices];assert len(corpus)==13968 and len(set(indices))==96
    fixture=out/'empty.hex';fixture.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n')
    bench=(out/'source/sim/pin_nan_c2_tb.sv').read_text();assert bench.count('initial begin')==1
    old='if(empty_write)empty_tags[2*empty_top+:2]=2;'
    new="if(empty_write)empty_tags[2*empty_top+:2]=pair_result[78:0]==0 ? 2'd1 : pair_result[78:64]==0 || pair_result[78:64]==15'h7fff ? 2'd2 : 2'd0;"
    assert bench.count(old)==1;bench=bench.replace(old,new)
    old="empty_sw=(empty_sw&~pair_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&pair_mask);"
    new="empty_sw=(empty_sw&~(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask))|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask));"
    assert bench.count(old)==1;bench=bench.replace(old,new)
    old="(status_defined_mask&16'h4700)===pair_mask"
    new="(status_defined_mask&16'h4700)===(empty_code==1 || (empty_flags[1]&&!image[1]) ? 16'h4700 : pair_mask)"
    assert bench.count(old)==1;bench=bench.replace(old,new)
    bench=bench.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');')
    env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[];baseline={}
    clock_profiles=dict(PROFILES);clock_profiles['fractional50over8']=((2,4),(2,4),(2,4),(2,5))
    selected_profiles=['legacy8','six','fractional48over10'] if a.service_mhz==48 else ['five','fractional50over8']
    if a.start_phase:selected_profiles=['fractional48over10' if a.service_mhz==48 else 'fractional50over8']
    jobs=[(f'{profile}-m{mode}-READY{ready}',profile,mode,ready,None) for profile in selected_profiles for mode in [0,1] for ready in [0,1]]
    jobs += [('prior-policy','legacy8',0,0,'prior')]
    for name,profile,mode,ready,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            for target in ('rtl/palim8087_remainder.sv','rtl/palim8087_numeric_slice.sv'):
                blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT)
                changed=folder/Path(target).name
                changed.write_bytes(blob)
                rtl=[changed if f==out/'source'/target else f for f in rtl]
        driver=folder/'bench.sv';driver.write_text(bench,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
        command=[str(iv),'-g2012','-s','pin_nan_c2_tb','-Ppin_nan_c2_tb.NUMERIC_SPECIAL_ONLY=1','-Ppin_nan_c2_tb.FREE_RUNNING_CLOCK=1',
            f'-Ppin_nan_c2_tb.MODE_8088={mode}',f'-Ppin_nan_c2_tb.READY_STRESS={ready}',*[p.replace('pin_slice_tb.','pin_nan_c2_tb.') for p in pattern_parameters(clock_profiles[profile],a.start_phase if len(clock_profiles[profile])>1 else 0)],
            '-o',str(binary),*map(str,rtl),str(driver)]
        c=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(vvp),str(binary),'+empty='+str(fixture),'+count='+str(len(rows))],cwd=folder,env=env,capture_output=True,timeout=300)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,profile=profile,mode=mode,start_phase=(a.start_phase if len(clock_profiles[profile])>1 else 0),READY_stress=bool(ready),exit_code=run.returncode,expected_rejection=bool(change),
            log_sha256=sha(log),bench_sha256=sha(driver.read_bytes()))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=next(l for l in log.decode(errors='replace').splitlines() if 'FATAL:' in l)
        else:
            match=re.search(rb'PASS pin NaN C2: (\d+) checks, (\d+) scenarios, (\d+) commands',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            row.update(zip(['checks','scenarios','commands'],map(int,match.groups())));assert row['scenarios']==96 and row['commands']==288
            decoded=decode_events(frames(folder/'waves.vcd'),clock_profiles[profile],a.start_phase if len(clock_profiles[profile])>1 else 0)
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
        wave=(folder/'waves.vcd').read_bytes();packed=gzip.compress(wave,mtime=0);assert gzip.decompress(packed)==wave
        (folder/'waves.vcd.gz').write_bytes(packed);row.update(wave_sha256=sha(wave),wave_gzip_sha256=sha(packed),wave_raw_bytes=len(wave),wave_gzip_bytes=len(packed))
        for f in [folder/'waves.vcd',binary]:assert f.resolve().is_relative_to(out);f.unlink()
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-pin-remainder-denormal-v1',passed=True,base_commit=BASE,selected_cases=96,selected_indices=indices,profiles=sum(not row['expected_rejection'] for row in steps),steps=steps,
        prior_policy_failed=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        fixture_sha256={fixture.name:sha(fixture.read_bytes())},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},
        hardware_executed=False,nominal_service_mhz=a.service_mhz,external_ratio_profiles_mhz=({'six':8,'fractional48over10':10} if a.service_mhz==48 else {'fractional50over8':8,'five':10}),qualification='Own CPU/QS/bus model. Full FRSTOR, first CPU word poisoned, all8 physical payloads checked. Continuous3/5 and24/5,8086/8088,READY. Not native timing, chip observation or FPGA fit.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,profiles=result['profiles'],scenarios=96,prior_failed=True)))


if __name__=='__main__':main()
