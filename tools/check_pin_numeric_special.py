# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise bounded unnormal special arithmetic through CPU/QS, RQ/GT and memory pins."""
import argparse,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE='b09802dc55104167f78a4028d643493f2a26a825'
POLICY_BASE='4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--exact-zero-pc',action='store_true',help='use exact reduced-PC zero-copy corpus')
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output below build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_slice_tb.sv','verification/context_reference.py','verification/unnormal_special_reference.py',
        'verification/memory_reference.py','verification/special_reference.py','verification/arithmetic_reference.py','verification/compare_reference.py',
        'verification/load_reference.py','verification/unnormal_add_reference.py','verification/arithmetic-encodings.json',
        'verification/pin_ratio_reference.py','tools/check_pin_cadence.py','tools/check_pin_numeric_special.py']
    if a.exact_zero_pc:sources+=['verification/unnormal_exact_pc_reference.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path[:0]=[str(out/'source/verification'),str(out/'source/tools')]
    from context_reference import fixtures
    if a.exact_zero_pc:
        from unnormal_exact_pc_reference import memory_vectors
    else:
        from unnormal_special_reference import memory_vectors
    from pin_ratio_reference import PROFILES,SIGNALS,pattern_parameters,decode_events
    from check_pin_cadence import frames
    all_rows=list(memory_vectors())
    indices=[i*len(all_rows)//960 for i in range(960)] if a.exact_zero_pc else [9*i+i%9 for i in range(960)]
    rows=[all_rows[i] for i in indices]
    assert len(all_rows)==(9408 if a.exact_zero_pc else 8640) and len(rows)==960 and len(set(indices))==960
    assert {(r>>108)&3 for r in rows}==({0,2} if a.exact_zero_pc else {0,2,3}) and {(r>>110)&3 for r in rows}=={0,1,2,3}
    fixture=out/'special.hex';fixture.write_text(''.join(f'{r:080x}\n' for r in rows),encoding='ascii',newline='\n')
    contexts=fixtures();context_file=out/'vectors.hex';context_file.write_text(''.join(f'{int.from_bytes(contexts[t*32+g*4][0],"little"):0188x}\n' for t in range(8) for g in range(4)),encoding='ascii',newline='\n')
    # Recover only source opcode, not a DUT output, from the fixed input layout.
    # High opcode byte:99 result bits +empty1 +CW16 +source80 +low opcode8 =204.
    lengths=[8 if (r>>204)&255==0xdc else 2 if (r>>204)&255==0xde else 4 for r in rows]
    bench=(out/'source/sim/pin_slice_tb.sv').read_text();assert bench.count('initial begin')==1
    bench=bench.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');')
    env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[];baseline={}
    jobs=[(f'{profile}-m{mode}-READY{ready}',profile,mode,ready,None) for profile in ['legacy8','fractional48over10'] for mode in [0,1] for ready in [0,1]]
    jobs += [('prior-policy','legacy8',0,0,'prior'),
        ('reread-first-CPU-word','legacy8',0,0,('rtl/palim8087_cpu_first_word.sv',"remaining<=command_seed ? 2'b11 : 2'b00;","remaining<=2'b00;")),
        ('drop-source-D','legacy8',0,0,('rtl/palim8087_numeric_slice.sv','completion_exceptions<=arithmetic_completed_exceptions;' if a.exact_zero_pc else 'completion_exceptions<=special_completed_exceptions;','completion_exceptions<=arithmetic_exceptions;' if a.exact_zero_pc else 'completion_exceptions<=special_exceptions;'))]
    for name,profile,mode,ready,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='prior':
                target='rtl/palim8087_arithmetic.sv' if a.exact_zero_pc else 'rtl/palim8087_arithmetic_special.sv';blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',(BASE if a.exact_zero_pc else POLICY_BASE)+':'+target],cwd=ROOT)
            else:
                target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            changed=folder/Path(target).name;changed.write_bytes(blob);rtl=[changed if f==out/'source'/target else f for f in rtl]
        driver=folder/'bench.sv';driver.write_text(bench,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
        command=[str(iv),'-g2012','-s','pin_slice_tb','-Ppin_slice_tb.NUMERIC_SPECIAL_ONLY=1','-Ppin_slice_tb.FREE_RUNNING_CLOCK=1',
            f'-Ppin_slice_tb.MODE_8088={mode}',f'-Ppin_slice_tb.READY_STRESS={ready}',*pattern_parameters(PROFILES[profile],0),
            '-o',str(binary),*map(str,rtl),str(driver)]
        c=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(vvp),str(binary),'+vectors='+str(context_file),'+special='+str(fixture),'+count='+str(len(rows))],cwd=folder,env=env,capture_output=True,timeout=300)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,profile=profile,mode=mode,READY_stress=bool(ready),exit_code=run.returncode,expected_rejection=bool(change),
            log_sha256=sha(log),bench_sha256=sha(driver.read_bytes()))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=next(l for l in log.decode(errors='replace').splitlines() if 'FATAL:' in l)
        else:
            match=re.search(rb'PASS pin numeric special: (\d+) checks, (\d+) scenarios, (\d+) commands',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            row.update(zip(['checks','scenarios','commands'],map(int,match.groups())));assert row['scenarios']==960 and row['commands']==3840
            decoded=decode_events(frames(folder/'waves.vcd'),PROFILES[profile],0)
            signature=decoded['signature']
            if mode not in baseline:baseline[mode]=signature
            assert signature==baseline[mode],'physical numeric transaction order changed'
            # All loads fetch8 remaining bytes; CW fits the CPU-captured word.
            expected=960*(8 if mode else 4)+sum((n-2 if mode else (n-2)//2+int(i%2==1 and n>2)) for i,n in enumerate(lengths))
            assert decoded['physical_cycles']==expected and decoded['leases']==960+sum(n>2 for n in lengths),(decoded['physical_cycles'],expected)
            assert decoded['return_after_T4_end_clocks']=={1:decoded['leases']}
            raw=(json.dumps(decoded,indent=2)+'\n').encode();(folder/'decoded.json').write_bytes(raw)
            row.update(physical_cycles=decoded['physical_cycles'],leases=decoded['leases'],decoded_sha256=sha(raw),public_transaction_signature_sha256=sha(json.dumps(signature).encode()),
                active_strobe_READY_low_rises=decoded['active_strobe_READY_low_rises'],terminal_READY_low_after_valid_sample=decoded['terminal_READY_low_after_valid_sample'])
            if ready:assert row['active_strobe_READY_low_rises']>0 and row['terminal_READY_low_after_valid_sample']>0
        wave=(folder/'waves.vcd').read_bytes();packed=gzip.compress(wave,mtime=0);assert gzip.decompress(packed)==wave
        (folder/'waves.vcd.gz').write_bytes(packed);row.update(wave_sha256=sha(wave),wave_gzip_sha256=sha(packed),wave_raw_bytes=len(wave),wave_gzip_bytes=len(packed))
        for f in [folder/'waves.vcd',binary]:assert f.resolve().is_relative_to(out);f.unlink()
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-pin-numeric-special-v1',passed=True,base_commit=BASE,prior_policy_commit=BASE if a.exact_zero_pc else POLICY_BASE,input_corpus='exact-zero-PC24-PC53' if a.exact_zero_pc else 'unnormal-special',
        full_input_cases=len(all_rows),selected_input_indices=indices,selected_cases=960,profiles=8,steps=steps,mutants_rejected=2,prior_policy_failed=True,
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256={p.name:sha(p.read_bytes()) for p in [fixture,context_file]},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,RTL_changed=True,
        qualification=('Own exact reduced-PC copy corpus, stratified i*count//960. ' if a.exact_zero_pc else '')+'Own CPU/QS/bus model, cache first word poisoned in backing memory after CPU capture.960 own specification/rational cases, selection indices and complete corpus length retained,8086/8088,continuous3/5 and24/5,READY optional. Actual result80/tag/flags/TOP/IP/DP and physical-final-T4 publication checked. No original CPU/chip captures, native timing or fitted FPGA claim.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,profiles=8,scenarios=960,mutants=2)))


if __name__=='__main__':main()
