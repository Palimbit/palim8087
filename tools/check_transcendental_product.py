# SPDX-License-Identifier: GPL-3.0-or-later
"""Check exact 64x64 significand products and their transaction protocol."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path

from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from transcendental_product_reference import cases

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    if not is_build_output(output,ROOT) or output.exists():parser.error('output must be a new directory below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();output.mkdir(parents=True,exist_ok=False)
    sources=['rtl/palim8087_transcendental_product.sv','sim/transcendental_product_tb.sv',
             'verification/transcendental_product_reference.py','tools/check_transcendental_product.py','tools/build_storage.py',
             'docs/transcendental-product.md','docs/sources.json']
    for s in sources:
        target=output/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    rows=list(cases());assert 0<len(rows)<=30000;fixture=output/'products.hex'
    fixture.write_bytes(''.join(f'{v:064x}\n' for v in rows).encode('ascii'))
    result=dict(schema='palim8087-transcendental-product-v1',passed=False,original_hardware=False,numeric_FPTAN=False,
        original_instruction_timing=False,board_tested=False,vectors=len(rows),vector_sha256=sha(fixture),
        sources_sha256={s:sha(output/'source'/s) for s in sources},tools_sha256={p.name:sha(p) for p in (compiler,runtime)},steps=[])
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    commands=[('version',[str(compiler),'-V']),
        ('compile',[str(compiler),'-g2012','-Wall','-s','transcendental_product_tb','-o',str(output/'product.vvp'),
                    *[str(output/'source'/s) for s in sources if s.endswith('.sv')]]),
        ('simulate',[str(runtime),str(output/'product.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step=dict(name=name,command=command,exit_code=run.returncode,log_sha256=sha(log))
        if name=='simulate':
            match=re.search(rb'PASS transcendental product: (\d+) checks',run.stdout)
            step['checks']=int(match[1]) if match else 0;passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=result['passed'],checks=result['checks'],vectors=len(rows))))
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
