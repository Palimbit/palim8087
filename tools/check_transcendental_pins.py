# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay captured FPTAN and bounded FYL2X at the ESC and pin boundary."""
import argparse
import json
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_f2xm1_pins import BENCH, EXPERIMENTAL, RTL_DIR, SIGNALS, digest, simulate_profiles
from check_fyl2x_power_two import DUT, pack
from check_fptan_software_profile_rtl import load_boundary_capture
from probe_f2xm1_neighborhood import ROOT, source_hashes
from probe_binary_transcendentals import normal
from context_reference import pack_environment
from fpatan_exact_reduced_reference import evaluate as exact_ratio
from fpatan_pc53_correction_reference import qualified as corrected_ratio
from fpatan_pc53_band_reference import qualified as cubic_ratio
from fyl2xp1_zero_reference import evaluate as exact_zero
from fyl2x_power_two_reference import evaluate as power_two
from fyl2x_near_power_ties_reference import boundary as near_power_tie

TANGENT_SOURCE = 'rtl/experimental/palim8087_fptan_software_profile.sv'
TANGENT_CAPTURE = 'evidence/fptan-precision-observations.json'
TANGENT_ZERO = 'evidence/fptan-zero-observations.json'
CASES = 'sim/pin_transcendental_cases.svh'


def tag_write(tags, slot, tag):
    return (tags & ~(3 << (2 * slot))) | (tag << (2 * slot))


def decoded_rows(path):
    return json.loads(path.read_bytes())['results']


