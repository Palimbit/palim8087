# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise bounded binary transcendental paths at instruction retirement."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_fyl2x_power_two import DUT, pack
from probe_binary_transcendentals import normal
from probe_f2xm1_neighborhood import ROOT, source_hashes
from probe_fpatan_underflow_boundary import expectation as fpatan_gradual
from probe_fpatan_pc53_fixed_quotient import fixed_word
from probe_fyl2xp1_masked_near_zero import near_zero as offset_near_zero
from probe_fyl2xp1_pc_underflow import NEAREST_SUM_LIMIT

from fpatan_exact_reduced_reference import evaluate as exact_ratio
from fpatan_pc53_correction_reference import qualified as corrected_ratio
from fpatan_pc53_band_reference import qualified as cubic_ratio
from fyl2xp1_zero_reference import evaluate as exact_zero
from fyl2x_general_overflow_reference import evaluate_with_general_overflow as evaluate
from fyl2x_near_power_reference import qualified as near_power
from fyl2x_near_power_ties_reference import boundary as near_power_tie
from log_zero_reference import evaluate as zero_log

TEST='sim/fyl2x_numeric_slice_tb.sv'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for option in ('iverilog-bin','verilator-bin','runtime-bin','capture','output'):
        parser.add_argument('--'+option,type=Path,required=True)
    parser.add_argument('--fresh',type=Path)
    parser.add_argument('--overflow-capture',type=Path)
    parser.add_argument('--general-overflow-capture',type=Path)
    parser.add_argument('--near-power-capture',type=Path)
    parser.add_argument('--near-power-ties-capture',type=Path)
    parser.add_argument('--fpatan-tiny',action='store_true')
    parser.add_argument('--fpatan-transition',type=Path)
    parser.add_argument('--fpatan-normalized',type=Path)
    parser.add_argument('--fpatan-underflow',type=Path)
    parser.add_argument('--fpatan-masked-zero',type=Path)
    parser.add_argument('--fpatan-gradual-boundary',type=Path)
    parser.add_argument('--fpatan-exact-reduced',type=Path)
    parser.add_argument('--fpatan-pc53-fixed',type=Path)
    parser.add_argument('--fpatan-residue',type=Path)
    parser.add_argument('--fpatan-cubic',type=Path)
    parser.add_argument('--log-zero',action='store_true')
    parser.add_argument('--zero-argument',type=Path)
    parser.add_argument('--offset-near-zero',type=Path)
    args=parser.parse_args()
    if sum((args.fpatan_tiny,args.log_zero,bool(args.fresh)))!=1:
        parser.error('specify --fpatan-tiny, --log-zero or the FYL2X --fresh capture')
    if (args.fpatan_residue or args.fpatan_cubic) and not args.fpatan_pc53_fixed:
        parser.error('FPATAN corrections require --fpatan-pc53-fixed')
    if any((args.fpatan_transition,args.fpatan_normalized,args.fpatan_underflow,
            args.fpatan_exact_reduced,args.fpatan_masked_zero,args.fpatan_gradual_boundary,
            args.fpatan_pc53_fixed)) and not args.fpatan_tiny:
        parser.error('boundary captures require --fpatan-tiny')
    if (args.overflow_capture or args.general_overflow_capture or args.near_power_capture
            or args.near_power_ties_capture) and not args.fresh:
        parser.error('overflow capture requires --fresh')
    if (args.zero_argument or args.offset_near_zero) and not args.log_zero:
        parser.error('zero argument capture requires --log-zero')
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output under build required')
    out.mkdir(parents=True)
    main_capture=json.loads(args.capture.read_bytes())
    assert source_hashes(main_capture['sources_sha256'])==main_capture['sources_sha256']
    cases=[]
    fixed_controls=[]
    if args.fpatan_tiny:
        scoped=[r for r in main_capture['results'] if r['k']<=-64]
        assert len(scoped)==2844 and not main_capture['native_capture']
        if args.fpatan_transition:
            transition=json.loads(args.fpatan_transition.read_bytes())
            assert transition['passed'] and not transition['native_capture']
            assert source_hashes(transition['sources_sha256'])==transition['sources_sha256']
            scoped += [r for r in transition['results'] if 34<=r['gap']<=63]
        normalized=None
        if args.fpatan_normalized:
            normalized=json.loads(args.fpatan_normalized.read_bytes())
            assert normalized['passed'] and not normalized['native_capture']
            assert source_hashes(normalized['sources_sha256'])==normalized['sources_sha256']
            scoped=[r for r in normalized['results'] if r['family']!='nonadmitted-witness']+scoped
        for i,row in enumerate(scoped):
            observed=int(row['result'],16)
            assert row['result']==row['expected'] and int(row['sw'],16)&0x383f==0x3820 and row['tag']=='3FFF'
            cw=int(row['control'],16)
            # Rotate PM/IEM independently of the RC from the capture.
            cw=(cw&~0xa0)|(0x20 if ((i//4)&1)==0 else 0)|(0x80 if ((i//4)&2)==0 else 0)
            cases.append((int(row['x'],16),int(row['y'],16),cw,observed,0,32,0,(i//4+i)%8))
        if normalized:
            for row in normalized['results']:
                if row['family']=='nonadmitted-witness':
                    assert row['expected']!=row['result']
                    for top in range(8):
                        cases.append((int(row['x'],16),int(row['y'],16),int(row['control'],16),0,3,0,1,top))
        for underflow_path in filter(None,(args.fpatan_underflow,args.fpatan_masked_zero,args.fpatan_gradual_boundary)):
            underflow=json.loads(underflow_path.read_bytes())
            assert underflow['passed'] and not underflow['native_capture']
            assert source_hashes(underflow['sources_sha256'])==underflow['sources_sha256']
            for i,row in enumerate(underflow['results']):
                if not row['underflow']:
                    continue
                cw=int(row['control'],16) ^ (0x20 if (i//4)&1 else 0) ^ (0x80 if (i//4)&2 else 0)
                x,y=int(row['x'],16),int(row['y'],16)
                if cw&16:
                    fraction=(1 << 64)-1
                    result,observed_tag,flags=fpatan_gradual(x&fraction,y&fraction,row['gap'],(cw>>10)&3)
                    tag=1 if result==0 else 2
                else:
                    result,observed_tag,flags,tag=int(row['expected'],16),'3FFF',48,0
                assert int(row['result'],16)==result and row['tag']==observed_tag
                assert int(row['sw'],16)&63==flags
                cases.append((x,y,cw,result,tag,flags,0,i%8))
        if args.fpatan_exact_reduced:
            reduced=json.loads(args.fpatan_exact_reduced.read_bytes())
            assert reduced['passed'] and not reduced['native_capture']
            assert source_hashes(reduced['sources_sha256'])==reduced['sources_sha256']
            rejected_by_mode={}
            for i,row in enumerate(reduced['results']):
                x,y=int(row['x'],16),int(row['y'],16)
                pc,rc,gap=row['pc'],row['rc'],row['gap']
                if args.fpatan_pc53_fixed and pc==2 and 31<=gap<=63:
                    mask=(1 << 64)-1
                    value=fixed_word(x&mask,y&mask,gap)
                    assert int(row['result'],16)==value and row['tag']=='3FFF'
                    cw=int(row['control'],16) ^ (0x20 if (i//4)&1 else 0) ^ (0x80 if (i//4)&2 else 0)
                    cases.append((x,y,cw,value,0,32,0,(i//4+i)%8))
                    continue
                value=exact_ratio(x,y,pc,rc)
                assert row['exact']==(f'{value:020X}' if value is not None else None)
                if value is None:
                    key=pc,rc,gap
                    observed_disagreement=row['result']!=row['selected']
                    reject_key=key,observed_disagreement
                    current=rejected_by_mode.get(reject_key,0)
                    if current==6:
                        continue
                    rejected_by_mode[reject_key]=current+1
                else:
                    assert row['result']==row['exact'] and row['tag']=='3FFF'
                    assert int(row['sw'],16)&0x383f==0x3820
                cw=int(row['control'],16) ^ (0x20 if (i//4)&1 else 0) ^ (0x80 if (i//4)&2 else 0)
                cases.append((x,y,cw,value or 0,3 if value is None else 0,
                              0 if value is None else 32,int(value is None),(i//4+i)%8))
            for pc in (0,2):
                for rc in range(4):
                    for top in range(8):
                        cw=0xff|pc<<8|rc<<10
                        cases.append((normal(0,1),normal(-16382,0),cw,0,3,0,1,top))
                        cases.append((normal(1,0),normal(-16382,0),cw,0,3,0,1,top))
        if args.fpatan_pc53_fixed:
            capture=json.loads(args.fpatan_pc53_fixed.read_bytes())
            assert not capture['native_capture'] and capture['full_range']
            assert source_hashes(capture['sources_sha256'])==capture['sources_sha256']
            mask=(1 << 64)-1
            gaps=set()
            for i,row in enumerate(capture['results']):
                x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
                gap=row['gap']
                assert row['pc']==2
                if 31<=gap<=63:
                    result=fixed_word(x&mask,y&mask,gap)
                    assert row['agrees'] and int(row['result'],16)==result and row['tag']=='3FFF'
                    cw^=(0x20 if (i//4)&1 else 0)|(0x80 if (i//4)&2 else 0)
                    cases.append((x,y,cw,result,0,32,0,i%8))
                    if gap not in gaps:
                        fixed_controls.append((0,x,y,cw,0,3,0,1,i%8))
                    gaps.add(gap)
                elif gap==30:
                    value=corrected_ratio(x,y)
                    if value is not None:
                        assert int(row['result'],16)==value and row['tag']=='3FFF'
                    cases.append((x,y,cw,value or 0,0 if value is not None else 3,
                                  32 if value is not None else 0,int(value is None),i%8))
                elif exact_ratio(x,y,2,(cw>>10)&3) is None:
                    cases.append((x,y,cw,0,3,0,1,i%8))
            assert gaps==set(range(31,64))
        if args.fpatan_residue:
            capture=json.loads(args.fpatan_residue.read_bytes())
            assert not capture['native_capture'] and capture['schema']=='palim8087-fpatan-pc53-residue-holdout-v1'
            assert source_hashes(capture['sources_sha256'])==capture['sources_sha256']
            for i,row in enumerate(capture['results']):
                x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
                value=corrected_ratio(x,y)
                measured=row['observations']['1.3']
                assert value is not None and measured['agrees'] and int(measured['result'],16)==value
                assert measured['tag']=='3FFF' and int(measured['sw'],16)&0x383f==0x3820
                cw^=(0x20 if i&1 else 0)|(0x80 if i&2 else 0)
                cases.append((x,y,cw,value,0,32,0,i%8))
                if i==0:
                    fixed_controls.append((0,x,y,cw,0,3,0,1,i%8))
            for top in range(8):
                cases.append((normal(0,0),normal(-23,0),0x2ff,0,3,0,1,top))
        if args.fpatan_cubic:
            capture=json.loads(args.fpatan_cubic.read_bytes())
            assert not capture['native_capture'] and capture['schema'] in (
                'palim8087-fpatan-24-25-holdout-v1','palim8087-fpatan-cubic-holdout-v1')
            assert source_hashes(capture['sources_sha256'])==capture['sources_sha256']
            disabled=set()
            for i,row in enumerate(capture['results']):
                x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
                value=cubic_ratio(x,y)
                observed=row['observations']['1.3']
                assert value is not None and int(observed['result'],16)==value
                assert observed['tag']=='3FFF' and int(observed['sw'],16)&0x383f==0x3820
                if row['gap'] not in disabled:
                    disabled.add(row['gap'])
                    fixed_controls.append((0,x,y,cw,0,3,0,1,i%8))
                cw^=(0x20 if i&1 else 0)|(0x80 if i&2 else 0)
                cases.append((x,y,cw,value,0,32,0,i%8))
            assert disabled=={24,25}
        # gap, sign, order, PC and normal-range boundaries.
        for x,y,pc in ((normal(0,0),normal(-33,0),3),
                       (normal(0,0,1),normal(-64,0),3),
                       (normal(0,0),normal(-64,0,1),3),
                       (normal(-65,0),normal(0,0),3),
                       (normal(0,0),normal(-64,0),1),
                       (normal(100,0),normal(-16382,0),2)):
            for top in range(8):
                cases.append((x,y,0xff|(pc<<8),0,3,0,1,top))
    elif args.log_zero:
        assert main_capture['passed'] and not main_capture['native_capture']
        if args.offset_near_zero:
            tiny=json.loads(args.offset_near_zero.read_bytes())
            assert tiny['passed'] and not tiny['native_capture']
            assert source_hashes(tiny['sources_sha256'])==tiny['sources_sha256']
            for i,row in enumerate(tiny['results']):
                x,y=int(row['x'],16),int(row['y'],16)
                cw=int(row['control'],16)
                value,tag,flags=offset_near_zero((x^y)>>79,(cw>>8)&3,(cw>>10)&3)
                assert value==int(row['result'],16) and int(row['tag'],16)==0x3fff|(tag<<14)
                assert flags==int(row['sw'],16)&63
                cw^=(0x20 if i%2 else 0)|(0x80 if i%4>=2 else 0)
                cases.append((1,x,y,cw,value,tag,flags,0,i%8))
            for pc,nearest in NEAREST_SUM_LIMIT.items():
                for rc in range(4):
                    x_exp=nearest+int(rc!=0)+16382
                    y=normal(-16382,0)
                    cw=0xff|pc<<8|rc<<10
                    for top in range(8):
                        # UM=0 needs a wrapped result. The other input
                        # exceeds the conservative limit by one exponent.
                        cases.append((1,normal(x_exp,0),y,cw&~16,0,3,0,1,top))
                        cases.append((1,normal(x_exp+1,0),y,cw,0,3,0,1,top))
        for i,row in enumerate(main_capture['results']):
            x,y=int(row['x'],16),int(row['y'],16)
            cw=int(row['control'],16)
            result,flags=zero_log(row['operation'],x,y,cw>>8&3)
            assert f'{result:020X}'==row['result'] and flags==int(row['sw'],16)&63
            cw^=(0x20 if (i//4)&1 else 0)|(0x80 if (i//4)&2 else 0)
            cases.append((int(row['operation']=='fyl2xp1'),x,y,cw,result,1,flags,0,(i//4+i)%8))
        if args.zero_argument:
            capture=json.loads(args.zero_argument.read_bytes())
            assert capture['passed'] and not capture['native_capture']
            assert source_hashes(capture['sources_sha256'])==capture['sources_sha256']
            for i,row in enumerate(capture['results']):
                x,y=int(row['x'],16),int(row['y'],16)
                cw=int(row['control'],16)
                result=exact_zero(x,y,(cw>>8)&3)
                assert result==int(row['result'],16) and int(row['sw'],16)&63==0
                cases.append((1,x,y,cw,result,1,0,0,(i+(i//17))%8))
        else:
            cases.append((1,1<<79,normal(0,0),0x3ff,1<<79,1,0,0,0))
        for one_plus,x,y,pc in ((1,0x3ffd95f619980c4336f8,0,3),
                                 (1,0xbffd95f619980c4336f8,0,3),
                                 (1,0,0,1),(1,normal(-16,0),normal(1,0),3),
                                 (0,normal(1,0,1),0,3),(0,normal(1,0),0,1),
                                 (0,normal(1,0),normal(1,0),3)):
            for top in range(8):
                cases.append((one_plus,x,y,0xff|(pc<<8),0,3,0,1,top))
    else:
        assert main_capture['passed']
        observed=[row for row in main_capture['results'] if row['group']=='power-of-two']
        observed.extend(json.loads(args.fresh.read_bytes()))
        assert len(observed)==1120
        for i,row in enumerate(observed):
            x,y=int(row['x'],16),int(row['y'],16)
            cw=int(row['control'],16)
            pc,rc=(cw>>8)&3,(cw>>10)&3
            result,tag,flags,error=evaluate(x,y,pc,rc)
            assert not error and f'{result:020X}'==row['result']
            cw^=(0x20 if i%2 else 0)|(0x80 if i%4>=2 else 0)
            cases.append((x,y,cw,result,tag,flags,error,i%8))
        for overflow_path in filter(None,(args.overflow_capture,args.general_overflow_capture)):
            overflow_capture=json.loads(overflow_path.read_bytes())
            assert overflow_capture['passed'] and not overflow_capture['native_capture']
            assert source_hashes(overflow_capture['sources_sha256'])==overflow_capture['sources_sha256']
            for i,row in enumerate(overflow_capture['results']):
                x,y=int(row['x'],16),int(row['y'],16)
                cw=int(row['control'],16)
                result,tag,flags,error=evaluate(x,y,(cw>>8)&3,(cw>>10)&3,bool(cw&8))
                assert not error and f'{result:020X}'==row['result'],row
                assert int(row['sw'],16)&0x383f==0x3800|flags
                assert int(row['tag'],16)==0x3fff|(tag<<14)
                cw^=(0x20 if i%2 else 0)|(0x80 if i%4>=2 else 0)
                cases.append((x,y,cw,result,tag,flags,error,i%8))
        if args.near_power_capture:
            captured=json.loads(args.near_power_capture.read_bytes())
            assert captured['passed'] and not captured['native_capture']
            assert source_hashes(captured['sources_sha256'])==captured['sources_sha256']
            for i,row in enumerate(captured['results']):
                x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
                word=near_power(x,y,row['rc'])
                assert row['qualified']==(word is not None)
                tie=near_power_tie(x,y,row['rc'])
                if tie is not None:
                    assert word is None
                    word=tie['word']
                if word is not None:
                    assert int(row['result'],16)==word and int(row['sw'],16)&63==32
                cw^=(0x28 if i%2 else 0)|(0x80 if i%4>=2 else 0)
                cases.append((x,y,cw,word or 0,3 if word is None else 0,
                              0 if word is None else 32,int(word is None),i%8))
        if args.near_power_ties_capture:
            captured=json.loads(args.near_power_ties_capture.read_bytes())
            assert captured['passed'] and not captured['native_capture']
            assert source_hashes(captured['sources_sha256'])==captured['sources_sha256']
            for i,row in enumerate(captured['results']):
                x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
                tie=near_power_tie(x,y,row['rc'])
                assert tie is not None and row['agrees'] and int(row['result'],16)==tie['word']
                assert int(row['tag'],16)==0x3fff and int(row['sw'],16)&0x383f==0x3820
                cw^=(0x28 if i%2 else 0)|(0x80 if i%4>=2 else 0)
                cases.append((x,y,cw,tie['word'],0,32,0,i%8))
        if args.near_power_capture:
            positive_y=normal(0,1 << 9)
            for x,y,cw in ((normal(31,1),positive_y,0x2ff),
                           (normal(32,9),positive_y,0x2ff),
                           (normal(32,1),positive_y,0x0ff),
                           (normal(32,1),normal(16383,0),0x2f7),
                           # The uncorrected magnitude is 2^16384. This is a
                           # separate range case even when the lower result fits.
                           (normal(31,(1<<63)-1),normal(16379,0),0xeff),
                           (normal(31,(1<<63)-1),normal(16379,0),0xef7)):
                for top in range(8):
                    cases.append((x,y,cw,0,3,0,1,top))
        # Valid floating operands outside the bounded experimental instruction.
        for x,y,pc in ((normal(1,1),normal(0,0),3),
                       (normal(2,0,1),normal(2,0),3),
                       (normal(2,0),normal(2,0),1),
                       (normal(1,1),normal(16383,0),3)):
            result,tag,flags,error=evaluate(x,y,pc,0)
            assert error
            for top in range(8):
                cases.append((x,y,0xff|(pc<<8),result,tag,flags,error,top))
    if args.general_overflow_capture:
        cases.extend((normal(4,1),normal(16383,0),0x3f7,0,3,0,1,top) for top in range(8))
    if not args.log_zero:
        cases=[(0,*case) for case in cases]
    fixture=out/'vectors.hex'
    fixture.write_text(''.join(f'{pack(zip(row,(1,80,80,16,80,2,6,1,3))):068x}\n' for row in cases),
                       encoding='ascii',newline='\n')

    disabled_fixture=fixture
    if args.log_zero:
        exact_case=next(row for row in cases if row[0] and (row[1]&((1<<79)-1))==0 and not row[7])
        disabled_fixture=out/'vectors-disabled.hex'
        vectors=[*cases[:47],exact_case]
        disabled_fixture.write_text(''.join(f'{pack(zip(row,(1,80,80,16,80,2,6,1,3))):068x}\n'
                                             for row in vectors),encoding='ascii',newline='\n')

    files=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]+[DUT]
    paths=files+[TEST,'tools/check_fyl2x_slice.py','tools/check_fyl2x_power_two.py',
                 'verification/fyl2x_power_two_reference.py','verification/fyl2x_general_overflow_reference.py',
                 'verification/log_zero_reference.py','verification/fyl2x_near_power_reference.py',
                 'verification/fyl2x_near_power_ties_reference.py',
                 'verification/fyl2xp1_zero_reference.py','verification/fpatan_exact_reduced_reference.py',
                 'verification/fpatan_pc53_correction_reference.py','verification/fpatan_pc53_band_reference.py',
                 'verification/fpatan_pc53_residue_reference.py',
                 'tools/probe_fpatan_underflow_boundary.py','tools/probe_fyl2xp1_masked_near_zero.py',
                 'tools/probe_fyl2xp1_pc_underflow.py','tools/probe_fpatan_pc53_fixed_quotient.py',
                 'tools/build_storage.py']
    hashes=source_hashes(paths)
    source=out/'source'
    for rel in paths:
        target=source/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/rel).read_bytes().replace(b'\r\n',b'\n'))
        assert digest(target)==hashes[rel]
    ext='.exe' if os.name=='nt' else ''
    iv=args.iverilog_bin.resolve()/('iverilog'+ext)
    lint=args.verilator_bin.resolve()/('verilator_bin'+ext)
    runtime=iv.with_name('vvp'+ext)
    env=dict(os.environ)
    env['PATH']=os.pathsep.join([str(args.runtime_bin.resolve()),str(iv.parent),env.get('PATH','')])
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    steps={}
    def run(label, command):
        completed=subprocess.run(command,capture_output=True,env=env,timeout=300)
        log=out/(label+'.log')
        log.write_bytes(completed.stdout+completed.stderr)
        steps[label]=dict(exit_code=completed.returncode,log_sha256=digest(log),command=list(map(str,command)))
        assert completed.returncode==0,log
        return completed.stdout

    rtl=[source/rel for rel in files]
    profile=('FPATAN_TINY' if args.fpatan_tiny else
             'LOG_ZERO_MULTIPLIER' if args.log_zero else 'FYL2X_POWER_TWO')
    run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_numeric_slice',
                f"-GEXPERIMENTAL_{profile}=1'b1",*rtl])
    checked={}
    if args.fpatan_pc53_fixed:
        run('fixed-lint',[lint,'--lint-only','-Wall','--top-module','palim8087_numeric_slice',
                          "-GEXPERIMENTAL_FPATAN_TINY=1'b1","-GEXPERIMENTAL_FPATAN_PC53_FIXED=1'b1",*rtl])
        fixture_off=out/'fixed-disabled.hex'
        fixture_off.write_text(''.join(f'{pack(zip(row,(1,80,80,16,80,2,6,1,3))):068x}\n'
                                       for row in fixed_controls),encoding='ascii',newline='\n')
        image=out/'fixed-disabled.vvp'
        run('fixed-disabled-compile',[iv,'-g2012','-s','fyl2x_numeric_slice_tb',
                                     '-Pfyl2x_numeric_slice_tb.FPATAN=1','-o',image,*rtl,source/TEST])
        log=run('fixed-disabled-simulate',[runtime,image,'+vectors='+str(fixture_off),
                                           '+count='+str(len(fixed_controls))])
        match=re.search(rb'PASS binary transcendental slice: (\d+) checks, (\d+) vectors',log)
        assert match and int(match[2])==len(fixed_controls)
        checked['fixed-disabled']=dict(checks=int(match[1]),vectors=len(fixed_controls))
    for enabled in (0,1):
        name=f'profile-{enabled}'
        image=out/(name+'.vvp')
        limit=len(cases) if enabled else 48
        run(name+'-compile',[iv,'-g2012','-s','fyl2x_numeric_slice_tb',
                            f'-Pfyl2x_numeric_slice_tb.ENABLED={enabled}', f'-Pfyl2x_numeric_slice_tb.FPATAN={int(args.fpatan_tiny)}',
                            f'-Pfyl2x_numeric_slice_tb.LOG_ZERO={int(args.log_zero)}',
                            f'-Pfyl2x_numeric_slice_tb.FPATAN_PC53_FIXED={int(bool(args.fpatan_pc53_fixed))}',
                            '-o',image,*rtl,source/TEST])
        active_fixture=fixture if enabled else disabled_fixture
        log=run(name+'-simulate',[runtime,image,'+vectors='+str(active_fixture),'+count='+str(limit)])
        match=re.search(rb'PASS binary transcendental slice: (\d+) checks, (\d+) vectors',log)
        assert match and int(match[2])==limit
        checked[name]=dict(checks=int(match[1]),vectors=limit)
    assert source_hashes(hashes)==hashes
    report=dict(schema=f'palim8087-{profile.lower().replace('_','-')}-sequencer-v1',passed=True,sources_sha256=hashes,
                capture_sha256=digest(args.capture),fresh_sha256=digest(args.fresh) if args.fresh else None,
                fpatan_transition_sha256=digest(args.fpatan_transition) if args.fpatan_transition else None,
                fpatan_normalized_sha256=digest(args.fpatan_normalized) if args.fpatan_normalized else None,
                fpatan_underflow_sha256=digest(args.fpatan_underflow) if args.fpatan_underflow else None,
                fpatan_masked_zero_sha256=digest(args.fpatan_masked_zero) if args.fpatan_masked_zero else None,
                fpatan_exact_reduced_sha256=digest(args.fpatan_exact_reduced) if args.fpatan_exact_reduced else None,
                fpatan_pc53_fixed_sha256=digest(args.fpatan_pc53_fixed) if args.fpatan_pc53_fixed else None,
                fpatan_residue_sha256=digest(args.fpatan_residue) if args.fpatan_residue else None,
                fpatan_cubic_sha256=digest(args.fpatan_cubic) if args.fpatan_cubic else None,
                zero_argument_sha256=digest(args.zero_argument) if args.zero_argument else None,
                offset_near_zero_sha256=digest(args.offset_near_zero) if args.offset_near_zero else None,
                overflow_capture_sha256=digest(args.overflow_capture) if args.overflow_capture else None,
                fpatan_gradual_boundary_sha256=digest(args.fpatan_gradual_boundary) if args.fpatan_gradual_boundary else None,
                general_overflow_capture_sha256=digest(args.general_overflow_capture) if args.general_overflow_capture else None,
                near_power_capture_sha256=digest(args.near_power_capture) if args.near_power_capture else None,
                near_power_ties_capture_sha256=digest(args.near_power_ties_capture) if args.near_power_ties_capture else None,
                fixture_sha256=digest(fixture),disabled_fixture_sha256=digest(disabled_fixture),
                checks=checked,steps=steps,native_capture=False,
                default_enabled=False,native_exception_timing=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(checked))


if __name__ == '__main__':
    main()
