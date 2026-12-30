# SPDX-License-Identifier: GPL-3.0-or-later
"""Check odd8086 byte/word packing, physical commitment and cancellation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from collections import Counter
from check_pin_cadence import frames

ROOT=Path(__file__).resolve().parents[1]

def public_packing(path):
    previous,fall,groups={},0,{}
    for _,row in frames(path):
        if row.get('clk')==1 and previous.get('clk')==0 and row.get('cpu_fall'):
            fall+=1
        if row.get('profile')==0 and row.get('controller_ale') and not previous.get('controller_ale'):
            key=tuple(row[name] for name in ('direction','wrap','length','stalls'))
            groups.setdefault(key,[]).append(dict(fall=fall,address=(row['a_status_out']<<16)|row['ad_out'],
                                                  lanes=(not row['bhe_out'])*2+(not (row['ad_out']&1))))
        previous=row
    assert len(groups)==56
    rows=[]
    for (write,wrap,length,stalls),cycles in groups.items():
        barrier=14 if not write and length==94 and stalls else 0
        assert len(cycles)==length//2+1+bool(barrier)
        offset=0
        for cycle in cycles:
            address=((0xfffff if wrap else 0x10001)+offset)&0xfffff
            remaining=(barrier if offset<barrier else length)-offset
            size=1 if offset in (0,barrier) or remaining==1 else 2
            assert cycle['address']==address and cycle['lanes']==(3 if size==2 else 2 if address&1 else 1)
            offset+=size
        assert offset==length
        gaps=Counter(b['fall']-a['fall'] for a,b in zip(cycles,cycles[1:]))
        if not stalls:assert gaps=={4:len(cycles)-1},'zero-wait packed cadence must remain four clocks'
        rows.append(dict(write=bool(write),wrap=bool(wrap),bytes=length,stalls=bool(stalls),
                         header_barrier_bytes=barrier,physical_cycles=len(cycles),t1_distance_clocks=dict(sorted(gaps.items()))))
    return dict(cases=rows,qualification='Public-pin VCD decode, own stimulus case markers. Counts and digital intervals only; no native instruction latency or physical MHz qualified.')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():parser.error('new build directory required')
    out.mkdir(parents=True)
    suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime=compiler.with_name('vvp'+suffix)
    sha=lambda data:hashlib.sha256(data).hexdigest()
    names=['rtl/palim8087_pin_word_master.sv','rtl/palim8087_pin_odd_bridge.sv',
           'sim/pin_odd_burst_tb.sv','tools/check_odd_bursts.py','tools/check_pin_cadence.py']
    for name in names:
        target=out/'source'/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    mutations={
        'head-as-word':('rtl/palim8087_pin_odd_bridge.sv','assign word_byte=state==HEAD_ISSUE || !body_more;',"assign word_byte=1'b0;"),
        'body-as-byte':('rtl/palim8087_pin_odd_bridge.sv','assign word_byte=state==HEAD_ISSUE || !body_more;',"assign word_byte=1'b1;"),
        'lost-read-carry':('rtl/palim8087_pin_odd_bridge.sv','carry<=write_mode ? following_low : response_data[15:8];','carry<=write_mode ? following_low : response_data[7:0];'),
        'lost-write-carry':('rtl/palim8087_pin_odd_bridge.sv','carry<=write_mode ? following_low : response_data[15:8];',"carry<=write_mode ? 8'd0 : response_data[15:8];"),
        'early-high-ack':('rtl/palim8087_pin_odd_bridge.sv','state==WRITE_ACK || completing_write','state==WRITE_ACK || state==BODY_ISSUE || completing_write'),
        'read-before-barrier':('rtl/palim8087_pin_odd_bridge.sv','(write_mode ? client_after_next_write : client_after_next_read)',"(write_mode ? client_after_next_write : 1'b1)"),
        'wrong-byte-lane':('rtl/palim8087_pin_word_master.sv','byte_mode && address[0]','byte_mode && !address[0]'),
        'retain-cancelled-carry':('rtl/palim8087_pin_odd_bridge.sv','if(initialize || cancel)begin','if(initialize)begin'),
        'unvalidated-head-preparation':('rtl/palim8087_pin_odd_bridge.sv','write_mode ? client_next_write : client_header_validated',"write_mode ? client_next_write : 1'b1"),
        'lose-prepared-byte-width':('rtl/palim8087_pin_word_master.sv','prepared_byte<=prepare_byte;',"prepared_byte<=1'b0;"),
        'withdraw-reserved-reply':('rtl/palim8087_pin_odd_bridge.sv','assign response_ready=healthy &&','assign response_ready=healthy && !armed &&'),
        'lose-adopted-write-high':('rtl/palim8087_pin_odd_bridge.sv','if(write_mode)data[15:8]<=armed_data[7:0];',"if(write_mode)data[15:8]<=8'd0;"),
    }
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    baselines,steps={},[]
    jobs=[('extra'+str(extra),extra,None) for extra in (0,2)]
    jobs += [(name,0,change) for name,change in mutations.items()]
    for name,extra,change in jobs:
        directory=out/name;directory.mkdir()
        rtl=[out/'source'/path for path in names if path.startswith('rtl/')]
        if change:
            path,old,new=change;text=(out/'source'/path).read_text()
            assert text.count(old)==1,(name,old)
            mutated=directory/Path(path).name;mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[mutated if p==out/'source'/path else p for p in rtl]
        image=directory/'sim.vvp'
        command=[str(compiler),'-g2012','-s','pin_odd_burst_tb','-Ppin_odd_burst_tb.EXTRA_SERVICE='+str(extra),
                 '-o',str(image),*map(str,rtl),str(out/'source/sim/pin_odd_burst_tb.sv')]
        compiled=subprocess.run(command,capture_output=True,env=env,timeout=120)
        (directory/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode==0,compiled.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image)],cwd=directory,capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(directory/'run.log').write_bytes(log)
        match=re.search(rb'PASS pin odd burst: (\d+) checks, (\d+) cases',log)
        if change:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        else:
            assert run.returncode==0 and match,log.decode(errors='replace')
            baselines[name]=dict(checks=int(match[1]),cases=int(match[2]),service_edges_per_cpu_clock=8+2*extra,
                                 wave_sha256=sha((directory/'waves.vcd').read_bytes()),public_packing=public_packing(directory/'waves.vcd'))
        steps.append(dict(name=name,exit_code=run.returncode,expected_rejection=change is not None,log_sha256=sha(log)))
    result=dict(schema='palim8087-odd-bursts-v1',passed=True,baselines=baselines,steps=steps,mutants_rejected=len(mutations),
        source_git_lf_sha256={path:sha((out/'source'/path).read_bytes()) for path in names},
        tools_sha256={p.name:sha(p.read_bytes()) for p in (compiler,runtime)},
        qualification='Own public-pin memory and byte scoreboard, synthetic service phases. Packing follows AP-113; native latency, READY abort edge and electrical behavior not qualified. Header barrier intentionally segments reads. No independent CPU/chip traces.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines={name:{key:value for key,value in result.items() if key!='public_packing'}
                                               for name,result in baselines.items()},mutants_rejected=len(mutations))))

if __name__=='__main__':main()
