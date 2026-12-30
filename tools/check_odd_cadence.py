# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare a frozen pin benchmark plus common odd context cases across revisions."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
from check_pin_cadence import frames,context_busy_bench

ROOT=Path(__file__).resolve().parents[1]
BASE='9f52a67ff4630e770dd2fb0ff33f00979110b0d1'
SIGNALS=('clk initialize cpu_rise cpu_fall ready_pin ad_out ad_oe a_status_out bhe_out '
         'status_out status_oe controller_ale controller_mrdc_n controller_mwtc_n '
         'rq0_drive_low cpu_gt commands normal_return step_enable checking_frstor base')
sha=lambda data:hashlib.sha256(data).hexdigest()

def analyze(path,mode):
    previous,fall,granted={},0,False
    cycles,releases=[],[]
    held=False
    for _,row in frames(path):
        if row.get('clk')==1 and previous.get('clk')==0 and row.get('cpu_fall'):
            fall+=1
        if row.get('cpu_gt') and not previous.get('cpu_gt'):granted=True
        if row.get('step_enable')==0:held=True
        if not row.get('initialize'):
            if row.get('controller_ale') and not previous.get('controller_ale'):
                assert row['cpu_fall'] and row['ad_oe']==65535
                cycles.append(dict(command=row['commands'],address=(row['a_status_out']<<16)|row['ad_out'],
                    lanes=1 if mode else (not row['bhe_out'])*2+(not (row['ad_out']&1)),write=row['status_out']==6,
                    t1_fall=fall,paused_since_previous=held,frstor=bool(row['checking_frstor']),base=row['base']))
                held=False
            if any(row.get(pin)==1 and previous.get(pin)==0 for pin in ('controller_mrdc_n','controller_mwtc_n')):
                assert cycles and row['cpu_fall']
                cycles[-1]['t4_start_fall']=fall
            if row.get('rq0_drive_low') and not previous.get('rq0_drive_low') and granted:
                assert cycles and 't4_start_fall' in cycles[-1]
                releases.append(dict(command=row['commands'],after_t4_clocks=fall-cycles[-1]['t4_start_fall']-1,
                                     rejected=not row['normal_return']))
                granted=False
        previous=row
    assert cycles and releases and not granted
    commands={}
    for cycle in cycles:commands.setdefault(cycle['command'],[]).append(cycle)
    intervals=[]
    for command,stream in commands.items():
        odd=bool(stream[0]['address']&1)
        for first,second in zip(stream,stream[1:]):
            intervals.append(dict(command=command,odd=odd,write=first['write'],
                previous_address=first['address'],address=second['address'],
                clocks=second['t1_fall']-first['t1_fall'],paused=second['paused_since_previous'],
                ready_wait=first['t4_start_fall']-first['t1_fall']!=3,
                header_boundary=second['frstor'] and second['address']==((second['base']+14)&0xfffff)))
    histogram=lambda rows:dict(sorted(Counter(row['clocks'] for row in rows).items()))
    qualified=[row for row in intervals if row['odd'] and not row['paused'] and not row['ready_wait']]
    return dict(cycles=cycles,releases=releases,intervals=intervals,
        odd_unpaused_intervals=qualified,odd_unpaused_histogram=histogram(qualified),
        header_to_payload_intervals=[row for row in intervals if row['header_boundary']],
        odd_read_histogram=histogram([row for row in qualified if not row['write']]),
        odd_write_histogram=histogram([row for row in qualified if row['write']]))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():parser.error('new build directory required')
    out.mkdir(parents=True)
    git=['git','-c','safe.directory='+ROOT.as_posix()]
    def original(path):return subprocess.check_output(git+['show',BASE+':'+path],cwd=ROOT)
    baseline_names=subprocess.check_output(git+['ls-tree','-r','--name-only',BASE,'rtl'],cwd=ROOT).decode().splitlines()
    baseline_names=[path for path in baseline_names if path.endswith('.sv') and path.count('/')==1]
    names=sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'rtl').glob('*.sv'))
    original_bench=original('sim/pin_slice_tb.sv')
    injection='initial begin\n        $dumpfile("waves.vcd");\n        $dumpvars(0,'+','.join(SIGNALS.split())+');'
    assert original_bench.count(b'initial begin')==1
    # Same own extension in BOTH revisions. The frozen74 cases lack a full
    # odd FNSAVE, so they alone cannot detect a lost second local preview.
    extension='''
        init_command();
        image=vectors[0];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];
        image[95:80]=0;image[111:96]=16'ha000;
        base=20'h10001;for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +:8];
        cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);observed_command(16'hdd20);finish(0);
        base=20'h50001;cycles=0;expected_cycles=bus_cycles(94);observed_command(16'hdd30);finish(0);
        for(j=0;j<94;j=j+1)check(memory[20'(base+j)]===image[8*j +:8],"common odd full save preserves complete captured image");
'''
    marker=b'        $display("PASS pin slice:'
    assert original_bench.count(marker)==1
    bench=out/'bench.sv';bench.write_bytes(context_busy_bench(original_bench.replace(b'initial begin',injection.encode()).replace(marker,extension.encode()+marker).decode()).encode())
    import sys
    sys.path.insert(0,str(ROOT/'verification'))
    from context_reference import fixtures
    cases=fixtures();vectors=out/'vectors.hex'
    vectors.write_text(''.join(f'{int.from_bytes(cases[t*32+g*4][0],"little"):0188x}\n' for t in range(8) for g in range(4)),encoding='ascii')
    suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    mutations={
        'all-odd-preparation-disabled':('rtl/palim8087_pin_odd_bridge.sv','assign prepare_valid=PREPARE && healthy',"assign prepare_valid=1'b0 && PREPARE && healthy"),
        'odd-read-preparation-disabled':('rtl/palim8087_pin_odd_bridge.sv','assign prepare_valid=PREPARE && healthy','assign prepare_valid=write_mode && PREPARE && healthy'),
        'odd-write-preparation-disabled':('rtl/palim8087_pin_odd_bridge.sv','assign prepare_valid=PREPARE && healthy','assign prepare_valid=!write_mode && PREPARE && healthy'),
        'second-local-preview-disabled':('rtl/palim8087_context_transfer.sv','wire second_look=look_valid',"wire second_look=1'b0 && look_valid"),
    }
    results,decoded,source_maps={},{},{}
    for label in ['baseline','current',*mutations]:
        snapshot=out/label/'source';snapshot.mkdir(parents=True)
        hashes={}
        for path in (baseline_names if label=='baseline' else names):
            data=original(path) if label=='baseline' else (ROOT/path).read_bytes().replace(b'\r\n',b'\n')
            if label in mutations and path==mutations[label][0]:
                _,old,new=mutations[label];assert data.count(old.encode())==1
                data=data.replace(old.encode(),new.encode())
            (snapshot/Path(path).name).write_bytes(data);hashes[path]=sha(data)
        source_maps[label]=hashes;results[label]={}
        for mode in ([0,1] if label in ('baseline','current') else [0]):
            directory=out/label/str(mode);directory.mkdir();image=directory/'sim.vvp'
            command=[str(compiler),'-g2012',*([] if label=='baseline' else ['-DPALIM8087_CONTEXT_BUSY']),'-s','pin_slice_tb','-Ppin_slice_tb.MODE_8088='+str(mode),
                     '-o',str(image),*map(str,sorted(snapshot.glob('*.sv'))),str(bench)]
            compile=subprocess.run(command,capture_output=True,env=env,timeout=120)
            (directory/'compile.log').write_bytes(compile.stdout+compile.stderr)
            assert compile.returncode==0,str(directory/'compile.log')
            run=subprocess.run([str(runtime),str(image),'+vectors='+str(vectors)],cwd=directory,capture_output=True,env=env,timeout=120)
            log=run.stdout+run.stderr;(directory/'run.log').write_bytes(log)
            assert run.returncode==0 and b'PASS pin slice' in log,str(directory/'run.log')
            metrics=analyze(directory/'waves.vcd',mode);decoded[label,mode]=metrics
            (directory/'decoded.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf-8',newline='\n')
            results[label][str(mode)]=dict(physical_cycles=len(metrics['cycles']),leases=len(metrics['releases']),
                odd_unpaused_histogram=metrics['odd_unpaused_histogram'],odd_read_histogram=metrics['odd_read_histogram'],
                odd_write_histogram=metrics['odd_write_histogram'],wave_sha256=sha((directory/'waves.vcd').read_bytes()),
                header_to_payload_intervals=metrics['header_to_payload_intervals'],
                decoded_sha256=sha((directory/'decoded.json').read_bytes()),log_sha256=sha(log),functional_bench_passed=True)
    sequence=lambda metrics:[(r['command'],r['address'],r['lanes'],r['write']) for r in metrics['cycles']]
    for mode in (0,1):
        before,after=decoded['baseline',mode],decoded['current',mode]
        assert sequence(before)==sequence(after),'physical sequence changed'
        assert before['releases']==after['releases'],'return cadence/leases changed'
        if mode==0:
            assert min(before['odd_unpaused_histogram'])>=5 and 5 in before['odd_unpaused_histogram']
            assert set(after['odd_unpaused_histogram'])=={4}
            assert len(before['odd_unpaused_intervals'])==len(after['odd_unpaused_intervals'])
        else:assert before['intervals']==after['intervals'],'8088 cadence changed'
    for label in mutations:
        metrics=decoded[label,0]
        assert sequence(metrics)==sequence(decoded['current',0])
        assert metrics['releases']==decoded['current',0]['releases']
        assert metrics['odd_unpaused_histogram']!=decoded['current',0]['odd_unpaused_histogram'],'undetected '+label
    dependencies=['tools/check_odd_cadence.py','tools/check_pin_cadence.py','verification/context_reference.py']
    result=dict(schema='palim8087-odd-t4-cadence-v1',passed=True,baseline_commit=BASE,bench_commit=BASE,
        results=results,performance_mutants_detected=list(mutations),
        source_git_lf_sha256={**source_maps['current'],**{p:sha((ROOT/p).read_bytes().replace(b'\r\n',b'\n')) for p in dependencies}},
        baseline_sources_sha256=source_maps['baseline'],baseline_bench_sha256=sha(original_bench),
        instrumented_bench_sha256=sha(bench.read_bytes()),tools_sha256={p.name:sha(p.read_bytes()) for p in (compiler,runtime)},
        common_bench_extension_commands=3,total_commands_per_width=77,
        qualification='Same frozen74-command own pin bench plus identical three-command odd FRSTOR/FNSAVE extension, default packed profile in both revisions. Public-wave count/address/lane/order and cadence comparison; paused/READY intervals labeled separately. No original instruction latency, analog timing or native chip traces.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,results=results,performance_mutants_detected=list(mutations))))

if __name__=='__main__':main()
