# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the selected small E8087 logarithm profiles through the sequencer or pins."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from check_f2xm1_pins import BENCH, RTL_DIR, SIGNALS, simulate_profiles
from check_fyl2x_power_two import DUT, pack
from check_log_precision_exception import SCHEMA as EXCEPTION_SCHEMA
from check_transcendental_pins import CASES, tag_write
from context_reference import pack_environment
from log_pc53_reference import admitted as admitted_pc53, logarithm_offset
from log_precision_reference import admitted as admitted_extended
from log_range_reference import FIRST_NEW_EXPONENT, MAX_EXPONENT, SCHEMA, admitted as admitted_range, offset_exponent
from log_tiny_normal_reference import evaluate as evaluate_tiny_normal
from probe_binary_transcendentals import normal
from probe_log_offset_boundary import predict
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes

UNIT = 'rtl/experimental/palim8087_log_pc53.sv'
SEQUENCER = 'sim/fyl2x_numeric_slice_tb.sv'
WITNESSES = ('BFC690DBFF499C11B2B7', 'BFC6CA4FF9CEEA57DD70', 'BFC6D0A2F665033E571B',
             '3FC6EF78944C40325AD5', 'BFC58000000000000000', '3FC4949E35A12AB81EE3',
             'BFD28D88756578C7AB5C')


def cases(capture, admitted, extended):
    vectors = {}
    for row in capture['archived'] + capture['holdout']:
        x, y, cw = (int(row[name], 16) for name in ('x', 'y', 'control'))
        one_plus = row['operation'] == 'fyl2xp1'
        if not admitted(x, y, one_plus, cw):
            continue
        value = int(row['result'], 16)
        key = (one_plus, x, y, cw)
        assert vectors.setdefault(key, value) == value
        assert row['tag'] == '3FFF' and int(row['sw'],16)&0x383f == 0x3820
    rejected = []
    for x, y, one_plus in ((normal(-79, 1), normal(0, 0), 1),
                           (normal(-15, 0), normal(0, 0), 1),
                           (normal(-15, 0, 1), normal(0, 0), 1),
                           (normal(-16, 1), normal(1 - 16383 + 16, 0), 1),
                           (normal(-36, 3), normal(0, 0), 1),
                           (normal(0, 1), normal(0, 0), 0),
                           (normal(0, 1 << 48), normal(0, 0), 0),
                           (normal(-1, (1 << 63) - (1 << 49)), normal(0, 0), 0),
                           (normal(0, (1 << 48) - 1), normal(0, 0), 0),
                           (normal(-1, (1 << 63) - (1 << 49) + 1), normal(0, 0), 0)):
        for cw in (0x00ff, 0x01ff, 0x02df, 0x03ff, 0x02ff):
            pc = (cw >> 8) & 3
            if (not extended and pc != 2) or not admitted_range(x, y, bool(one_plus), cw | 0x20):
                rejected.append((one_plus, x, y, cw, x, 1))
    return [(*key, value, 0) for key, value in sorted(vectors.items())], rejected


def exception_cases(capture):
    assert capture['schema'] == EXCEPTION_SCHEMA and not capture['native_capture'] and not capture['failures']
    assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    rows, pins = [], []
    for row in capture['results']:
        x, y, cw, value = (int(row[key], 16) for key in ('x', 'y', 'control', 'result'))
        one_plus = row['operation'] == 'fyl2xp1'
        assert admitted_range(x, y, one_plus, cw | 0x20)
        assert row['tag'] == '3FFF' and int(row['sw'], 16) & 0x383f == 0x3820
        vector = (one_plus, x, y, cw, value, 0)
        rows.append(vector)
        if row['exponent'] in (-78, -64, -31, -16):
            pins.append(vector)
    return rows, pins


def unmasked(row):
    return not row[5] and not row[3] & 0x20


