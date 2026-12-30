# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise canonical NaN FSCALE and masked FPREM C2 through CPU/QS, RQ/GT and memory pins."""
import argparse,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE='9b09979bbec805f9cb97e0d8da57b32f1780c833'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output below build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_nan_c2_tb.sv','verification/context_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/pin_ratio_reference.py','tools/check_pin_cadence.py','tools/check_nan_c2_pins.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path[:0]=[str(out/'source/verification'),str(out/'source/tools')]
    from scale_nan_remainder_c2_reference import remainder_vectors,scale_vectors
    from pin_ratio_reference import PROFILES,SIGNALS,pattern_parameters,decode_events
    from check_pin_cadence import frames
    c2=list(remainder_vectors());nan=list(scale_vectors());indices_c2=[i*288+(i%2)*144+9*(i%16)+i%9 for i in range(64)];indices_nan=[i*126+(i*37)%126 for i in range(64)];rows=[c2[i] for i in indices_c2]+[nan[i] for i in indices_nan];assert len(rows)==128
    fixture=out/'empty.hex';fixture.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n')
    bench=(out/'source/sim/pin_nan_c2_tb.sv').read_text();assert bench.count('initial begin')==1
    bench=bench.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');')
    env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[];baseline={}
    jobs=[(f'{profile}-m{mode}-READY{ready}',profile,mode,ready,None) for profile in ['legacy8','fractional48over10'] for mode in [0,1] for ready in [0,1]]
    jobs += [('prior-policy','legacy8',0,0,'prior')]
    for name,profile,mode,ready,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='prior':
                target='rtl/palim8087_numeric_slice.sv';blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT)
            else:
                target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            changed=folder/Path(target).name;changed.write_bytes(blob);rtl=[changed if f==out/'source'/target else f for f in rtl]
        driver=folder/'bench.sv';driver.write_text(bench,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
        command=[str(iv),'-g2012','-s','pin_nan_c2_tb','-Ppin_nan_c2_tb.NUMERIC_SPECIAL_ONLY=1','-Ppin_nan_c2_tb.FREE_RUNNING_CLOCK=1',
            f'-Ppin_nan_c2_tb.MODE_8088={mode}',f'-Ppin_nan_c2_tb.READY_STRESS={ready}',*[p.replace('pin_slice_tb.','pin_nan_c2_tb.') for p in pattern_parameters(PROFILES[profile],0)],
            '-o',str(binary),*map(str,rtl),str(driver)]
        c=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(vvp),str(binary),'+empty='+str(fixture),'+count='+str(len(rows))],cwd=folder,env=env,capture_output=True,timeout=300)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,profile=profile,mode=mode,READY_stress=bool(ready),exit_code=run.returncode,expected_rejection=bool(change),
            log_sha256=sha(log),bench_sha256=sha(driver.read_bytes()))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=next(l for l in log.decode(errors='replace').splitlines() if 'FATAL:' in l)
        else:
            match=re.search(rb'PASS pin NaN C2: (\d+) checks, (\d+) scenarios, (\d+) commands',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            row.update(zip(['checks','scenarios','commands'],map(int,match.groups())));assert row['scenarios']==128 and row['commands']==384
            decoded=decode_events(frames(folder/'waves.vcd'),PROFILES[profile],0)
            signature=decoded['signature']
            if mode not in baseline:baseline[mode]=signature
            assert signature==baseline[mode],'physical numeric transaction order changed'
            expected=11776 if mode else 6016
            assert decoded['physical_cycles']==expected and decoded['leases']==128,(decoded['physical_cycles'],expected)
            assert decoded['return_after_T4_end_clocks']=={1:decoded['leases']}
            raw=(json.dumps(decoded,indent=2)+'\n').encode();(folder/'decoded.json').write_bytes(raw)
            row.update(physical_cycles=decoded['physical_cycles'],leases=decoded['leases'],decoded_sha256=sha(raw),public_transaction_signature_sha256=sha(json.dumps(signature).encode()),
                active_strobe_READY_low_rises=decoded['active_strobe_READY_low_rises'],terminal_READY_low_after_valid_sample=decoded['terminal_READY_low_after_valid_sample'])
            if ready:assert row['active_strobe_READY_low_rises']>0 and row['terminal_READY_low_after_valid_sample']>0
        wave=(folder/'waves.vcd').read_bytes();packed=gzip.compress(wave,mtime=0);assert gzip.decompress(packed)==wave
        (folder/'waves.vcd.gz').write_bytes(packed);row.update(wave_sha256=sha(wave),wave_gzip_sha256=sha(packed),wave_raw_bytes=len(wave),wave_gzip_bytes=len(packed))
        for f in [folder/'waves.vcd',binary]:assert f.resolve().is_relative_to(out);f.unlink()
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-pin-nan-c2-v1',passed=True,base_commit=BASE,selected_cases=128,indices_c2=indices_c2,indices_nan=indices_nan,profiles=8,steps=steps,
        prior_policy_failed=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        fixture_sha256={fixture.name:sha(fixture.read_bytes())},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},
        hardware_executed=False,qualification='Own CPU/QS/bus model. Full FRSTOR, first CPU word poisoned, all8 physical payloads checked. Continuous3/5 and24/5,8086/8088,READY. Not native timing, chip observation or FPGA fit.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,profiles=8,scenarios=128,prior_failed=True)))


if __name__=='__main__':main()
