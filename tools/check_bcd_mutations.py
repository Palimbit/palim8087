# SPDX-License-Identifier: GPL-3.0-or-later
"""Prove bounded-FBSTP fixtures detect deliberate RTL faults; no chip oracle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = [
    ('decimal-adjust-threshold', 'store_convert', 'palim8087_store_convert.sv',
     ">=4'd5", ">=4'd6"),
    ('decimal-adjust-value', 'store_convert', 'palim8087_store_convert.sv',
     "+4'd3", "+4'd2"),
    ('binary-bit-order', 'store_convert', 'palim8087_store_convert.sv',
     'bcd_adjusted[70:0],bcd_binary[59]', 'bcd_adjusted[70:0],bcd_binary[0]'),
    ('reject-last-valid-integer', 'store_convert', 'palim8087_store_convert.sv',
     "bcd_integer>64'd999999999999999999", "bcd_integer>64'd999999999999999998"),
    ('accept-unknown-fraction', 'store_convert', 'palim8087_store_convert.sv',
     'bcd_fractional)begin', "1'b0)begin"),
    ('lose-negative-sign', 'store_convert', 'palim8087_store_convert.sv',
     "{result_sign,7'd0,bcd_next}", "{1'b0,7'd0,bcd_next}"),
    ('lose-indefinite-prefix', 'store_convert', 'palim8087_store_convert.sv',
     "response_data<=request_invalid_mask ? 80'hffff0000000000000000 : 80'd0;", 'response_data<=0;'),
    ('omit-denormal-invalid', 'store_convert', 'palim8087_store_convert.sv',
     '(request_data[78:64]==0 && request_data[63:0]!=0)', "1'b0"),
    ('raise-D-instead-of-I', 'store_convert', 'palim8087_store_convert.sv',
     'response_exceptions<=1;response_data<=request_invalid_mask', 'response_exceptions<=2;response_data<=request_invalid_mask'),
    ('skip-memory-proposal', 'store_slice', 'palim8087_numeric_slice.sv',
     'state<=STORE_REPORT;', 'state<=saved_store_format==6 ? METADATA : STORE_REPORT;'),
    ('pop-before-memory-acceptance', 'store_slice', 'palim8087_numeric_slice.sv',
     'STORE_DRAIN: if(store_acknowledged)state<=METADATA;',
     'STORE_DRAIN: if(store_acknowledged || saved_store_format==6)state<=METADATA;'),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    args = parser.parse_args()
    fixtures, output = args.fixtures.resolve(), args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('output must be a new directory below build')
    receipt = json.loads((fixtures / 'result.json').read_text())
    assert receipt['passed'], 'baseline regression must pass first'
    for source, expected in receipt['sources_sha256'].items():
        assert sha(fixtures / 'source' / source) == expected, source
        assert sha(ROOT / source) == expected, f'baseline is stale: {source}'
    output.mkdir(parents=True, exist_ok=False)
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = (args.iverilog_bin / ('iverilog'+suffix)).resolve()
    runtime = compiler.with_name('vvp'+suffix)
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    vectors = [line for line in (fixtures / 'stores.hex').read_text().splitlines()
               if (int(line, 16) >> 175) == 6]
    unit_vectors = output / 'bcd-only.hex'
    unit_vectors.write_text('\n'.join(vectors)+'\n', encoding='ascii')

    def run(mutation):
        name, top, filename, old, new = mutation
        folder = output / name
        rtl = folder / 'rtl'
        shutil.copytree(fixtures / 'source/rtl', rtl)
        target = rtl / filename
        text = target.read_text()
        assert text.count(old) == 1, (name, text.count(old))
        target.write_text(text.replace(old, new), encoding='utf-8')
        bench = folder / (top+'_tb.sv')
        shutil.copyfile(fixtures / ('source/sim/'+top+'_tb.sv'), bench)
        binary = folder / 'test.vvp'
        commands = [[str(compiler), '-g2012', '-s', top+'_tb', '-o', str(binary),
                     *map(str, sorted(rtl.glob('*.sv'))), str(bench)]]
        compiled = subprocess.run(commands[0], env=env, capture_output=True, timeout=60)
        (folder / 'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode == 0, (name, compiled.stderr)
        vector_file = unit_vectors if top == 'store_convert' else fixtures / 'store-sequences.hex'
        count = len(vectors) if top == 'store_convert' else receipt['store_sequences']
        commands.append([str(runtime), str(binary), '+vectors='+str(vector_file), '+count='+str(count)])
        if top == 'store_slice':
            commands[-1].append('+decode='+str(fixtures / 'store-decode.hex'))
        simulated = subprocess.run(commands[-1], env=env, capture_output=True, timeout=300)
        log = folder / 'simulate.log'
        log.write_bytes(simulated.stdout+simulated.stderr)
        failure = log.read_text()
        killed = simulated.returncode != 0 and 'FATAL:' in failure and 'timeout' not in failure
        return dict(name=name, source='rtl/'+filename, replace=old, with_text=new,
                    killed=killed, exit_code=simulated.returncode,
                    mutated_source_sha256=sha(target), fixture_sha256=sha(vector_file),
                    log_sha256=sha(log), failure=failure.splitlines()[0] if failure else '', commands=commands)

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, MUTATIONS))
    result = dict(schema='palim8087-bcd-mutations-v1', original_hardware=False,
                  passed=all(row['killed'] for row in results), mutations=results,
                  baseline_receipt_sha256=sha(fixtures / 'result.json'), runner_sha256=sha(Path(__file__)),
                  sources_sha256=receipt['sources_sha256'], tools_sha256={p.name: sha(p) for p in (compiler, runtime)})
    (output / 'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'], mutations=len(results))))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
