# SPDX-License-Identifier: GPL-3.0-or-later
"""Cancel either logarithm before the metadata edge, including the serial subnormal shift."""
import argparse
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_log_tiny_boundary import load_capture, make_rows

CANCEL = """
    integer phase;
    wire [4:0] log_state=dut.experimental_logarithm.aligned_pc53.unit.state;
    wire [6:0] shifts=dut.experimental_logarithm.aligned_pc53.unit.iterations;
    function automatic reg at_phase(input integer ph);
        case(ph)
            0: at_phase=log_state==dut.experimental_logarithm.aligned_pc53.unit.ROUND;
            1: at_phase=dut.state==dut.WRITE_RESPONSE && dut.limb==2;
            2: at_phase=dut.state==dut.METADATA;
            3: at_phase=log_state==dut.experimental_logarithm.aligned_pc53.unit.DENORMALIZE && shifts==65;
            4: at_phase=log_state==dut.experimental_logarithm.aligned_pc53.unit.DENORMALIZE && shifts==1;
            default: at_phase=log_state==dut.experimental_logarithm.aligned_pc53.unit.PACK_TINY;
        endcase
    endfunction
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))
            $fatal(1,"missing logarithm fixtures");
        $readmemh(path,vectors,0,count-1);
        initialize=1;pointer_power_initialize=1;tick();initialize=0;pointer_power_initialize=0;
        for(i=0;i<count;i=i+1)begin
            {image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[i];
            for(phase=0;phase<(image[4] ? 6 : 3);phase=phase+1)begin
                restore();seed_c1=image[25];expected_c1=want_c1;
                monitor=1;seen=0;start(op,0);limit=0;
                while(!at_phase(phase) && limit<1000)begin
                    check(!response_valid && !interrupt_pending && !seen && status_word[5:0]==0,
                          "no completion or exception during computation");
                    tick();limit=limit+1;
                end
                check(limit<1000 && !seen,"cancel point reached before commit");
                step_enable=0;
                repeat(4)begin
                    tick();
                    check(at_phase(phase) && !seen && !response_valid && !interrupt_pending &&
                          status_word[5:0]==0 && stack_top==image[29:27],
                          "no early pop, exception or acknowledgement during pause");
                end
                monitor=0;step_enable=1;
                start(16'hdbe3,0);wait_response();check(response_code==0,"FNINIT completion");drain();
                repeat(100)begin
                    tick();
                    check(!response_valid && !interrupt_pending && !busy && tag_word==16'hffff &&
                          status_word[9]==0 && status_word[5:0]==0,"no stale metadata after FNINIT");
                end
                exercise();
            end
        end
        $display("PASS rounding C1: %0d checks, %0d vectors, %0d final commits",checks,count,commits);
        $finish;
    end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'output', 'iverilog-bin'):
        parser.add_argument('--' + name, type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--factors', action='store_true')
    modes.add_argument('--overflow', action='store_true')
    modes.add_argument('--normalization', action='store_true')
    modes.add_argument('--offset', action='store_true', help='Use both operations from the offset holdout')
    parser.add_argument('--factor-exponent', type=int, choices=(-3, -2), default=-3)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    if args.overflow:
        from check_fyl2x_overflow import archived_inputs, make_rows as overflow_rows
        rows = overflow_rows(archived_inputs())
        chosen = []
        for pc in (0, 2, 3):
            for mask in (0, 1):
                for sign in (0, 1):
                    chosen.append(next(row for row in rows
                                       if row['cw'] >> 8 & 3 == pc and row['cw'] >> 3 & 1 == mask
                                       and row['result'] >> 79 == sign and row['flags'] & 8))
    elif args.normalization:
        from check_fyl2x_normalization import load_capture as load_normalization, make_rows as normalization_rows
        observations = load_normalization(args.reference)
        rows = normalization_rows(observations)
        chosen = []
        for pc in (0, 2, 3):
            for exponent in (-7, 7):
                for sample in (2, 3):
                    chosen.append(next(row for row, obs in zip(rows, observations)
                                       if obs['exponent'] == exponent and row['cw'] >> 8 & 3 == pc
                                       and obs['sample'] == sample))
    elif args.factors:
        from check_log_factors import load_capture as load_factors, make_rows as factor_rows
        observations = load_factors(args.reference)
        rows = factor_rows(observations)
        chosen = []
        for opcode in (0xd9f1, 0xd9f9):
            for pc in (0, 2, 3):
                for negative in (0, 1):
                    chosen.append(next(row for row, obs in zip(rows, observations)
                                       if row['opcode'] == opcode and obs['exponent'] == args.factor_exponent
                                       and row['cw'] >> 8 & 3 == pc and obs['family'] == ('limit' if args.factor_exponent == -2 else 'aligned')
                                       and (row['a'] < (0x3fff << 64) if opcode == 0xd9f1
                                            else row['a'] >> 79) == negative))
    elif args.offset:
        from check_log_offset_boundary import load_capture as load_offsets, make_rows as offset_rows
        observations = load_offsets(args.reference)
        rows = offset_rows(observations)
        chosen = []
        for opcode in (0xd9f1, 0xd9f9):
            for pc in (0, 2, 3):
                for rc in (0, 2):
                    for um in (0, 1):
                        chosen.append(next(row for row, obs in zip(rows, observations)
                                           if row['opcode'] == opcode and obs['base'] <= -4
                                           and row['cw'] >> 8 == (pc | rc << 2)
                                           and row['cw'] >> 4 & 1 == um and row['code'] == 2))
    else:
        rows = make_rows(load_capture(args.reference))
        chosen = []
        for pc in (0, 2, 3):
            for rc in (0, 2):
                for um in (0, 1):
                    chosen.append(next(r for r in rows if r['group'] == 'boundary/range/-16381'
                                       and r['cw'] == (pc << 8 | rc << 10 | um << 4 | 0x4f)))
    bench = 'sim/round_c1_tb.sv'
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    rtl += [PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv']
    files = [*rtl, bench, 'tools/check_log_tiny_boundary.py', 'tools/check_log_tiny_normal.py',
             'tools/check_log_tiny_cancel.py']
    if args.offset:
        files.append('tools/check_log_offset_boundary.py')
    if args.factors:
        files += ['tools/check_log_factors.py', 'verification/log_factor_fixed.py']
    if args.normalization:
        files += ['tools/check_fyl2x_normalization.py', 'verification/fyl2x_normalization_reference.py']
    if args.overflow:
        files += ['tools/check_fyl2x_overflow.py','tools/probe_fyl2x_normalization_overflow.py']
    hashes = source_hashes(files)
    out.mkdir(parents=True)
    prefix, marker, _ = (ROOT / bench).read_text().partition('    initial begin\n        if(!$value$plusargs')
    assert marker
    driver = out / 'driver.sv'
    # All selected offset witnesses take at least two serial shifts.
    body = CANCEL.replace('shifts==65', 'shifts>=2') if args.offset else CANCEL
    if args.factors:
        scope = 'dut.experimental_logarithm.aligned_pc53.unit.'
        body = CANCEL.replace('(image[4] ? 6 : 3)', '8')
        start, end = body.index('            3: at_phase'), body.index('        endcase')
        body = body[:start] + f"""
            3: at_phase=log_state=={scope}FACTOR_INIT;
            4: at_phase=log_state=={scope}REDUCE;
            5: at_phase=log_state=={scope}REDUCE && {scope}factor_index==15;
            6: at_phase=log_state=={scope}REBUILD;
            7: at_phase=log_state=={scope}REBUILD && {scope}factor_index=={scope}first_factor;
