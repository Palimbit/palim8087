# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the explicit square-to-X field contract, never original control bits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from square_x_fields_reference import cases


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True)
    p.add_argument('--verilator-bin',type=Path,required=True)
    p.add_argument('--runtime-bin',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be a new directory below build')
    out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_square_x_fields.sv','sim/square_x_fields_tb.sv',
        'verification/square_x_fields_reference.py','tools/check_square_x_fields.py']
    for name in sources:
        target=out/'source'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    fixture=out/'fields.hex';rows=list(cases());assert len(rows)<100000
    fixture.write_bytes(''.join(f'{v:054x}\n' for v in rows).encode())
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe')
    lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    top=out/'source'/sources[0];bench=out/'source'/sources[1]
    def run(name,command):
        r=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=90)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in command],exit_code=r.returncode,log_sha256=sha(log))
    steps={}
    r,steps['lint']=run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_square_x_fields',top]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','square_x_fields_tb','-o',out/'fields.vvp',top,bench]);assert r.returncode==0
    sim=[runtime,out/'fields.vvp','+vectors='+str(fixture),'+count='+str(len(rows))]
    r,steps['simulate']=run('simulate',sim)
    match=re.search(rb'PASS square X fields: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    checks=int(match[1]);text=top.read_text()
    faults={
        'force-carry-one':('{66\'d0,carry_in}',"67'd1"),
        'drop-sum-tail':("{64'hc000000000000000,sum_grs}","{64'hc000000000000000,3'b000}"),
        'drop-B-tail':('{fraction,b_grs}',"{fraction,3'b000}"),
        'wrong-fraction-field':('request_square_word[66:3]','request_square_word[65:2]'),
        'omit-second-shift':('SHIFT_SECOND:begin fraction<=fraction>>shift_count;','SHIFT_SECOND:begin fraction<=fraction;'),
        'wrap-doubled-shift-count':('SHIFT_FIRST:begin fraction<=fraction>>shift_count;state<=SHIFT_SECOND;end\n                    SHIFT_SECOND:begin fraction<=fraction>>shift_count;',
            'SHIFT_FIRST:begin fraction<=fraction>>(shift_count<<1);state<=SHIFT_SECOND;end\n                    SHIFT_SECOND:begin fraction<=fraction;'),
    }
    killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==1,name
        mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8')
        r,compile_meta=run(name+'-compile',[compiler,'-g2012','-s','square_x_fields_tb','-o',out/(name+'.vvp'),mutated,bench]);assert r.returncode==0
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and b'field result' in r.stdout,name
        killed[name]=meta
    result=dict(schema='palim8087-square-X-fields-v1',passed=True,vectors=len(rows),RTL_checks=checks,
        steps=steps,detected_faults=killed,strict_lint_passed=True,
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        fixture_sha256=sha(fixture),tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},
        original_hardware=False,architectural_numeric_FPTAN_enabled=False,original_controls_qualified=False,
        original_instruction_timing=False,
        limitation='Explicit fraction shifts and literal low-bit subtractor fields, not decoded 8087 controls or arithmetic on independent sticky intervals.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=True,vectors=len(rows),RTL_checks=checks,faults_detected=len(killed))))


if __name__=='__main__':main()
