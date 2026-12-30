# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay FSCALE finite and exceptional operands through RTL and the digital pins."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from check_f2xm1_pins import BENCH as PIN, SIGNALS, digest, simulate_profiles
from load_reference import decode_extended, encode_normal, power_two
from probe_f2xm1_neighborhood import ROOT, source_hashes
from scale_denormal_finite_reference import J, SIGN, evaluate
from scale_denormal_range_reference import evaluate_range
from scale_reference import gradual_underflow, scale as scale_normal
from scale_denormal_nan_reference import vectors as nan_vectors
from scale_nan_remainder_c2_reference import image, pack

SLICE = 'sim/special_pair_tb.sv'
CORE = 'rtl/palim8087_numeric_slice.sv'
SCALE = 'rtl/palim8087_scale.sv'


def replaced(text, changes):
    for old, new in changes:
        assert text.count(old)==1,old
        text=text.replace(old,new)
    return text


def make_fixtures(capture, range_capture, word_capture, normal_capture, masked_capture, round_c1):
    report=json.loads(capture.read_bytes())
    assert report['schema']=='palim8087-fscale-denormal-finite-software-v1' and report['passed'] and not report['native_capture']
    assert source_hashes(report['sources_sha256'])==report['sources_sha256']
    frames, groups, counts = [], defaultdict(list), Counter()
    entries = report['results']
    for path,schema in ((range_capture,'palim8087-fscale-denormal-range-software-v1'),
                        (word_capture,'palim8087-fscale-exponent-word-software-v1'),
                        (normal_capture,'palim8087-fscale-normal-extreme-software-v1'),
                        (masked_capture,'palim8087-fscale-masked-normal-software-v1')):
        if path:
            expanded = json.loads(path.read_bytes())
            assert expanded['schema']==schema
            assert expanded['passed'] and not expanded['native_capture']
            assert source_hashes(expanded['sources_sha256'])==expanded['sources_sha256']
            entries = entries + expanded['results']
    for entry in entries:
        if entry['operation']!=0xfd:
            continue
        a,b,cw=(int(entry[key],16) for key in ('a','b','cw'))
        for iem in (0,1):
            control=(cw&~0x80)|iem<<7
            if entry['tags']==[0,0]:
                outcome,tag,flags,unsupported=scale_normal(a,b,control>>3&3,control>>10&3,control>>8&3)
                code=1 if unsupported else 2 if flags&~control else 0
                write=not unsupported
            else:
                ranged=evaluate_range(a,b,*entry['tags'],control)
                outcome,tag,flags,code=ranged or evaluate(a,b,*entry['tags'],control)
                write=ranged is not None or code==0
            if code!=1:
                observed=entry['observed']
                assert (f'{outcome:020X}',tag,flags)==(observed['result'],observed['tag'],observed['flags'])
            initial=image(a,b,*entry['tags'],entry['top'],control,entry['cc'],32 if control&32 else 4)
            c1=entry.get('rounded_up') if round_c1 else None
            cc,cm=(0,0) if c1 is None else (c1<<1,2)
            frame=(pack(initial,0xd9fd,outcome,code,flags,int(write),10,cc,cm)<<2)|tag
            counts[code]+=1
            frames.append(frame)
            family=entry['family']
            if 'rounded_up' in entry:
                kind=('J' if outcome&J else 'guard' if entry['distance'] in (63,64,65)
                      else 'long' if entry['distance']>65 else 'short')
                family=('masked',kind,control>>8&3,entry['rounded_up'])
            elif entry['tags']==[0,0]:
                # Keep the adjusted zero/7FFF words in separate pin groups.
                family=('normal',family,flags,(outcome>>64&0x7fff) in (0,0x7fff))
            groups[family,code,iem].append(frame)
    rng=Random(0x8087_FD)
    pins=[]
    for (family,code,iem),group in groups.items():
        limit=2 if isinstance(family,tuple) and family[0]=='masked' else 6
        pins.extend(rng.sample(group,min(limit,len(group))))
    rng.shuffle(pins)
    # Also replay representative D/NaN cases and their out-of-scope controls.
    prior=list(nan_vectors())
    frames.extend((prior[i]<<2)|2 for i in rng.sample(range(len(prior)),256))
    return frames,pins,counts


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('iverilog-bin','capture','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--range-capture',type=Path)
    parser.add_argument('--word-capture',type=Path)
    parser.add_argument('--normal-capture',type=Path)
    parser.add_argument('--masked-capture',type=Path)
    parser.add_argument('--round-c1',action='store_true')
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    frames,pins,counts=make_fixtures(args.capture,args.range_capture,args.word_capture,args.normal_capture,
                                     args.masked_capture,args.round_c1)
    out.mkdir(parents=True)
    rtl=[path.relative_to(ROOT).as_posix() for path in sorted((ROOT/'rtl').glob('*.sv'))]
    files=[*rtl,SLICE,PIN,'tools/check_scale_denormal_finite.py','tools/check_f2xm1_pins.py',
           'tools/check_pin_cadence.py','verification/scale_denormal_finite_reference.py',
           'verification/scale_denormal_nan_reference.py','verification/scale_denormal_range_reference.py',
           'verification/scale_nan_remainder_c2_reference.py','verification/scale_reference.py',
           'verification/context_reference.py','verification/load_reference.py','verification/pin_ratio_reference.py']
    hashes=source_hashes(files)
    sources=out/'source'
    for name in files:
        dest=sources/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    seq_fixture=out/'sequencer.hex'
    seq_fixture.write_text(''.join(f'{v:0218x}\n' for v in frames),encoding='ascii',newline='\n')
    pin_fixture=out/'pins.hex'
    pin_fixture.write_text(''.join(f'{v:0218x}\n' for v in pins),encoding='ascii',newline='\n')
    driver=out/'finite_tb.sv'
    seq=(sources/SLICE).read_text(encoding='utf-8')
    seq=replaced(seq,(
        ('reg [868:0] cases[', 'reg [870:0] cases['),
        ('reg [15:0] expected_tags;', 'reg [15:0] expected_tags; reg [1:0] result_tag;'),
        ('pair_cm}=cases[i];','pair_cm,result_tag}=cases[i];'),
        ('expected_tags[2*old_top+:2]=2;', 'expected_tags[2*old_top+:2]=result_tag;'),
        ('metadata and I wait for five indefinite write replies','metadata and flags wait for five write replies'),
        ('pair_number<4','pair_number<12'),
        ('if(!pair_number[0])begin','if(!pair_number[0] || pair_number==7 || pair_number==9 || pair_number==11)begin'),
        ("pair_opcode=pair_number<2 ? 16'hd9fd : 16'hd9f8;", "pair_opcode=pair_number==2 || pair_number==3 ? 16'hd9f8 : 16'hd9fd;"),
        ("cw=pair_number[0] ? 16'h03fe : 16'h03ff;", "cw=pair_number==11 ? 16'h03df : pair_number==8 || pair_number==9 ? 16'h03ef : pair_number==7 || pair_number==10 ? 16'h03f7 : pair_number[0] ? (pair_number>=4 ? 16'h03fd : 16'h03fe) : 16'h03ff;"),
        ("image[112+:80]=pair_number<2 ? 80'h7fffc000000000000123 : 80'h7fff8000000000000000;",
         "image[112+:80]=pair_number>=4 ? 80'h00006000000000000456 : pair_number<2 ? 80'h7fffc000000000000123 : 80'h7fff8000000000000000;"),
        ('restore_image();start_command(pair_opcode,0);timeout=0;',
         "if(pair_number>=6)image[192+:80]=pair_number==8 ? 80'hc00e8000000000000000 : pair_number==6 ? 80'hbfff8000000000000000 : 80'h400dfffc000000000000;\n"
         "            if(pair_number>=9)begin image[47:32]=0;\n"
         "                image[112+:80]=pair_number==10 ? 80'h7ffe8000000000000001 : 80'h00018000000000000001;\n"
         "                image[192+:80]=pair_number==11 ? 80'hc0058000000000000000 : pair_number==9 ? 80'hc00e8000000000000000 : 80'h400dfffe000000000000;end\n"
         '            restore_image();start_command(pair_opcode,0);timeout=0;'),
    ))
    if args.round_c1:
        seq=replaced(seq,(
            ('palim8087_numeric_slice dut(.*);',
             "palim8087_numeric_slice #(.EXPERIMENTAL_ROUND_C1(1'b1)) dut(.*);"),
            ("((old_status_mask&~16'h4700)|expected_mask)",
             "((old_status_mask&~16'h4700)|((pair_opcode==16'hd9fd && pair_cm==2) ? 16'd0 : expected_mask))"),
        ))
    driver.write_text(seq,encoding='utf-8',newline='\n')
    pin_driver=out/'pin_driver.sv'
    pin=(sources/PIN).read_text(encoding='utf-8')
    pin=replaced(pin,(
        ('reg [868:0] empty_vectors[','reg [870:0] empty_vectors['),
        ('reg [15:0] empty_tags,empty_sw;','reg [15:0] empty_tags,empty_sw; reg [1:0] result_tag;'),
        ('pair_cm}=empty_vectors[empty_case];','pair_cm,result_tag}=empty_vectors[empty_case];'),
        ('empty_tags[2*empty_top+:2]=2;', 'empty_tags[2*empty_top+:2]=result_tag;'),
        ('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');'),
    ))
    if args.round_c1:
        pin=replaced(pin,(
            ('#(.CPU_8088(MODE_8088))',"#(.CPU_8088(MODE_8088),.EXPERIMENTAL_ROUND_C1(1'b1))"),
            ("(status_defined_mask&16'h4700)===pair_mask",
             "(status_defined_mask&16'h4700)===((pair_opcode==16'hd9fd && pair_cm==2) ? 16'd0 : pair_mask)"),
        ))
    pin_driver.write_text(pin,encoding='utf-8',newline='\n')
    compiler=args.iverilog_bin/'iverilog.exe'
    vvp=args.iverilog_bin/'vvp.exe'
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ.get('PATH',''))
    steps={}

    def run(name,command):
        proc=subprocess.run(list(map(str,command)),env=env,capture_output=True,timeout=600)
        log=out/(name+'.log')
        log.write_bytes(proc.stdout+proc.stderr)
        steps[name]=dict(command=list(map(str,command)),exit_code=proc.returncode,log_sha256=digest(log))
        return proc

    compiled=out/'seq.vvp'
    src=[sources/name for name in rtl]
    command=[compiler,'-g2012','-s','special_pair_tb','-o',compiled]
    proc=run('compile',[*command,*src,driver])
    assert not proc.returncode,proc.stderr.decode(errors='replace')
    args_seq=[vvp,compiled,'+vectors='+str(seq_fixture),'+count='+str(len(frames))]
    proc=run('simulate',args_seq)
    match=re.search(rb'PASS special pair: (\d+) checks, (\d+) cases',proc.stdout)
    assert not proc.returncode and match and int(match[2])==len(frames),proc.stdout.decode(errors='replace')
    print(len(frames),'sequencer cases',int(match[1]),'checks',flush=True)

    core=(sources/CORE).read_text(encoding='utf-8')
    scale=(sources/SCALE).read_text(encoding='utf-8')

    def baseline(revision):
        return {name:subprocess.check_output(['git','show',revision+':'+name],cwd=ROOT).decode()
                for name in (CORE,SCALE)}

    def ranged_fixture(n,cw,negative=False):
        a,b=(SIGN if negative else 0)|(J-3),encode_normal(Fraction(n))
        outcome,tag,flags,code=evaluate_range(a,b,2,0,cw)
        return (pack(image(a,b,2,0,7,cw,0,0),0xd9fd,outcome,code,flags,1,10)<<2)|tag

    def normal_fixture(a_exp,n,cw,sig=J+1,record_c1=False):
        a,b=(a_exp<<64)|sig,encode_normal(Fraction(n))
        pc,rc=cw>>8&3,cw>>10&3
        outcome,tag,flags,unsupported=scale_normal(a,b,cw>>3&3,rc,pc)
        assert not unsupported
        cc=cm=0
        if record_c1:
            exact=decode_extended(a)*power_two(n)
            _,_,bump=gradual_underflow(exact,pc,rc)
            cc,cm=int(bump)<<1,2
        code=2 if flags&~cw else 0
        return (pack(image(a,b,0,0,7,cw,0,0),0xd9fd,outcome,code,flags,1,10,cc,cm)<<2)|tag

    previous_cases=frames[:4]
    gradual_short=[ranged_fixture(-2,0x00ff)]
    directed_overflow=[ranged_fixture(32766,0x07ff)]
    adjusted_underflow=[ranged_fixture(-2,0x03ef)]
    zero_adjusted=[ranged_fixture(-24577,0x03ef,negative=True)]
    negative_adjusted=[ranged_fixture(-32768,0x03ef)]
    normal_u=[normal_fixture(1,-32768,0x03ef)]
    normal_o=[normal_fixture(32766,32767,0x03f7)]
    normal_o_reserved=[normal_fixture(24576,32767,0x03f7)]
    masked_carry=[normal_fixture(1,-1,0x00ff,sig=2*J-1)]
    masked_guard=[normal_fixture(1,-64,0x03df)]
    masked_directed_exact=[normal_fixture(1,-1,0x0bff,sig=J)]
    mutations={
        'previous-rtl':(baseline('29e7ff4'),previous_cases),
        'use-biased-exponent-zero':(
            {CORE:replaced(core,(("scale_a_denormal ? 15'd1 : operand_a[78:64]","operand_a[78:64]"),))},
            previous_cases),
        'write-with-D-unmasked':(
            {CORE:replaced(core,(('if(!saved_masks[1] && (scale_denormal_a_with_factor || scale_denormal_b_with_normal))begin',
                                  "if(1'b0)begin"),))},previous_cases),
        'range-unsupported':(baseline('8495cda'),gradual_short),
        'extreme-exponent-unsupported':(baseline('9afdb99'),zero_adjusted),
        'normal-extreme-unsupported':(baseline('42abf45'),normal_u),
        'previous-masked-normal':(baseline('14ef31b'),masked_carry),
        'normalize-masked-carry':(
            {SCALE:replaced(scale,(("result_data={operand_a[79],15'd0,rounded_gradual};",
                                    "result_data={operand_a[79],rounded_gradual[63] ? 15'd1 : 15'd0,rounded_gradual};"),))},
            masked_carry),
        'lose-mask-guard-at-64':(
            {SCALE:replaced(scale,(("gradual_distance>=67 ? 7'd67","gradual_distance>=64 ? 7'd67"),))},
            masked_guard),
        'set-U-in-directed-mode':(
            {SCALE:replaced(scale,(("(directed_rounding ? 6'd0 : 6'd16)","6'd16"),))},
            masked_directed_exact),
        'clear-overflow-sign-bit':(
            {SCALE:replaced(scale,(('operand_a[79] | wrapped_overflow[15]','operand_a[79]'),))},normal_o),
        'retag-all-ones-exponent':(
            {SCALE:replaced(scale,(("wrapped_overflow[14:0],operand_a[63:0]};result_tag=0;exceptions=8;",
                                    "wrapped_overflow[14:0],operand_a[63:0]};"
                                    "result_tag=wrapped_overflow[14:0]==15'h7fff ? 2'd2 : 2'd0;exceptions=8;"),))},
            normal_o_reserved),
        'early-normal-range-exception':(
            {CORE:replaced(core,(("rounding_c1_valid<=1;rounding_c1<=scale_gradual_increment;\n"
                                  "                                end\n"
                                  "                                completion_code<=|(scale_exceptions & ~saved_masks) ? 2'd2 : 2'd0;\n"
                                  "                                state<=WRITE_REQUEST;",
                                  "rounding_c1_valid<=1;rounding_c1<=scale_gradual_increment;\n"
                                  "                                end\n"
                                  "                                completion_code<=2;commit_payload<=0;state<=METADATA;"),))},normal_o),
        'clear-adjusted-sign-bit':(
            {SCALE:replaced(scale,(('operand_a[79] | wrapped_underflow[15]',
                                    'operand_a[79]'),))},negative_adjusted),
        'drop-original-sign-bit':(
            {SCALE:replaced(scale,(('operand_a[79] | wrapped_underflow[15]',
                                    'wrapped_underflow[15]'),))},zero_adjusted),
        'retag-zero-exponent':(
            {SCALE:replaced(scale,(("wrapped_underflow[14:0],operand_a[63:0]};result_tag=0;exceptions=16;",
                                    "wrapped_underflow[14:0],operand_a[63:0]};"
                                    "result_tag=wrapped_underflow==0 ? 2'd2 : 2'd0;exceptions=16;"),))},
            zero_adjusted),
        'force-gradual-pc64':(
            {SCALE:replaced(scale,((".precision_control(precision_control)",".precision_control(2'd3)"),))},
            gradual_short),
        'stale-gradual-precision':(
            {CORE:replaced(core,(("end else if(scale_begin || remainder_begin)begin\n"
                                  "                            saved_precision<=control_word[9:8];saved_rounding",
                                  "end else if(scale_begin || remainder_begin)begin\n"
                                  "                            saved_precision<=2'd3;saved_rounding"),))},gradual_short),
        'replace-overflow-significand':(
            {SCALE:replaced(scale,(("denormal_operand ? operand_a[63:0] : 64'hffffffffffffffff",
                                    "64'hffffffffffffffff"),))},directed_overflow),
        'early-range-exception':(
            {CORE:replaced(core,(("completion_exceptions<=scale_exceptions | 6'd2;\n"
                                  "                                completion_code<=|(scale_exceptions & ~saved_masks) ? 2'd2 : 2'd0;\n"
                                  "                                state<=WRITE_REQUEST;",
                                  "completion_exceptions<=scale_exceptions | 6'd2;\n"
                                  "                                completion_code<=2;commit_payload<=0;state<=METADATA;"),))},adjusted_underflow),
    }
    if args.round_c1:
        c1=[normal_fixture(1,-64,0x03df,record_c1=True)]
        mutations['discard-gradual-C1']=(
            {CORE:replaced(core,(('rounding_c1<=scale_gradual_increment','rounding_c1<=0'),))},c1)
        mutations['publish-early-gradual-C1']=(
            {CORE:replaced(core,(
                ('final_metadata && commit_payload && completion_code!=3',
                 '(final_metadata || (scale_kind && state==WRITE_REQUEST)) && commit_payload && completion_code!=3'),
                ('.neu_valid(numeric_begin || state==METADATA || state==POP_METADATA)',
                 '.neu_valid(numeric_begin || state==METADATA || state==POP_METADATA || rounding_c1_commit)'),
            ))},c1)
    probe=out/'negative.hex'
    for name,(modified,vectors) in mutations.items():
        probe.write_text(''.join(f'{v:0218x}\n' for v in vectors),encoding='ascii',newline='\n')
        selected=[]
        for path in rtl:
            if path in modified:
                dest=out/(name+'-'+Path(path).name)
                dest.write_text(modified[path],encoding='utf-8',newline='\n')
            else:
                dest=sources/path
            selected.append(dest)
        proc=run(name+'-compile',[*command,*selected,driver])
        assert not proc.returncode,proc.stderr.decode(errors='replace')
        proc=run(name,[vvp,compiled,'+vectors='+str(probe),'+count='+str(len(vectors))])
        assert proc.returncode and b'FATAL' in proc.stdout and b'timeout' not in proc.stdout,proc.stdout.decode(errors='replace')

    profiles,tools=simulate_profiles(args.iverilog_bin,out,rtl,pin_driver,pin_fixture,len(pins),'NaN C2',workers=2)
    assert source_hashes(files)==hashes
    report=dict(schema='palim8087-fscale-denormal-finite-rtl-v1',passed=True,native_capture=False,
                capture_sha256=digest(args.capture),range_capture_sha256=digest(args.range_capture) if args.range_capture else None,
                word_capture_sha256=digest(args.word_capture) if args.word_capture else None,
                normal_capture_sha256=digest(args.normal_capture) if args.normal_capture else None,
                masked_capture_sha256=digest(args.masked_capture) if args.masked_capture else None,
                experimental_round_c1=args.round_c1,
                sources_sha256=hashes,steps=steps,
                sequencer_vectors=len(frames),sequencer_checks=int(match[1]),new_counts=counts,
                detected_negative_controls=sorted(mutations),new_cancel_cases=8,pins=profiles,
                fixtures_sha256={'sequencer':digest(seq_fixture),'pins':digest(pin_fixture)},
                benches_sha256={'sequencer':digest(driver),'pins':digest(pin_driver)},tools_sha256=tools)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')


if __name__=='__main__':
    main()