def fixture(path, rows, pins):
    words = []
    for index, (one_plus, x, y, cw, value, rejected) in enumerate(rows):
        top = index % 8
        flags = 0 if rejected else 32
        if pins:
            tags = tag_write(tag_write(0xffff, top, 0), (top + 1) % 8, 0)
            env = pack_environment(cw, top << 11, tags, 0x63456, 0x7c0, 0x23456)
            image = env + x.to_bytes(10, 'little') + y.to_bytes(10, 'little') + bytes(60)
            new_top = top if rejected else (top + 1) % 8
            new_tags = tags if rejected else tag_write(tags, top, 3)
            pending = bool(flags & ~cw)
            code = 2 if pending else rejected
            status = new_top << 11 | flags | (0x8080 if pending else 0)
            fields = (int.from_bytes(image, 'little'), 0xd9f9 if one_plus else 0xd9f1, value, 0,
                      new_tags, status, code, flags)
            word = pack(zip(fields, (752,16,80,80,16,16,2,6)))
            words.append(f'{word:0242x}')
        else:
            fields = (one_plus, x, y, cw, value, 0, flags, rejected, top)
            word = pack(zip(fields, (1,80,80,16,80,2,6,1,3)))
            words.append(f'{word:068x}')
    path.write_text('\n'.join(words)+'\n', encoding='ascii', newline='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('sequencer','pins'), required=True)
    for name in ('capture','output','iverilog-bin'):
        parser.add_argument('--'+name, required=True, type=Path)
    parser.add_argument('--exception-capture', type=Path)
    parser.add_argument('--tiny-full', action='store_true', help='Replay the sequencer with the extended logarithm product range')
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output below build required')
    raw = args.capture.read_bytes()
    reference = json.loads(raw)
    assert not reference['native_capture'] and not reference['failures']
    assert source_hashes(reference['sources_sha256']) == reference['sources_sha256']
    admissions = {
        'palim8087-log-pc53-aligned-quotient-v1': admitted_pc53,
        'palim8087-log-extended-precision-v1': admitted_extended,
        SCHEMA: admitted_range,
    }
    admitted = admissions[reference['schema']]
    wider = admitted is admitted_range
    extended = admitted is not admitted_pc53
    valid, rejected = cases(reference, admitted, extended)
    admitted_by_extension = []
    if args.tiny_full:
        if not wider or args.mode != 'sequencer':
            parser.error('tiny FYL2XP1 regression requires the expanded-range archive and sequencer')
        previous_rejections, rejected = rejected, []
        for row in previous_rejections:
            one_plus, x, y, cw, _, _ = row
            prediction = evaluate_tiny_normal(x, y, cw) if one_plus else None
            # The historical boundary witnesses have normal products
            # even at biased exponent sum one. Keep reserved PC rejected.
            if (prediction is None and (cw >> 8 & 3) != 1
                    and -78 <= offset_exponent(x, one_plus) <= MAX_EXPONENT):
                prediction = predict(logarithm_offset(x, one_plus), y, cw)
            if prediction is None:
                rejected.append(row)
            else:
                value, flags, tag, _ = prediction
                assert flags == 32 and tag == '3FFF'
                admitted_by_extension.append((one_plus, x, y, cw, value, 0))
    exception_raw = None
    extra, pin_extra = [], []
    if args.exception_capture:
        if not wider:
            parser.error('precision exception replay requires the expanded-range archive')
        exception_raw = args.exception_capture.read_bytes()
        extra, pin_extra = exception_cases(json.loads(exception_raw))
    pins = args.mode == 'pins'
    rtl = [p.relative_to(ROOT).as_posix() for p in sorted(RTL_DIR.glob('*.sv'))] + [DUT, UNIT]
    files = [*rtl, 'tools/check_log_pc53_rtl.py', 'tools/check_f2xm1_pins.py',
             'tools/check_pin_cadence.py', 'tools/check_log_precision_exception.py', 'verification/pin_ratio_reference.py',
             'verification/log_pc53_reference.py', 'verification/log_precision_reference.py',
             'verification/log_range_reference.py'] + ([BENCH, CASES] if pins else [SEQUENCER])
    if args.tiny_full:
        files.extend(('verification/log_tiny_normal_reference.py',
                      'verification/log_tiny_boundary_reference.py', 'tools/probe_log_offset_boundary.py'))
    hashes = source_hashes(files)
    for name in files:
        dest = output/'source'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    fixture_path = output/'vectors.hex'
    disabled_fixture = None
    if pins:
        rng = Random(0x8087_f9f1)
        rows = []
        for pc in ((0,2,3) if extended else (2,)):
            candidates = [row for row in valid if (row[3] >> 8) & 3 == pc]
            rows.extend(next(row for row in candidates if row[0] and f'{row[1]:020X}' == x) for x in WITNESSES)
            for one_plus in (0,1):
                operations = [row for row in candidates if row[0] == one_plus]
                if not wider:
                    rows.extend(rng.sample(operations, 24))
                    continue
                by_exponent = {}
                for row in operations:
                    exponent = offset_exponent(row[1], one_plus)
                    by_exponent.setdefault(exponent, []).append(row)
                for exponent in range(FIRST_NEW_EXPONENT, MAX_EXPONENT + 1):
                    rows.append(rng.choice(by_exponent[exponent]))
                for sign in (0, 1):
                    frontier = [row for row in by_exponent[MAX_EXPONENT]
                                if (row[1] >> 79 if one_plus else row[1] < (0x3fff << 64)) == sign]
                    # Closest to the cutoff on the correct side of the neighbor grid.
                    rows.append(min(frontier, key=lambda row: row[1]) if sign and not one_plus
                                else max(frontier, key=lambda row: row[1]))
                old_range = [row for exponent, rows_at_exp in by_exponent.items()
                             if exponent < FIRST_NEW_EXPONENT for row in rows_at_exp]
                rows.extend(rng.sample(old_range, 12))
        rows = list(dict.fromkeys(rows + pin_extra)) + rejected
        fixture(fixture_path, rows, pins=True)
        prefix, marker, _ = (output/'source'/BENCH).read_text(encoding='ascii').partition('    reg [868:0] empty_vectors')
        base = "#(.CPU_8088(MODE_8088))"
        assert marker and prefix.count(base) == 1
        option = ",.EXPERIMENTAL_LOG_PRECISIONS(4'b1001)" if extended else ""
        prefix = prefix.replace(base, "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_LOG_PC53(1'b1)"+option+")")
        driver = output/'driver.sv'
        body = (output/'source'/CASES).read_text(encoding='ascii')
        body = body.replace('initial begin', 'initial begin\n$dumpfile("waves.vcd");$dumpvars(0,' +
                            ', '.join(SIGNALS.split())+');')
        if pin_extra:
            selector = "localparam bit CHECK_LOG_WAIT=1'b0;"
            assert body.count(selector) == 1
            body = body.replace(selector, "localparam bit CHECK_LOG_WAIT=1'b1;")
        driver.write_text(prefix+body, encoding='ascii', newline='\n')
        commands = 3 * len(rows) + sum(map(unmasked, rows))
        metrics, tools = simulate_profiles(args.iverilog_bin, output, rtl, driver, fixture_path,
                                           len(rows), 'transcendentals', expected_commands=commands)
    else:
        rows = list(dict.fromkeys(valid + extra + admitted_by_extension)) + rejected
        fixture(fixture_path, rows, pins=False)
        compiler = args.iverilog_bin.resolve()/('iverilog.exe' if os.name == 'nt' else 'iverilog')
        runtime = compiler.with_name('vvp'+compiler.suffix)
        env = dict(os.environ, PATH=str(compiler.parent)+os.pathsep+os.environ.get('PATH',''))
        tools = {p.name: sha256(p.read_bytes()).hexdigest() for p in (compiler,runtime)}
        metrics = {}
        disabled_count = min(64, len(valid))
        if wider:
            disabled_fixture = output/'vectors-disabled.hex'
            disabled_rows = valid[:32]
            for one_plus in (0, 1):
                added = [row for row in valid if row[0] == one_plus
                         and offset_exponent(row[1], one_plus) >= FIRST_NEW_EXPONENT]
                assert len(added) >= 16
                disabled_rows.extend(added[-16:])
            fixture(disabled_fixture, disabled_rows, pins=False)
            disabled_count = len(disabled_rows)
        for enabled in (1,0):
            count = len(rows) if enabled else disabled_count
            vectors = fixture_path if enabled or disabled_fixture is None else disabled_fixture
            image = output/f'sequence-{enabled}.vvp'
            command = [compiler,'-g2012','-s','fyl2x_numeric_slice_tb',
                       '-Pfyl2x_numeric_slice_tb.LOG_PC53=1',f'-Pfyl2x_numeric_slice_tb.ENABLED={enabled}',
                       f'-Pfyl2x_numeric_slice_tb.LOG_EXTENDED={int(extended)}',
                       f'-Pfyl2x_numeric_slice_tb.LOG_TINY_FULL={int(args.tiny_full)}',
                       '-o',image,*[output/'source'/name for name in (*rtl,SEQUENCER)]]
            compiled = subprocess.run(command,cwd=output,env=env,capture_output=True,timeout=120)
            (output/f'compile-{enabled}.log').write_bytes(compiled.stdout+compiled.stderr)
            assert not compiled.returncode, compiled.stderr.decode(errors='replace')[-1800:]
            run = subprocess.run([runtime,image,f'+vectors={vectors}',f'+count={count}'],
                                 cwd=output,env=env,capture_output=True,timeout=900)
            (output/f'sim-{enabled}.log').write_bytes(run.stdout+run.stderr)
            match = re.search(rb'PASS binary transcendental slice: (\d+) checks, (\d+) vectors',run.stdout)
            assert not run.returncode and match and int(match[2]) == count, run.stdout.decode(errors='replace')[-2000:]
            image.unlink()
            metrics[str(enabled)] = dict(checks=int(match[1]), vectors=count)
            print(args.mode, enabled, metrics[str(enabled)], flush=True)
    assert source_hashes(files)==hashes
    report = dict(schema='palim8087-log-pc53-rtl-v1', native_capture=False, passed=True, mode=args.mode,
                  tests=metrics, precisions=[24,53,64] if extended else [53], sources_sha256=hashes, tools_sha256=tools,
                  accepted=len(rows)-len(rejected), rejected=len(rejected), fixture_rows=len(rows),
                  unmasked_precision_rows=sum(map(unmasked, rows)),
                  reference_sha256=sha256(raw).hexdigest(), vectors_sha256=sha256(fixture_path.read_bytes()).hexdigest())
    if args.tiny_full:
        report['newly_admitted'] = len(admitted_by_extension)
    if exception_raw is not None:
        report['exception_reference_sha256'] = sha256(exception_raw).hexdigest()
    if disabled_fixture is not None:
        report['disabled_vectors_sha256'] = sha256(disabled_fixture.read_bytes()).hexdigest()
    (output/'result.json').write_bytes(canonical_json(report)+b'\n')


if __name__ == '__main__':
    main()
