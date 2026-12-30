# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay FPREM raw-format exits in the numeric sequencer and digital pins."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from check_f2xm1_pins import BENCH as PIN, SIGNALS, digest, simulate_profiles
from probe_f2xm1_neighborhood import ROOT, source_hashes
from probe_fprem_raw_tiny import INFINITY, cc
from remainder_reference import evaluate
from scale_nan_remainder_c2_reference import image, pack

SLICE = 'sim/special_pair_tb.sv'
CORE = 'rtl/palim8087_numeric_slice.sv'
REMAINDER = 'rtl/palim8087_remainder.sv'


def replaced(text, changes):
    for old,new in changes:
        assert text.count(old)==1,old
        text=text.replace(old,new)
    return text


def frame(a,b,ta,tb,top,cw,prior):
    data,_tag,flags,unsupported,raw,known,_=evaluate(a,b,ta,tb,prior,15,cw>>4&1,cw>>1&1,cw&1,
                                                     precision=cw>>8&3,rounding=cw>>10&3)
    code=1 if unsupported else 2 if flags&~cw else 0
    before_exception=bool(flags&3&~cw)
    write=not unsupported and not before_exception
    if before_exception:
        raw=known=0
    before=image(a,b,ta,tb,top,cw,prior,8)
    return pack(before,0xd9f8,data,code,flags,int(write),0 if 3 in (ta,tb) else 10,raw,known)


def fixtures(capture):
    report=json.loads(capture.read_bytes())
    assert report['schema']=='palim8087-fprem-raw-tiny-software-v3'
    assert report['passed'] and not report['native_capture']
    assert source_hashes(report['sources_sha256'])==report['sources_sha256']
    frames,buckets=[],{}
    for r in report['results']:
        if not r['modeled']:
            continue
        a,b,cw=(int(r[key],16) for key in ('a','b','cw'))
        observe=r['observed']
        data,tag,flags,unsupported,raw,known,_=evaluate(a,b,*r['tags'],r['cc'],15,cw>>4&1,cw>>1&1,cw&1,
                                                        precision=cw>>8&3,rounding=cw>>10&3)
        assert not unsupported and known in (0,4)
        if r['family'].endswith('-pre'):
            assert (f'{a:020X}',r['tags'][0],flags)==(observe['result'],observe['tag'],observe['flags'])
        else:
            assert (f'{data:020X}',tag,flags,raw)==(observe['result'],observe['tag'],observe['flags'],cc(observe['sw']))
        family=r['family']
        if family=='finite-pseudo':
            gap=(a>>64&0x7fff)-(b>>64&0x7fff)
            family=(family,'copy' if gap<0 else 'complete' if gap<64 else 'partial')
        for iem in (0,1):
            control=(cw&~0x80)|iem<<7
            v=frame(a,b,*r['tags'],r['top'],control,r['cc'])
            frames.append(v)
            if r['family'].startswith(('tiny-gradual','D-normal-gradual')):
                # Keep P traps, rounded zero and a rounded J at exponent zero.
                key=(family,iem,cw>>8&3,bool(flags&32&~cw),
                     'zero' if tag==1 else 'J' if data>>63&1 else 'fraction')
            else:
                key=(family,iem,a>>79,b>>79)
            buckets.setdefault(key,[]).append(v)
    # Contradictory tags, empty and special operands precede the raw exits.
    controls=[frame(a,b,ta,tb,7,cw,15) for a,b,ta,tb in (
        (1<<64,INFINITY,1,2),(1<<64|1,INFINITY,0,0),(1<<64,INFINITY,3,2),
        (1<<64,1<<64|1,0,0),(1,INFINITY,2,2),(1<<63,INFINITY,2,2),
        (1<<64|1,1<<64|1<<63,0,0),(1,1<<64|1<<63,2,0),(1<<63,1<<64|1<<63,2,0))
        for cw in (0x03fc,0x037d,0x03ff,0x037e,0x01ff)]
    rng=Random(0x8087_F8)
    pins=[v for group in buckets.values() for v in rng.sample(group,min(3,len(group)))]
    pins.extend(controls)
    rng.shuffle(pins)
    return frames+controls,pins,len(controls)