""" + body[end:]
    if args.normalization:
        scope = 'dut.experimental_logarithm.aligned_pc53.unit.'
        body = CANCEL.replace('(image[4] ? 6 : 3)', '6')
        start, end = body.index('            3: at_phase'), body.index('        endcase')
        body = body[:start] + f"""
            3: at_phase=log_state=={scope}INTEGER_PREPARE;
            4: at_phase=log_state=={scope}INTEGER_ALIGN;
            default: at_phase=log_state=={scope}INTEGER_SUM;
""" + body[end:]
    if args.overflow:
        scope = 'dut.experimental_logarithm.aligned_pc53.unit.'
        body = CANCEL.replace('(image[4] ? 6 : 3)', '4')
        start, end = body.index('            3: at_phase'), body.index('        endcase')
        body = body[:start] + f"            default: at_phase=log_state=={scope}PACK_OVERFLOW;\n" + body[end:]
    driver.write_text(prefix + body, encoding='ascii', newline='\n')
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    step = run_case(out, 'cancel', chosen, iv, env, [*rtl, str(driver)], factors=args.factors or args.normalization or args.overflow)
    expected_phases = 4 * len(chosen) if args.overflow else 8 * len(chosen) if args.factors else 6 * len(chosen) if args.normalization else sum(6 if row['cw'] & 16 else 3 for row in chosen)
    assert step['final_commits'] == expected_phases and source_hashes(files) == hashes
    report = dict(schema='palim8087-log-tiny-cancel-v1', passed=True, offset=args.offset, factors=args.factors, normalization=args.normalization, overflow=args.overflow, sources_sha256=hashes,
                  reference_sha256=digest(args.reference), driver_sha256=digest(driver), step=step)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii')
    print(step)


if __name__ == '__main__':
    main()