def fixtures(capture, atan_capture, atan_transition, atan_normalized, atan_underflow, atan_exact_reduced,
             log_zero_capture, zero_argument_capture, overflow_capture, atan_masked_zero,
             atan_gradual_boundary, general_overflow, offset_near_zero, atan_pc53_fixed,
             fyl_near_power, fyl_near_power_ties, atan_residue, atan_cubic, destination,
             fptan_boundary=None):
    rng = Random(0x8087_F1F2)
    rows = []
    if capture:
        log_rows = [r for r in decoded_rows(capture) if r['group']=='power-of-two']
        tan_rows = decoded_rows(ROOT/TANGENT_CAPTURE)
        negative_zero = [r for r in decoded_rows(ROOT/TANGENT_ZERO) if r['angle']=='80000000000000000000']
        for pc in (0, 2, 3):
            for rc in range(4):
                options = [r for r in log_rows if (int(r['control'], 16)>>8)&15 == pc+4*rc]
                rows.extend((0xd9f1, r) for r in rng.sample(options, 3))
                matching = [r for r in tan_rows if r['pc']==pc and r['rc']==rc]
                zero = next(r for r in matching if int(r['angle'],16)==0)
                neg = next(r for r in negative_zero if r['pc']==pc and r['rc']==rc)
                ordinary = [r for r in matching if int(r['angle'],16)]
                rows.extend((0xd9f2, r) for r in (zero, neg, *rng.sample(ordinary, 2)))
    if fptan_boundary:
        groups = {}
        for row in load_boundary_capture(fptan_boundary):
            angle, cw = int(row['angle'], 16), int(row['cw'], 16)
            k = 16383 - (angle >> 64)
            if row['family']=='scale' and k not in (16, 17, 62, 63, 64, 65):
                continue
            groups.setdefault((row['family'], k, cw), []).append(row)
        for group in groups.values():
            # Check both ends of each frozen neighborhood with its observed CW.
            for row in (group[0], group[-1]) if len(group)>1 else group:
                rows.append((0xd9f2, dict(row, use_observed_control=True)))
    if atan_capture:
        atan_rows=[r for r in decoded_rows(atan_capture) if r['k']<=-64]
        for rc in range(4):
            for kind in ('random','dyadic','near-unit'):
                matching=[r for r in atan_rows if (int(r['control'],16)>>10)&3==rc and r['group']==kind]
                sample=rng.sample(matching,3)
                assert all(r['result']==r['expected'] for r in sample)
                rows.extend((0xd9f3,r) for r in sample)
    if atan_transition:
        candidates=[r for r in decoded_rows(atan_transition) if 34<=r['gap']<=63]
        for rc in range(4):
            for kind in ('random','dyadic','midpoint-neighbor'):
                selection=[r for r in candidates if r['rc']==rc and r['family']==kind]
                sample=rng.sample(selection,3)
                assert all(r['result']==r['expected'] for r in sample)
                rows.extend((0xd9f3,r) for r in sample)
    if atan_normalized:
        entries=decoded_rows(atan_normalized)
        for rc in range(4):
            for family in ('near-equal-significands','quotient-midpoint','random'):
                pool=[r for r in entries if r['family']==family and r['rc']==rc]
                chosen=rng.sample(pool,2)
                assert all(r['result']==r['expected'] for r in chosen)
                rows.extend((0xd9f3,r) for r in chosen)
    if atan_underflow:
        entries=[r for r in decoded_rows(atan_underflow) if r['underflow'] and r['expected']==r['result']]
        for rc in range(4):
            for low,high in ((16382,16383),(16384,16449),(20000,32764)):
                subset=[r for r in entries if r['rc']==rc and not r['um'] and low<=r['gap']<=high]
                rows.append((0xd9f3,rng.choice(subset)))
            subnormal=[r for r in entries if r['rc']==rc and r['um'] and r['tag']=='BFFF']
            rows.extend((0xd9f3,row) for row in rng.sample(subnormal,3))
    if atan_exact_reduced:
        entries=decoded_rows(atan_exact_reduced)
        for pc,rc,gap in product((0,2),range(4),(64,65,16381,16382)):
            group=[r for r in entries if (r['pc'],r['rc'],r['gap'])==(pc,rc,gap)]
            good=rng.choice([r for r in group if r['exact'] is not None])
            assert good['result']==good['exact']
            assert int(good['result'],16)==exact_ratio(int(good['x'],16),int(good['y'],16),pc,rc)
            bad=rng.choice([r for r in group if r['exact'] is None and r['result']!=r['selected']])
            assert exact_ratio(int(bad['x'],16),int(bad['y'],16),pc,rc) is None
            rows.append((0xd9f3,good))
            rows.append((0xd9f3,dict(bad,result=bad['x'],sw='0000',rejected=True)))
    if log_zero_capture:
        entries=decoded_rows(log_zero_capture)
        for pc in (0,2,3):
            for rc in range(4):
                for op,opcode in (('fyl2x',0xd9f1),('fyl2xp1',0xd9f9)):
                    candidates=[r for r in entries if r['operation']==op and (int(r['control'],16)>>8)&15==pc+4*rc]
                    rows.extend((opcode,row) for row in rng.sample(candidates,2))
    if zero_argument_capture:
        entries=decoded_rows(zero_argument_capture)
        for pc,rc,zero_y,sx,sy in product((0,2,3),range(4),(False,True),(0,1),(0,1)):
            group=[r for r in entries if (r['pc'],r['rc'],r['zero_y'],int(r['x'][0],16)>>3,
                   int(r['y'][0],16)>>3)==(pc,rc,zero_y,sx,sy)]
            row=rng.choice(group)
            assert int(row['result'],16)==exact_zero(int(row['x'],16),int(row['y'],16),pc)
            rows.append((0xd9f9,row))
        for pc in (0,2,3):
            for first,second,first_tag,second_tag in (
                    (0,0,0,1), (0x3fff8000000000000000,0,1,1),
                    (0,0x3fff8000000000000000,1,1), (0x01000000000000000000,0,1,1)):
                rows.append((0xd9f9,dict(x=f'{first:020X}',y=f'{second:020X}',result=f'{first:020X}',
                             control=f'{0xff|pc<<8:04X}',sw='0000',source_tags=(first_tag,second_tag),rejected=True)))
    if overflow_capture:
        entries=decoded_rows(overflow_capture)
        for pc,rc,om,negative in product((0,2,3),range(4),(False,True),(False,True)):
            controls=[r for r in entries if (int(r['control'],16) & 0xf08)==(pc<<8 | rc<<10 | int(om)<<3)
                      and bool(int(r['result'],16)>>79)==negative]
            for region in ('exact-range', 'rounding-carry' if (pc+rc+negative)%2 else 'finite'):
                pool=[r for r in controls if r['region']==region]
                if not pool or (region!='exact-range' and negative):
                    continue
                row=rng.choice(pool)
                x,y=int(row['x'],16),int(row['y'],16)
                result,tag,flags,rejected=power_two(x,y,pc,rc,om)
                assert not rejected and int(row['result'],16)==result
                assert int(row['tag'],16)==0x3fff|(tag<<14) and int(row['sw'],16)&63==flags
                rows.append((0xd9f1,dict(row,overflow_mask=om,result_tag=tag)))
    if atan_masked_zero:
        entries=decoded_rows(atan_masked_zero)
        groups={}
        for row in entries:
            if row['scope']=='zero':
                groups.setdefault((row['rc'],row['gap']),[]).append(row)
        for group in groups.values():
            row=rng.choice(group)
            assert int(row['result'],16)==0 and int(row['sw'],16)&63==32 and row['tag']=='7FFF'
            rows.append((0xd9f3,dict(row,result_tag=1)))
        row=rng.choice([r for r in entries if r['scope']=='half'])
        rows.append((0xd9f3,row))
    if atan_gradual_boundary:
        entries=decoded_rows(atan_gradual_boundary)
        for family,rc in product(('exact-tie','pseudo-denormal','tie-neighbor'),range(4)):
            group=[r for r in entries if (r['family'],r['rc'])==(family,rc) and int(r['result'],16)]
            if group:
                rows.extend((0xd9f3,row) for row in rng.sample(group,min(3,len(group))))
    if general_overflow:
        entries=decoded_rows(general_overflow)
        for pc,rc,negative in product((0,2,3),range(4),(False,True)):
            group=[r for r in entries if int(r['control'],16)&0xf00==(pc<<8 | rc<<10)
                   and bool(int(r['result'],16)>>79)==negative]
            row=rng.choice(group)
            tag=2 if row['tag']=='BFFF' else 0
            rows.append((0xd9f1,dict(row,overflow_mask=True,result_tag=tag)))
    if offset_near_zero:
        entries=decoded_rows(offset_near_zero)
        for pc,rc,negative in product((0,2,3),range(4),(False,True)):
            group=[r for r in entries if (r['pc'],r['rc'])==(pc,rc)
                   and bool(int(r['result'],16)>>79)==negative]
            row=rng.choice(group)
            rows.append((0xd9f9,dict(row,result_tag=int(row['tag'],16)>>14,um=True)))
    if atan_pc53_fixed:
        entries=decoded_rows(atan_pc53_fixed)
        groups={}
        for row in entries:
            if 31<=row['gap']<=63:
                assert row['agrees'] and row['result']==row['expected'] and row['tag']=='3FFF'
                groups.setdefault((row['gap'],row['rc']),[]).append(row)
        assert len(groups)==33*4
        rows.extend((0xd9f3,rng.choice(group)) for group in groups.values())
        row=next(r for r in entries if r['gap']==64 and
                 exact_ratio(int(r['x'],16),int(r['y'],16),2,r['rc']) is None)
        rows.append((0xd9f3,dict(row,result=row['x'],sw='0000',rejected=True)))
        for row in [r for r in entries if r['gap']==30 and not r['agrees']][:4]:
            value=corrected_ratio(int(row['x'],16),int(row['y'],16))
            assert value is not None and value==int(row['result'],16)
            rows.append((0xd9f3,row))
    if atan_residue:
        groups={}
        for row in decoded_rows(atan_residue):
            value=corrected_ratio(int(row['x'],16),int(row['y'],16))
            observed=row['observations']['1.3']
            assert value is not None and observed['agrees'] and int(observed['result'],16)==value
            groups.setdefault((row['gap'],row['rc'],row['borrow'],row['active'],row['family']),[]).append(row)
        rows.extend((0xd9f3,dict(row,**row['observations']['1.3']))
                    for group in groups.values() for row in [rng.choice(group)])
        x,y=normal(0,0),normal(-23,0)
        rows.append((0xd9f3,dict(x=f'{x:020X}',y=f'{y:020X}',result=f'{x:020X}',
                                control='02FF',sw='0000',rejected=True)))
    if atan_cubic:
        groups={}
        for row in decoded_rows(atan_cubic):
            value=cubic_ratio(int(row['x'],16),int(row['y'],16))
            observed=row['observations']['1.3']
            assert value is not None and int(observed['result'],16)==value
            assert observed['tag']=='3FFF' and int(observed['sw'],16)&0x383f==0x3820
            count=row.get('correction',row.get('coefficient'))
            groups.setdefault((row['gap'],count,row['rc'],row.get('transition')),[]).append(row)
        for group in groups.values():
            boundary=[r for r in group if r['family']=='transition']
            row=rng.choice(boundary or group)
            rows.append((0xd9f3,dict(row,**row['observations']['1.3'])))
    if fyl_near_power:
        entries=decoded_rows(fyl_near_power)
        for rc,upper,admitted in product(range(4),(False,True),(False,True)):
            pool=[r for r in entries if (r['rc'],r['upper'],r['qualified'])==(rc,upper,admitted)]
            if admitted:
                assert all(r['agrees'] for r in pool)
                rows.extend((0xd9f1,r) for r in rng.sample(pool,2))
            else:
                row=rng.choice([r for r in pool if near_power_tie(int(r['x'],16),int(r['y'],16),rc) is None])
                rows.append((0xd9f1,dict(row,result=row['x'],sw='0000',rejected=True)))
    if fyl_near_power_ties:
        groups={}
        for row in decoded_rows(fyl_near_power_ties):
            assert row['agrees'] and row['tag']=='3FFF'
            groups.setdefault((row['rc'],row['decreases'],row['binade']),[]).append(row)
        rows.extend((0xd9f1,r) for group in groups.values() for r in rng.sample(group,2))
    rng.shuffle(rows)
    vectors = []
    for i, (opcode, row) in enumerate(rows):
        top = i % 8
        first = int(row['angle' if opcode==0xd9f2 else 'x'], 16)
        source_tags=row.get('source_tags')
        first_tag = source_tags[0] if source_tags else int(first & ((1<<79)-1)==0)
        rejected=row.get('rejected',False)
        tags = tag_write(0xffff, top, first_tag)
        if opcode!=0xd9f2:
            second = int(row['y'], 16)
            second_tag=source_tags[1] if source_tags else int(second & ((1<<79)-1)==0)
            tags = tag_write(tags, (top+1)%8, second_tag)
            control = int(row['control'], 16)
            result0, result1 = int(row['result'],16), 0
            new_top = top if rejected else (top+1)%8
            result_tag=2 if opcode==0xd9f3 and row.get('underflow') and row['um'] else int(result0 & ((1<<79)-1)==0)
            new_tags = tags if rejected else tag_write(tag_write(tags, top, 3), new_top, row.get('result_tag',result_tag))
        else:
            control = int(row['cw'], 16)
            second = 0
            result0, result1 = int(row['x'],16), int(row['y'],16)
            new_top = (top-1)%8
            new_tags = tag_write(tag_write(tags, top, int(result1 & ((1<<79)-1)==0)), new_top, 0)
        flags = int(row['sw'],16)&0x3f
        assert flags in (0, 0x20, 0x28, 0x30)
        if not row.get('use_observed_control'):
            control = (control & 0xf00) | (0x1f if i&1 else 0x3f) | (0x80 if i&2 else 0)
        if row.get('overflow_mask') is False:
            control&=~8
        if flags&16:
            assert opcode in (0xd9f3,0xd9f9)
            if not row['um']:
                control&=~16
        pending = bool(flags & ~control & 0x3f)
        status = (new_top<<11) | flags | (0x8080 if pending else 0)
        data = pack_environment(control, top<<11, tags, 0x63456, 0x7c0, 0x23456)
        data += first.to_bytes(10,'little')+second.to_bytes(10,'little')+bytes(60)
        values = (int.from_bytes(data,'little'),opcode,result0,result1,new_tags,status,1 if rejected else 2 if pending else 0,flags)
        vectors.append(pack(zip(values,(752,16,80,80,16,16,2,6))))
    destination.write_text(''.join(f'{v:0242x}\n' for v in vectors),encoding='ascii',newline='\n')
    return len(vectors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('iverilog-bin','output'):
        parser.add_argument('--'+option, required=True, type=Path)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--fptan-boundary', type=Path)
    parser.add_argument('--fpatan-capture', type=Path)
    parser.add_argument('--fpatan-transition-capture', type=Path)
    parser.add_argument('--fpatan-normalized-capture',type=Path)
    parser.add_argument('--fpatan-underflow-capture',type=Path)
    parser.add_argument('--fpatan-masked-zero-capture',type=Path)
    parser.add_argument('--fpatan-gradual-boundary-capture',type=Path)
    parser.add_argument('--fpatan-exact-reduced-capture',type=Path)
    parser.add_argument('--fpatan-pc53-fixed-capture',type=Path)
    parser.add_argument('--fpatan-residue-capture',type=Path)
    parser.add_argument('--fpatan-cubic-capture',type=Path)
    parser.add_argument('--log-zero-capture', type=Path)
    parser.add_argument('--zero-argument-capture',type=Path)
    parser.add_argument('--offset-near-zero-capture',type=Path)
    parser.add_argument('--fyl2x-overflow-capture',type=Path)
    parser.add_argument('--fyl2x-general-overflow-capture',type=Path)
    parser.add_argument('--fyl2x-near-power-capture',type=Path)
    parser.add_argument('--fyl2x-near-power-ties-capture',type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output under build required')
    if not (args.capture or args.fptan_boundary):
        parser.error('specify --capture or --fptan-boundary')
    if args.capture:
        capture = json.loads(args.capture.read_bytes())
        assert capture['passed'] and source_hashes(capture['sources_sha256'])==capture['sources_sha256']
    if args.fpatan_capture:
        atan=json.loads(args.fpatan_capture.read_bytes())
        assert not atan['native_capture'] and source_hashes(atan['sources_sha256'])==atan['sources_sha256']
    if args.fpatan_transition_capture:
        assert args.fpatan_capture
        transition=json.loads(args.fpatan_transition_capture.read_bytes())
        assert transition['passed'] and source_hashes(transition['sources_sha256'])==transition['sources_sha256']
    if args.fpatan_normalized_capture:
        assert args.fpatan_capture
        normalized=json.loads(args.fpatan_normalized_capture.read_bytes())
        assert normalized['passed'] and source_hashes(normalized['sources_sha256'])==normalized['sources_sha256']
    if args.fpatan_underflow_capture:
        assert args.fpatan_capture
        underflow=json.loads(args.fpatan_underflow_capture.read_bytes())
        assert underflow['passed'] and source_hashes(underflow['sources_sha256'])==underflow['sources_sha256']
    if args.fpatan_exact_reduced_capture:
        assert args.fpatan_capture
        reduced=json.loads(args.fpatan_exact_reduced_capture.read_bytes())
        assert reduced['passed'] and not reduced['native_capture']
        assert source_hashes(reduced['sources_sha256'])==reduced['sources_sha256']
    if args.log_zero_capture:
        log_zero=json.loads(args.log_zero_capture.read_bytes())
        assert log_zero['passed'] and source_hashes(log_zero['sources_sha256'])==log_zero['sources_sha256']
    if args.zero_argument_capture:
        capture_zero=json.loads(args.zero_argument_capture.read_bytes())
        assert capture_zero['passed'] and not capture_zero['native_capture']
        assert source_hashes(capture_zero['sources_sha256'])==capture_zero['sources_sha256']
    if args.fyl2x_overflow_capture:
        overflow=json.loads(args.fyl2x_overflow_capture.read_bytes())
        assert overflow['passed'] and not overflow['native_capture']
        assert source_hashes(overflow['sources_sha256'])==overflow['sources_sha256']
    if args.fpatan_masked_zero_capture:
        assert args.fpatan_capture
        zero=json.loads(args.fpatan_masked_zero_capture.read_bytes())
        assert zero['passed'] and not zero['native_capture']
        assert source_hashes(zero['sources_sha256'])==zero['sources_sha256']
    if (args.fpatan_gradual_boundary_capture or args.fpatan_pc53_fixed_capture) and not args.fpatan_capture:
        parser.error('boundary capture requires --fpatan-capture')
    for extra in filter(None,(args.fpatan_gradual_boundary_capture,args.fyl2x_general_overflow_capture,
                              args.offset_near_zero_capture,args.fyl2x_near_power_capture,
                              args.fyl2x_near_power_ties_capture)):
        observed=json.loads(extra.read_bytes())
        assert observed['passed'] and not observed['native_capture']
        assert source_hashes(observed['sources_sha256'])==observed['sources_sha256']
    if args.fpatan_pc53_fixed_capture:
        fixed=json.loads(args.fpatan_pc53_fixed_capture.read_bytes())
        assert fixed['full_range'] and not fixed['native_capture']
        assert source_hashes(fixed['sources_sha256'])==fixed['sources_sha256']
    if args.fpatan_residue_capture:
        if not args.fpatan_pc53_fixed_capture:
            parser.error('--fpatan-residue-capture requires --fpatan-pc53-fixed-capture')
        observed=json.loads(args.fpatan_residue_capture.read_bytes())
        assert not observed['native_capture'] and observed['schema']=='palim8087-fpatan-pc53-residue-holdout-v1'
        assert source_hashes(observed['sources_sha256'])==observed['sources_sha256']
    if args.fpatan_cubic_capture:
        if not args.fpatan_pc53_fixed_capture:
            parser.error('--fpatan-cubic-capture requires --fpatan-pc53-fixed-capture')
        observed=json.loads(args.fpatan_cubic_capture.read_bytes())
        assert not observed['native_capture'] and observed['schema'] in (
            'palim8087-fpatan-24-25-holdout-v1','palim8087-fpatan-cubic-holdout-v1')
        assert source_hashes(observed['sources_sha256'])==observed['sources_sha256']
    output.mkdir(parents=True)
    rtl = [p.relative_to(ROOT).as_posix() for p in sorted(RTL_DIR.glob('*.sv'))] + EXPERIMENTAL + [DUT,TANGENT_SOURCE]
    files = [*rtl, BENCH, CASES, 'tools/check_transcendental_pins.py', 'tools/check_f2xm1_pins.py',
             'tools/check_pin_cadence.py', 'tools/check_fyl2x_power_two.py', 'tools/build_storage.py',
             'verification/context_reference.py', 'verification/pin_ratio_reference.py',
             'verification/fyl2xp1_zero_reference.py','verification/fpatan_exact_reduced_reference.py',
             'verification/fpatan_pc53_correction_reference.py','verification/fpatan_pc53_band_reference.py',
             'verification/fpatan_pc53_residue_reference.py',
             'verification/fyl2x_power_two_reference.py','verification/fyl2x_near_power_reference.py',
             'verification/fyl2x_near_power_ties_reference.py']
    if args.fptan_boundary:
        files.append('tools/check_fptan_software_profile_rtl.py')
    hashes = source_hashes(files)
    for name in files:
        dest = output/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    fixture = output/'vectors.hex'
    count = fixtures(args.capture,args.fpatan_capture,args.fpatan_transition_capture,
                     args.fpatan_normalized_capture,args.fpatan_underflow_capture,args.fpatan_exact_reduced_capture,
                     args.log_zero_capture,args.zero_argument_capture,args.fyl2x_overflow_capture,
                     args.fpatan_masked_zero_capture,args.fpatan_gradual_boundary_capture,
                     args.fyl2x_general_overflow_capture,args.offset_near_zero_capture,
                     args.fpatan_pc53_fixed_capture,args.fyl2x_near_power_capture,
                     args.fyl2x_near_power_ties_capture,args.fpatan_residue_capture,
                     args.fpatan_cubic_capture,fixture,args.fptan_boundary)
    prefix, marker, _ = (output/'source'/BENCH).read_text(encoding='ascii').partition('    reg [868:0] empty_vectors')
    assert marker and prefix.count('#(.CPU_8088(MODE_8088))')==1
    atan_option=",.EXPERIMENTAL_FPATAN_TINY(1'b1)" if args.fpatan_capture else ""
    if args.fpatan_pc53_fixed_capture:
        atan_option+=",.EXPERIMENTAL_FPATAN_PC53_FIXED(1'b1)"
    log_zero_option=",.EXPERIMENTAL_LOG_ZERO_MULTIPLIER(1'b1)" if args.log_zero_capture or args.zero_argument_capture or args.offset_near_zero_capture else ""
    prefix = prefix.replace('#(.CPU_8088(MODE_8088))',
        "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_F2XM1(1'b1),"
        ".EXPERIMENTAL_FPTAN(1'b1),.EXPERIMENTAL_FYL2X_POWER_TWO(1'b1)"+atan_option+log_zero_option+")")
    body = (output/'source'/CASES).read_text(encoding='ascii')
    assert body.count('initial begin')==1
    body = body.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+
        ', '.join(SIGNALS.split())+');')
    driver = output/'driver.sv'
    driver.write_text(prefix+body,encoding='ascii',newline='\n')
    profiles, tools = simulate_profiles(args.iverilog_bin,output,rtl,driver,fixture,count,'transcendentals')
    assert source_hashes(files)==hashes
    inputs={}
    if args.capture:
        inputs.update({p.name:digest(p) for p in (args.capture,ROOT/TANGENT_CAPTURE,ROOT/TANGENT_ZERO)})
    if args.fptan_boundary:
        inputs['fptan-boundary']=digest(args.fptan_boundary)
    if args.fpatan_capture:
        inputs['fpatan-capture']=digest(args.fpatan_capture)
    if args.fpatan_transition_capture:
        inputs['fpatan-transition-capture']=digest(args.fpatan_transition_capture)
    if args.fpatan_normalized_capture:
        inputs['fpatan-normalized-capture']=digest(args.fpatan_normalized_capture)
    if args.fpatan_underflow_capture:
        inputs['fpatan-underflow-capture']=digest(args.fpatan_underflow_capture)
    if args.fpatan_exact_reduced_capture:
        inputs['fpatan-exact-reduced-capture']=digest(args.fpatan_exact_reduced_capture)
    if args.log_zero_capture:
        inputs['log-zero-capture']=digest(args.log_zero_capture)
    if args.zero_argument_capture:
        inputs['zero-argument-capture']=digest(args.zero_argument_capture)
    if args.fpatan_masked_zero_capture:
        inputs['fpatan-masked-zero-capture']=digest(args.fpatan_masked_zero_capture)
    if args.fyl2x_overflow_capture:
        inputs['fyl2x-overflow-capture']=digest(args.fyl2x_overflow_capture)
    if args.fpatan_gradual_boundary_capture:
        inputs['fpatan-gradual-boundary-capture']=digest(args.fpatan_gradual_boundary_capture)
    if args.fyl2x_general_overflow_capture:
        inputs['fyl2x-general-overflow-capture']=digest(args.fyl2x_general_overflow_capture)
    if args.offset_near_zero_capture:
        inputs['offset-near-zero-capture']=digest(args.offset_near_zero_capture)
    if args.fpatan_pc53_fixed_capture:
        inputs['fpatan-pc53-fixed-capture']=digest(args.fpatan_pc53_fixed_capture)
    if args.fpatan_residue_capture:
        inputs['fpatan-residue-capture']=digest(args.fpatan_residue_capture)
    if args.fpatan_cubic_capture:
        inputs['fpatan-cubic-capture']=digest(args.fpatan_cubic_capture)
    if args.fyl2x_near_power_capture:
        inputs['fyl2x-near-power-capture']=digest(args.fyl2x_near_power_capture)
    if args.fyl2x_near_power_ties_capture:
        inputs['fyl2x-near-power-ties-capture']=digest(args.fyl2x_near_power_ties_capture)
    result = dict(schema='palim8087-transcendentals-pins-v1',passed=True,sources_sha256=hashes,
        input_sha256=inputs,
        fixture_sha256=digest(fixture),driver_sha256=digest(driver),tools_sha256=tools,
        results=profiles,native_capture=False,original_instruction_timing=False,default_enabled=False)
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')


if __name__ == '__main__':
    main()
