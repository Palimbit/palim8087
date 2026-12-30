# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay E8087-calibrated FYL2X normalization through the numeric sequencer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_round_c1 import make_record
from probe_fyl2x_normalization import predict


def load_capture(path):
    report = json.loads(path.read_bytes())
    assert report['schema'] == 'palim8087-fyl2x-normalization-v1'
    assert report['passed'] and not report['native_capture']
    assert digest(path.with_name('plan.json')) == report['plan_sha256']
    assert source_hashes(report['source_sha256']) == report['source_sha256']
    assert all(r['matched'] for r in report['results'])
    return report['results']


def make_rows(records):
    rows = []
    for i, record in enumerate(records):
        x,y,cw,word,sw = (int(record[k],16) for k in ('x','y','control','result','sw'))
        flags, c1 = sw & 63, sw >> 9 & 1
        assert (word, flags, record['tag'], c1) == predict(x,y,cw)
        row = make_record(i, dict(kind='logarithm', group=f"factor/fyl2x/{record['exponent']}",
                                  opcode=0xd9f1, a=x, b=y, cw=cw, pc=cw>>8&3, rc=cw>>10&3,
                                  prior_c1=(i//3)&1, expected=word, flags=flags, expected_c1=c1,
                                  memory_width=0), dest_indexed=True, pop=True)
        assert row['result_tag'] == int(record['tag'],16) >> 14
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'edge-rows', 'output', 'iverilog-bin'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    records = load_capture(args.reference)
    rows = make_rows(records)
    receipt = json.loads((ROOT/'evidence/log-edge-20261213.json').read_bytes())['evidence']
    assert digest(args.edge_rows) == receipt['sequencer/rows.json']['sha256']
    previous = json.loads(args.edge_rows.read_bytes())
    out.mkdir(parents=True)
    (out/'rows.json').write_text(json.dumps(rows, indent=2)+'\n', encoding='ascii', newline='\n')
    files = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT/'rtl').glob('*.sv'))]
    files += [PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    hashes = source_hashes([*files, 'tools/check_fyl2x_normalization.py',
                            'tools/check_log_tiny_normal.py', 'verification/fyl2x_normalization_reference.py'])
    iv = args.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent)+os.pathsep+os.environ.get('PATH',''))
    old_witness = next(row for row in rows if row['a']>>64==16390 and row['cw']&63==63)
    steps = [run_case(out, 'disabled', [old_witness], iv, env, files, c1=False, failure=b'final response')]
    mutated = (ROOT/PRODUCER).read_text(encoding='ascii')
    assert mutated.count('aligned_fraction[0] | align_sticky') == 1
    altered = out/'omit-sticky.sv'
    altered.write_text(mutated.replace('aligned_fraction[0] | align_sticky','aligned_fraction[0]'),
                       encoding='ascii',newline='\n')
    changed = [str(altered) if f==PRODUCER else f for f in files]
    witness = next(r for r in rows if r['cw']&63==63 and predict(r['a'],r['b'],r['cw'],sticky=False)[0]!=r['result'])
    steps.append(run_case(out, 'missing-sticky', [witness], iv, env, changed, factors=True, c1=False,
                          failure=b'exact destination'))
    with ThreadPoolExecutor(max_workers=3) as pool:
        tests = [('normalization',rows,True),('normalization-c1-off',rows,False),('edge-regression',previous,True)]
        runs = [pool.submit(run_case,out,label,v,iv,env,files,factors=True,c1=c1) for label,v,c1 in tests]
        for task in runs:
            step=task.result()
            steps.append(step)
            print(step['label'],step['cases'],step['checks'],flush=True)
    assert source_hashes(hashes)==hashes
    report=dict(schema='palim8087-fyl2x-normalization-sequencer-v1', passed=True,
                reference_sha256=digest(args.reference), edge_rows_sha256=digest(args.edge_rows),
                rows_sha256=digest(out/'rows.json'), sources_sha256=hashes, steps=steps)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n', encoding='ascii',newline='\n')


if __name__ == '__main__':
    main()