def main():
    parser=ArgumentParser(description=__doc__)
    for name in ('iverilog-bin','capture','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    frames,pins,guards=fixtures(args.capture)
    out.mkdir(parents=True)
    rtl=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    files=[*rtl,SLICE,PIN,'tools/check_fprem_raw_tiny.py','tools/probe_fprem_raw_tiny.py',
           'tools/check_f2xm1_pins.py','tools/check_pin_cadence.py','verification/remainder_reference.py',
           'verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py',
           'verification/load_reference.py','verification/pin_ratio_reference.py','verification/rounding_reference.py']
    hashes=source_hashes(files)
    sources=out/'source'
    for name in files:
        dest=sources/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))

    def write_fixture(path,values):
        path.write_text(''.join(f'{v:0218x}\n' for v in values),encoding='ascii',newline='\n')

    seq_fixture=out/'sequencer.hex'
    pin_fixture=out/'pins.hex'
    write_fixture(seq_fixture,frames)
    write_fixture(pin_fixture,pins)
    driver=out/'infinity_tb.sv'
    seq=replaced((sources/SLICE).read_text(encoding='utf-8'),(
        ('expected_tags[2*old_top+:2]=2;', "expected_tags[2*old_top+:2]=pair_result[78:0]==0 ? 1 : (pair_result[78:64]==0 || pair_result[78:64]==15'h7fff) ? 2 : 0;"),
        ('expected_sw=(expected_sw&~expected_mask)|({1\'b0,pair_cc[3],3\'b0,pair_cc[2:0],8\'d0}&expected_mask);',
         "expected_sw=(expected_sw&~(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask))"
         "|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask));"),
    ))
    seq=replaced(seq,(
        ("((old_status_mask&~16'h4700)|expected_mask)",
         "((expected_code==1 || (expected_flags[1] && !cw[1])) ? old_status_mask : "
         "((old_status_mask&~16'h4700)|expected_mask))"),
    ))
    start=seq.index('        // Both new result paths:')
    end=seq.index('        $display(',start)
    seq=seq[:start]+"""        for(pair_number=0;pair_number<3;pair_number=pair_number+1)begin
            image=0;image[15:0]=16'h03ff;image[31:16]=16'h7f00;image[47:32]=16'h0002;
            for(j=0;j<8;j=j+1)image[112+80*j+:80]=80'h3fff8000000000000000;
            image[112+:80]=pair_number==0 ? 80'h80010000000000000000 : 80'h80000080000000000001;
            image[192+:80]=pair_number==0 ? 80'hffff8000000000000000 : 80'h00018000000000000000;
            if(pair_number!=0)begin image[47:32]=16'h8000;image[15:0]=16'h00df;end
            restore_image();start_command(16'hd9f8,0);timeout=0;
            if(pair_number==0)begin
                while(dut.state!=dut.READ_RESPONSE)begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"read cancellation target timeout");end
            end else if(pair_number==1)begin
                while(dut.state!=dut.REMAINDER_WAIT)begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"FPREM cancellation target timeout");end
            end else begin
                while(!(dut.state==3 && dut.limb==2))begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"write cancellation target timeout");end
            end
            step_enable=0;repeat(2)tick();step_enable=1;ordinary(16'hdbe3,0,0);
            ordinary(16'hdb28,80'h4001a123456789abcdef,0);repeat(30)tick();
            require(!busy && !response_valid && !interrupt_pending && status_word[5:0]==0 && stack_top==7 && tag_word==16'h3fff,
                    "INIT cancels raw FPREM without a late result");
            inspect(7);require(inspected==80'h4001a123456789abcdef,"fresh payload survives cancelled raw result");
        end
        image[31:16]=16'h3800;image[47:32]=0;
        image[112+:80]=80'h80410000000000000000;
        image[192+:80]=80'h00018000000000000000;
        restore_image();ordinary(16'hd9f8,0,0);
        require(status_word[10] && stack_top==7 && tag_word[15:14]==1,"gap 64 returns signed zero with partial C2");
        ordinary(16'hd9f8,0,0);
        require(!status_word[10] && stack_top==7 && tag_word[15:14]==1,"repeating FPREM completes the signed zero");
        inspect(7);require(inspected==80'h80000000000000000000,"partial-to-complete sequence keeps the sign");
"""+seq[end:]
    driver.write_text(seq,encoding='utf-8',newline='\n')
    pin_driver=out/'pin_driver.sv'
    pin=replaced((sources/PIN).read_text(encoding='utf-8'),(
        ('empty_tags[2*empty_top+:2]=2;', "empty_tags[2*empty_top+:2]=pair_result[78:0]==0 ? 1 : (pair_result[78:64]==0 || pair_result[78:64]==15'h7fff) ? 2 : 0;"),
        ("empty_sw=(empty_sw&~pair_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&pair_mask);",
         "empty_sw=(empty_sw&~(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask))"
         "|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !empty_flags[0] ? 16'h4700 : pair_mask));"),
        ('reg [15:0] empty_tags,empty_sw;', 'reg [15:0] empty_tags,empty_sw,initial_cc_mask;'),
        ('empty_top=image[29:27];',"initial_cc_mask=status_defined_mask & 16'h4700;empty_top=image[29:27];"),
        ("(status_defined_mask&16'h4700)===pair_mask",
         "(status_defined_mask&16'h4700)===((empty_code==1 || (empty_flags[1] && !control_word[1])) ? initial_cc_mask : pair_mask)"),
        ('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');'),
    ))
    pin_driver.write_text(pin,encoding='utf-8',newline='\n')
    iv=args.iverilog_bin/'iverilog.exe'
    vvp=args.iverilog_bin/'vvp.exe'
    env=dict(os.environ,PATH=str(iv.parent)+os.pathsep+os.environ.get('PATH',''))
    steps=[]
    remainder=(sources/REMAINDER).read_text(encoding='utf-8')
    core=(sources/CORE).read_text(encoding='utf-8')
    def prior(commit,path):
        return subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT).decode()
    previous={path:prior('acac0c2',path) for path in (REMAINDER,CORE)}
    previous_finite={path:prior('16a634a',path) for path in (REMAINDER,CORE)}
    previous_denormal={path:prior('2b650be',path) for path in (REMAINDER,CORE)}
    witness=[frame(0x80010000000000000001,INFINITY,0,2,7,0x03ff,15)]
    tiny=out/'witness.hex'
    write_fixture(tiny,witness)
    finite=out/'partial-zero.hex'
    write_fixture(finite,[frame(65<<64|1<<79,1<<64|1<<63,0,0,7,0x03ff,15)])
    raw='response_data<=saved_a;response_tag<=0;'
    cc_mask='response_condition<=0;response_condition_mask<=4;'
    jobs={
        'current':{},
        'previous-rtl':previous,
        'normalize-raw':{REMAINDER:replaced(remainder,((raw,'response_data<=normalized_a;response_tag<=0;'),))},
        'retag-raw-zero':{REMAINDER:replaced(remainder,((raw,'response_data<=saved_a;response_tag<=1;'),))},
        'leave-C2-set':{REMAINDER:replaced(remainder,((cc_mask,'response_condition<=4;response_condition_mask<=4;'),))},
        'preserve-quotient-history':{REMAINDER:replaced(remainder,((cc_mask,"response_condition<=saved_condition & 4'hb;response_condition_mask<=4;"),))},
        'qualify-all-CC':{REMAINDER:replaced(remainder,((cc_mask,'response_condition<=0;response_condition_mask<=15;'),))},
        'retire-before-writes':{CORE:replaced(core,(
            ('else begin completion_code<=|(remainder_exceptions & ~saved_masks) ? 2\'d2 : 2\'d0;state<=WRITE_REQUEST;end',
             "else begin completion_code<=0;commit_payload<=0;state<=METADATA;end"),))},
    }
    finite_jobs={
        'lose-partial-zero-C2':{REMAINDER:replaced(remainder,(
            ("response_condition<=a_normal_exponent >= $signed({3'd0,saved_b[78:64]}) ? 4'd4 : 4'd0;",
             'response_condition<=0;'),))},
        'retain-pseudo-on-partial':{REMAINDER:replaced(remainder,(
            ("response_data<={saved_a[79],79'd0};response_tag<=1;",
             'response_data<=saved_a;response_tag<=1;'),))},
    }
    gradual=out/'gradual.hex'
    write_fixture(gradual,[frame(0x80010080000000000001,0x00018000000000000000,0,0,7,0x00df,15)])
    denormal=out/'denormal-infinity.hex'
    write_fixture(denormal,[frame(0x80000000000000000001,INFINITY,2,2,7,0x03ff,15)])
    d_copy=out/'d-copy.hex'
    write_fixture(d_copy,[frame(0x80000000000000000001,0x00028000000000000000,2,0,7,0x03ef,15)])
    d_gradual=out/'d-gradual.hex'
    write_fixture(d_gradual,[frame(0x80000080000000000001,0x00018000000000000000,2,0,7,0x00df,15)])
    new_jobs={
        'previous-finite-rtl':(gradual,previous_finite),
        'previous-D-copy-rtl':(d_copy,previous_denormal),
        'previous-D-gradual-rtl':(d_gradual,previous_denormal),
        'compare-D-before-conversion':(d_gradual,{REMAINDER:replaced(remainder,(
            ('raw_exponent_less=working_a_exponent<saved_b[78:64];',
             'raw_exponent_less=saved_a[78:64]<saved_b[78:64];'),))}),
        'lose-gradual-D':(d_gradual,{REMAINDER:replaced(remainder,(
            ("response_exceptions<={tiny_inexact,!tiny_directed,2'b00,a_canonical_denormal,1'b0};",
             "response_exceptions<={tiny_inexact,!tiny_directed,4'b0000};"),))}),
        'lose-gradual-sticky':(gradual,{REMAINDER:replaced(remainder,(
            ("response_exceptions<={tiny_inexact,!tiny_directed,2'b00,a_canonical_denormal,1'b0};",
             "response_exceptions<={1'b0,!tiny_directed,2'b00,a_canonical_denormal,1'b0};"),))}),
        'denormal-skip-exponent':(denormal,{REMAINDER:replaced(remainder,(
            ("response_data<={saved_a[79],15'd1,saved_a[63:0]};response_tag<=0;",
             "response_data<=saved_a;response_tag<=0;"),))}),
    }
    jobs.update(finite_jobs)
    jobs.update({name:changes for name,(_,changes) in new_jobs.items()})
    checks=0
    for name,changes in jobs.items():
        dest=out/(name+'.vvp')
        file_list=[]
        for path in rtl:
            if path in changes:
                f=out/(name+'-'+Path(path).name)
                f.write_text(changes[path],encoding='utf-8',newline='\n')
            else:
                f=sources/path
            file_list.append(f)
        compile_run=subprocess.run([iv,'-g2012','-s','special_pair_tb','-o',dest,*file_list,driver],
                                   env=env,capture_output=True,timeout=120)
        clog=out/(name+'-compile.log')
        clog.write_bytes(compile_run.stdout+compile_run.stderr)
        assert not compile_run.returncode,clog
        dataset,count=(new_jobs[name][0] if name in new_jobs else finite if name in finite_jobs else tiny,
                       1) if changes else (seq_fixture,len(frames))
        result=subprocess.run([vvp,dest,'+vectors='+str(dataset),'+count='+str(count)],
                              env=env,capture_output=True,timeout=300)
        log=out/(name+'.log')
        log.write_bytes(result.stdout+result.stderr)
        dest.unlink()
        if changes:
            assert result.returncode and b'FATAL' in result.stdout and b'timeout' not in result.stdout,log
        else:
            match=re.search(rb'PASS special pair: (\d+) checks, (\d+) cases',result.stdout)
            assert not result.returncode and match and int(match[2])==len(frames),log
            checks=int(match[1])
            print(len(frames),'sequencer contexts',checks,'checks',flush=True)
        steps.append(dict(name=name,exit_code=result.returncode,log_sha256=digest(log),compile_sha256=digest(clog)))
    profiles,tools=simulate_profiles(args.iverilog_bin,out,rtl,pin_driver,pin_fixture,len(pins),'NaN C2',workers=2)
    assert source_hashes(files)==hashes
    report=dict(schema='palim8087-fprem-raw-tiny-rtl-v3',passed=True,native_capture=False,
                capture_sha256=digest(args.capture),sources_sha256=hashes,steps=steps,
                sequencer_vectors=len(frames),sequencer_checks=checks,guard_controls=guards,
                cancellation_cases=3,negative_controls=len(jobs)-1,pins=profiles,
                sequencer_fixture_sha256=digest(seq_fixture),pin_fixture_sha256=digest(pin_fixture),
                benches_sha256={'sequencer':digest(driver),'pins':digest(pin_driver)},tools_sha256=tools)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')


if __name__=='__main__':
    main()
