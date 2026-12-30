# SPDX-License-Identifier: GPL-3.0-or-later
"""Run selected retirement fixtures through the full 8086/8088 pin adapter."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT,pack, digest
from check_f2xm1_pins import BENCH,RTL_DIR,SIGNALS,simulate_profiles
from probe_f2xm1_neighborhood import source_hashes
from fpatan_pc64_sub33_threshold_reference import CUT32,CUT31_SHIFT
from fpatan_pc64_gap31_reference import CUTS as GAP31_CUTS
from fpatan_pc64_first_rotation_reference import raw_quotient, coordinates
from fpatan_pc64_d14_qualified_reference import vector as vector_d14
from fpatan_pc64_fixed_vector_corrected_reference import vector as fixed_vector

CASES='sim/pin_round_c1_cases.svh'
KEYS=('image','opcode','result','result_tag','flags','code','dest','pop','store_size','qualified','c1')
WIDTHS=(752,16,80,2,6,2,3,1,4,1,1)


def negative_offset(row):
    # For FYL2X we sample the sign of X - 1, with X positive and normal.
    return row['a'] < (0x3fff << 64) if row['opcode'] == 0xd9f1 else bool(row['a'] >> 79)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('sequencer','output','iverilog-bin'):
        p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--fpatan-short', action='store_true')
    p.add_argument('--fpatan-middle', action='store_true')
    p.add_argument('--fpatan-pc64-gap33', action='store_true')
    p.add_argument('--fpatan-sub33', action='store_true')
    p.add_argument('--fpatan-pc64-general', action='store_true')
    p.add_argument('--fpatan-pc64-first-rotation', action='store_true')
    p.add_argument('--fpatan-pc64-d14', action='store_true')
    p.add_argument('--fpatan-raw-special', action='store_true')
    p.add_argument('--fpatan-signed', action='store_true')
    p.add_argument('--fpatan-zero-y', action='store_true')
    p.add_argument('--fpatan-reduced-underflow', action='store_true')
    p.add_argument('--fpatan-no-rotation', action='store_true')
    p.add_argument('--fpatan-reduced-vectoring', action='store_true')
    p.add_argument('--fpatan-pc64-vectoring', action='store_true')
    p.add_argument('--fpatan-pc64-gap31', action='store_true')
    p.add_argument('--fpatan-pc64-table', action='store_true')
    p.add_argument('--gap-filter', type=int, choices=(31,32))
    p.add_argument('--log-tiny-full', action='store_true')
    p.add_argument('--log-edge', action='store_true', help='Sample just exponent -2')
    p.add_argument('--log-factors', action='store_true')
    p.add_argument('--log-operation', choices=('fyl2x', 'fyl2xp1'))
    p.add_argument('--pc-filter', type=int, choices=(0,2,3))
    p.add_argument('--timeout-s',type=int,default=180)
    p.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    a=p.parse_args()
    out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new build output required')
    prior=json.loads(a.sequencer.read_bytes());rows_path=a.sequencer.with_name('rows.json')
    assert prior['passed'] and digest(rows_path)==prior['rows_sha256']
    rows=json.loads(rows_path.read_bytes())
    if a.log_edge:
        if not a.log_factors:
            p.error('--log-edge requires --log-factors')
        rows = [r for r in rows if r['group'].startswith('factor/') and r['group'].endswith('/-2')]
    if a.log_factors and not a.log_operation:
        p.error('--log-factors requires --log-operation')
    if a.log_operation:
        if not a.log_tiny_full:
            p.error('--log-operation requires --log-tiny-full')
        opcode = 0xd9f1 if a.log_operation == 'fyl2x' else 0xd9f9
        rows = [r for r in rows if r['opcode'] == opcode]
    if a.pc_filter is not None:
        assert a.log_tiny_full or a.fpatan_sub33 or a.fpatan_reduced_vectoring or a.fpatan_no_rotation or a.fpatan_reduced_underflow or a.fpatan_zero_y or a.fpatan_signed or a.fpatan_raw_special
        rows=[r for r in rows if (r['cw']>>8&3)==a.pc_filter]
    if a.gap_filter is not None:
        assert a.fpatan_pc64_table or a.fpatan_pc64_general
        rows=[r for r in rows if ((r['a']>>64&32767)-(r['b']>>64&32767))==a.gap_filter]
    def table_fields(row):
        am,bm=(row[k]&((1<<64)-1) for k in ('a','b'));gap=(row['a']>>64&32767)-(row['b']>>64&32767)
        q8,residue=divmod(bm<<(66+(bm<am)),am);q,t=divmod(q8,8)
        cuts=CUT32 if gap==32 else CUT31_SHIFT;jam=t|bool(residue)
        return gap,t,q>=cuts[t],(int(gap==32 and t>=6)-int(q>=cuts[t]))!=(int(gap==32 and jam>=6)-int(q>=cuts[jam]))
    def gap31_fields(row):
        am,bm=(row[k]&((1<<64)-1) for k in ('a','b'));q8,residue=divmod(bm<<66,am);q,t=divmod(q8,8)
        count=int(t<2)+sum(q>=c for c in GAP31_CUTS[t]);jam=t|bool(residue)
        return t,count,am==bm,count!=(int(jam<2)+sum(q>=c for c in GAP31_CUTS[jam]))
    def general_fields(row):
        am,bm=(row[k]&((1<<64)-1) for k in ('a','b'));gap=(row['a']>>64&32767)-(row['b']>>64&32767);shift=bm<am
        q8=(bm<<(66+shift))//am;renorm=(row['result']>>64&32767)<16383-gap-shift
        return (gap,shift,renorm,q8&7) if gap>=31 else (gap,shift,renorm)
    groups=defaultdict(list)
    for row in rows:
        op=row['opcode'];kind='store' if row['store_size'] else 'frndint' if op==0xd9fc else 'logarithm' if op in (0xd9f1,0xd9f9) else 'arithmetic'
        extra=(row['cw']>>8&3,row['cw']>>10&3,(row['b']&((1<<64)-1))<(row['a']&((1<<64)-1))) if (a.fpatan_short or a.fpatan_middle or a.fpatan_pc64_gap33 or a.fpatan_sub33 or a.fpatan_pc64_table or a.fpatan_pc64_gap31 or a.fpatan_pc64_general) and op==0xd9f3 else ()
        if a.fpatan_middle and not a.fpatan_sub33 and not a.fpatan_pc64_table and op==0xd9f3 and (not a.fpatan_pc64_gap33 or row['cw']>>8&3!=3):
            am,bm=(row[k]&((1<<64)-1) for k in ('a','b')); q=(bm<<26)//am
            gap=(row['a']>>64&32767)-(row['b']>>64&32767)
            extra+=(q>0x5555555, gap==33 and q>0x5a82799 and not q&1)
        if a.fpatan_pc64_gap33 and not a.fpatan_sub33 and not a.fpatan_pc64_table and op==0xd9f3 and row['cw']>>8&3==3:
            am,bm=(row[k]&((1<<64)-1) for k in ('a','b'))
            extra+=((bm<<31)>=0xb504f334*am,((bm<<66)//am)&7)
        if a.fpatan_sub33 and not a.fpatan_pc64_table and op==0xd9f3:
            am,bm=(row[k]&((1<<64)-1) for k in ('a','b')); gap=(row['a']>>64&32767)-(row['b']>>64&32767)
            if row['cw']>>8&3==0:
                q=(bm<<26)//am
                extra+=(gap==32, gap<32 or q>0x2d413cc, q>0x5555555, q&1, q in (1<<25,1<<26))
            else:
                extra+=((bm<<32)>=0xb504f334*am,((bm<<67)//am)&7)
        if a.fpatan_pc64_table and not a.fpatan_pc64_gap31 and not a.fpatan_pc64_general and op==0xd9f3:extra+=table_fields(row)[:3]
        if a.fpatan_pc64_gap31 and not a.fpatan_pc64_general and op==0xd9f3:extra=gap31_fields(row)[:3]
        if a.fpatan_pc64_general and op==0xd9f3:extra=general_fields(row)
        if a.fpatan_raw_special and op==0xd9f3:
            d=(row['a']>>64&32767)-(row['b']>>64&32767)
            raw_zero=row['b']&((1<<79)-1)==0
            equal=(row['a']&((1<<79)-1))==(row['b']&((1<<79)-1))
            raw=row.get('x_tag',0)==2 or row.get('y_tag',0)==2 or row['group'].startswith('special/equal-raw')
            kind_raw=2 if raw_zero else 3 if raw and equal else 1 if raw else 0
            band=0 if d<64 else 1 if d<16382 else 2
            extra=(kind_raw,band,row['cw']>>10&3 if band and kind_raw<2 else 0,(row['a']^row['b'])>>79,row['result_tag'])
        elif a.fpatan_signed and op==0xd9f3:
            d=(row['a']>>64&32767)-(row['b']>>64&32767)
            band=0 if d<64 else 1 if d<16382 else 2
            extra=(band,row['cw']>>10&3,row['a']>>79,row['b']>>79,row['result_tag'])
        elif a.fpatan_zero_y and op==0xd9f3:
            e=row['a']>>64&32767
            bucket=0 if e<16 else 1 if e<64 else 2 if e<16382 else 3
            extra=(bucket,row['cw']>>10&3,row['b']>>79,row['result_tag'])
        elif a.fpatan_reduced_underflow and op==0xd9f3:
            d=(row['a']>>64&32767)-(row['b']>>64&32767)
            pc=row['cw']>>8&3;bound=16405 if pc==0 else 16434
            bucket=0 if d==16382 else 1 if d<bound-1 else 2 if d<=bound+2 else 3 if d<16446 else 4
            extra=(bucket,row['cw']>>10&3,row['cw']>>4&1,row['result_tag'])
        elif a.fpatan_no_rotation and op==0xd9f3:
            d=(row['a']>>64&32767)-(row['b']>>64&32767)
            bucket=d if d<=32 or d==63 else 33 if d<=47 else 48
            extra=(bucket,row['cw']>>10&3)
        elif (a.fpatan_pc64_vectoring or a.fpatan_reduced_vectoring) and op==0xd9f3:
            extra=((row['a']>>64&32767)-(row['b']>>64&32767),row['cw']>>10&3)
        elif a.fpatan_pc64_d14 and op==0xd9f3 and ((row['a']>>64&32767)-(row['b']>>64&32767))==14:
            am,bm=(row[k]&((1<<64)-1) for k in ('a','b'));q,steps=vector_d14(am,bm)
            _,_,first=fixed_vector(am,bm,14)
            extra=(row['cw']>>10&3,steps,q&1,row['result']>>64&32767,first is not None)
        elif a.fpatan_pc64_first_rotation and op==0xd9f3:
            am,bm=(row[k]&((1<<64)-1) for k in ('a','b'));q=raw_quotient(am,bm)
            _,scale,_=coordinates(am,bm)
            extra=(row['cw']>>10&3,scale,bm==am,row['result']>>64&32767==16368,q&1)
        seed=row['seed']
        if a.log_tiny_full and op in (0xd9f1,0xd9f9) and row['group'].startswith(('boundary/', 'offset/', 'factor/')):
            # Separate wrapped exponents, subnormals, rounded zero and
            # promotion to normal. Keep both P trap and IEM in the sample.
            extra=(row['cw']>>8&3,row['cw']>>10&3,row['flags'],row['result_tag'],
                   bool(row['cw'] & 16))
            seed=-1
        elif a.log_tiny_full and op==0xd9f9:
            exponent=(row['a']>>64&32767)-16383
            band=0 if exponent>=-128 else 1
            extra=(row['cw']>>8&3,row['cw']>>10&3,band,row['cw']>>7&1)
            seed=-1
        groups[(kind,row['store_size'],row['pop'],row['qualified'],row['c1'],seed,row['code'],extra)].append(row)
    rng=Random(0x8087c100)
    chosen=[]
    for group in sorted(groups):
        # Every group is tested at both even and odd addresses.
        pair=rng.sample(groups[group],min(2,len(groups[group])))
        if not a.fpatan_pc64_vectoring and not a.fpatan_pc64_d14 and not a.fpatan_pc64_first_rotation and not a.fpatan_pc64_general and (a.fpatan_pc64_gap31 or a.fpatan_pc64_table):
            fields=gap31_fields if a.fpatan_pc64_gap31 else table_fields
            sensitive=[r for r in groups[group] if fields(r)[-1]]
            if sensitive:pair[0]=rng.choice(sensitive)
        if a.fpatan_pc64_vectoring or a.fpatan_reduced_vectoring or a.fpatan_no_rotation or a.fpatan_reduced_underflow:
            sensitive=[r for r in groups[group] if any(k in r['group'] for k in ('old-grid','mask-edge','reconstruction-cut','overflow','activation-cut','adjacent-width','square-cut','PC24-cell','transition','exact-tie','tie-neighbor'))]
            if sensitive:pair[0]=rng.choice(sensitive)
        if a.fpatan_raw_special and len(pair)==2:
            other=[r for r in groups[group] if (r['a']>>79)!=(pair[0]['a']>>79)]
            if other:pair[1]=rng.choice(other)
        if a.log_tiny_full and len(pair)==2:
            if pair[0]['group'].startswith(('offset/', 'factor/')):
                farthest = min(int(r['group'].split('/')[-1]) for r in groups[group])
                pair[0] = rng.choice([r for r in groups[group] if int(r['group'].split('/')[-1]) == farthest])
            else:
                farthest=min(r['a']>>64&32767 for r in groups[group])
                pair[0]=rng.choice([r for r in groups[group] if (r['a']>>64&32767)==farthest])
            opposite=[r for r in groups[group] if negative_offset(r)!=negative_offset(pair[0])] or groups[group]
            opposite_y=[r for r in opposite if (r['b']>>79)!=(pair[0]['b']>>79)] or opposite
            if pair[0]['group'].startswith(('boundary/', 'offset/', 'factor/')) and pair[0]['code']:
                other_iem=[r for r in opposite if (r['cw']^pair[0]['cw']) & 128]
                opposite_y=other_iem or opposite_y
            pair[1]=rng.choice(opposite_y)
        if len(pair)==1:pair*=2
        assert len(chosen)%2==0
        chosen.extend(pair)
    assert 0<len(chosen)<=512
    out.mkdir(parents=True)
    fixture=out/'vectors.hex'
    fixture.write_text(''.join(f'{pack(tuple(r[k] for k in KEYS),WIDTHS):0217x}\n' for r in chosen),
                       encoding='ascii',newline='\n')
    rtl=[f.relative_to(ROOT).as_posix() for f in sorted(RTL_DIR.glob('*.sv'))]+[
        'rtl/experimental/palim8087_log_pc53.sv','rtl/experimental/palim8087_fyl2x_power_two.sv']
    sources=[*rtl,BENCH,CASES,'tools/check_round_c1_pins.py','tools/check_f2xm1_pins.py',
             'tools/check_pin_cadence.py','verification/pin_ratio_reference.py','tools/check_mister_p87next.py']
    if a.fpatan_pc64_table:sources.append('verification/fpatan_pc64_sub33_threshold_reference.py')
    if a.fpatan_pc64_gap31:sources.append('verification/fpatan_pc64_gap31_reference.py')
    if a.fpatan_pc64_first_rotation:sources.append('verification/fpatan_pc64_first_rotation_reference.py')
    if a.fpatan_pc64_d14:sources.extend(('verification/fpatan_pc64_d14_qualified_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py'))
    if a.fpatan_pc64_vectoring:sources.extend(('verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_fixed_vector_reference.py'))
    hashes=source_hashes(sources)
    for name in sources:
        dest=out/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    prefix,marker,_=(out/'source'/BENCH).read_text(encoding='utf-8-sig').partition('    reg [868:0] empty_vectors')
    assert marker and prefix.count('#(.CPU_8088(MODE_8088))')==1
    atan=",.EXPERIMENTAL_FPATAN_TINY(1'b1)" if a.fpatan_short or a.fpatan_middle or a.fpatan_pc64_gap33 or a.fpatan_sub33 or a.fpatan_pc64_table or a.fpatan_pc64_gap31 or a.fpatan_pc64_general or a.fpatan_pc64_first_rotation or a.fpatan_pc64_d14 or a.fpatan_pc64_vectoring or a.fpatan_reduced_vectoring or a.fpatan_no_rotation or a.fpatan_reduced_underflow or a.fpatan_zero_y or a.fpatan_signed or a.fpatan_raw_special else ""
    if a.fpatan_short:atan+=",.EXPERIMENTAL_FPATAN_REDUCED_SHORT(1'b1)"
    if a.fpatan_middle:atan+=",.EXPERIMENTAL_FPATAN_PC24_MIDDLE(1'b1)"
    if a.fpatan_pc64_gap33:atan+=",.EXPERIMENTAL_FPATAN_PC64_GAP33(1'b1)"
    if a.fpatan_sub33:atan+=",.EXPERIMENTAL_FPATAN_SUB33(1'b1)"
    if a.fpatan_pc64_table:atan+=",.EXPERIMENTAL_FPATAN_PC64_TABLE(1'b1)"
    if a.fpatan_pc64_gap31:atan+=",.EXPERIMENTAL_FPATAN_PC64_GAP31(1'b1)"
    if a.fpatan_raw_special:atan+=",.EXPERIMENTAL_FPATAN_RAW_SPECIAL(1'b1)"
    if a.fpatan_signed:atan+=",.EXPERIMENTAL_FPATAN_SIGNED(1'b1)"
    if a.fpatan_zero_y:atan+=",.EXPERIMENTAL_FPATAN_ZERO_Y(1'b1)"
    if a.fpatan_reduced_underflow:atan+=",.EXPERIMENTAL_FPATAN_REDUCED_UNDERFLOW(1'b1)"
    if a.fpatan_no_rotation:atan+=",.EXPERIMENTAL_FPATAN_NO_ROTATION(1'b1)"
    if a.fpatan_reduced_vectoring:atan+=",.EXPERIMENTAL_FPATAN_REDUCED_VECTORING(1'b1)"
    if a.fpatan_pc64_vectoring:atan+=",.EXPERIMENTAL_FPATAN_PC64_VECTORING(1'b1)"
    if a.fpatan_pc64_d14:atan+=",.EXPERIMENTAL_FPATAN_PC64_D14(1'b1)"
    if a.fpatan_pc64_first_rotation:atan+=",.EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION(1'b1)"
    if a.fpatan_pc64_general:atan+=",.EXPERIMENTAL_FPATAN_PC64_GENERAL(1'b1)"
    prefix=prefix.replace('#(.CPU_8088(MODE_8088))',
                          "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_ROUND_C1(1'b1),.EXPERIMENTAL_LOG_PRECISIONS(4'b1101)"+atan+(",.EXPERIMENTAL_LOG_TINY_FULL(1'b1)" if a.log_tiny_full else '')+")")
    if a.log_factors:
        prefix=prefix.replace(".EXPERIMENTAL_LOG_TINY_FULL(1'b1)", ".EXPERIMENTAL_LOG_TINY_FULL(1'b1),.EXPERIMENTAL_LOG_FACTORS(1'b1)")
    body=(out/'source'/CASES).read_text(encoding='utf-8-sig')
    body=body.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+
                      ', '.join(SIGNALS.split())+');')
    bench=out/'driver.sv';bench.write_text(prefix+body,encoding='utf-8',newline='\n')
    def expected(mode):
        stores=[(i,r['store_size']) for i,r in enumerate(chosen) if r['store_size']]
        cycles=(92*len(chosen) if mode else 46*((len(chosen)+1)//2)+48*(len(chosen)//2))
        cycles+=sum(n if mode else n//2+(i%2) for i,n in stores)
        return len(chosen)+len(stores),cycles
    profiles,tools=simulate_profiles(a.iverilog_bin,out,rtl,bench,fixture,len(chosen),'rounding C1',expected_bus=expected,timeout_s=a.timeout_s,workers=a.workers)
    assert source_hashes(sources)==hashes
    result=dict(schema='palim8087-round-c1-pins-v1',passed=True,groups=len(groups),scenarios_per_profile=len(chosen),
                stores_per_profile=sum(bool(r['store_size']) for r in chosen),selected_pc=a.pc_filter,selected_gap=a.gap_filter,selected_gap31_scan=a.fpatan_pc64_gap31,selected_general=a.fpatan_pc64_general,selected_first_rotation=a.fpatan_pc64_first_rotation,selected_d14=a.fpatan_pc64_d14,selected_vectoring=a.fpatan_pc64_vectoring,selected_reduced_vectoring=a.fpatan_reduced_vectoring,selected_no_rotation=a.fpatan_no_rotation,selected_reduced_underflow=a.fpatan_reduced_underflow,selected_zero_y=a.fpatan_zero_y,selected_signed=a.fpatan_signed,selected_raw_special=a.fpatan_raw_special,sources_sha256=hashes,
                selected_log_tiny_full=a.log_tiny_full,selected_log_operation=a.log_operation,selected_log_factors=a.log_factors,selected_log_edge=a.log_edge,
                source_fixture_sha256=digest(rows_path),fixture_sha256=digest(fixture),
                tools_sha256=tools,profiles=profiles,timeout_s=a.timeout_s,workers=a.workers,original_chip_tested=False,native_timing=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main()
