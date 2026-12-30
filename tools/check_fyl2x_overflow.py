# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay calibrated FYL2X overflow and adjacent finite results through RTL."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_round_c1 import make_record
from probe_fyl2x_normalization_overflow import prediction

RECEIPT = ROOT / 'evidence/fyl2x-normalization-20261213.json'


def archived_inputs():
    evidence = json.loads(RECEIPT.read_bytes())['evidence']
    for label in ('overflow-replay', 'overflow-wide-v2'):
        entry = evidence[label+'/result.json']
        path = Path(entry['path'])
        assert digest(path) == entry['sha256']
        report = json.loads(path.read_bytes())
        assert not report['native_capture'] and digest(path.with_name('plan.json')) == report['plan_sha256']
        assert report['counts']['all'] == report['counts']['total']
        yield from report['results']


def make_rows(records):
    rows = []
    for index, observed in enumerate(records):
        x, y, cw, word, sw, tw = (int(observed[key], 16) for key in ('x', 'y', 'control', 'result', 'sw', 'tag'))
        pc, rc = cw >> 8 & 3, cw >> 10 & 3
        flags, c1 = sw & 63, sw >> 9 & 1
        assert (word,tw,flags,c1) == prediction(x,y,pc,rc,bool(cw&8))
        assert observed['events'] == (['logarithm'] if flags & ~cw and not cw & 128 else [])
        assert observed['saved_control'] == observed['control']
        row = make_record(index, dict(kind='logarithm', group=f"factor/fyl2x/{(x >> 64 & 32767)-16383}",
                                      opcode=0xd9f1,a=x,b=y,cw=cw,pc=pc,rc=rc,prior_c1=(index//3)&1,
                                      expected=word,flags=flags,expected_c1=c1,memory_width=0),
                          dest_indexed=True,pop=True)
        assert row['result_tag'] == tw >> 14
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    rows = make_rows(archived_inputs())
    assert len(rows) == 1584
    old = json.loads(RECEIPT.read_bytes())['evidence']['sequencer-v4/rows.json']
    prior_path = Path(old['path'])
    assert digest(prior_path) == old['sha256']
    previous = json.loads(prior_path.read_bytes())
    out.mkdir(parents=True)
    (out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    files = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT/'rtl').glob('*.sv'))]
    files += [PRODUCER,'rtl/experimental/palim8087_fyl2x_power_two.sv','sim/round_c1_tb.sv']
    hashes = source_hashes([*files,'tools/check_fyl2x_overflow.py','tools/check_log_tiny_normal.py',
                            'tools/probe_fyl2x_normalization_overflow.py'])
    iv = args.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    env = dict(os.environ,PATH=str(iv.parent)+os.pathsep+os.environ.get('PATH',''))
    producer = (ROOT/PRODUCER).read_text(encoding='ascii')
    old = "rounded_exponent[14:0]-15'h6000"
    assert producer.count(old) == 1
    altered = out/'wrong-wrap.sv'
    altered.write_text(producer.replace(old, "rounded_exponent[14:0]-15'h6001"),
                       encoding='ascii',newline='\n')
    changed = [str(altered) if f==PRODUCER else f for f in files]
    witness = next(r for r in rows if r['flags']&8 and not r['cw']&8)
    steps = [run_case(out,'wrong-wrap',[witness],iv,env,changed,c1=False,factors=True,failure=b'exact destination')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        tests = [('overflow',rows,True),('overflow-c1-off',rows,False),('normal-regression',previous,True)]
        runs = [pool.submit(run_case,out,label,data,iv,env,files,c1=c1,factors=True) for label,data,c1 in tests]
        for task in runs:
            step=task.result()
            steps.append(step)
            print(step['label'],step['cases'],step['checks'],flush=True)
    assert source_hashes(hashes)==hashes
    report = dict(schema='palim8087-fyl2x-overflow-sequencer-v1',passed=True,sources_sha256=hashes,
                  archive_receipt_sha256=digest(RECEIPT),rows_sha256=digest(out/'rows.json'),steps=steps)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')


if __name__ == '__main__':
    main()
