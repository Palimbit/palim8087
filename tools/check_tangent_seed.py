# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the rational FPTAN seed, exact square and composed final rounding."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from tangent_seed_reference import cases,rounded_cases
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('new output must be under build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();output.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv',
        'rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/tangent_seed_tb.sv',
        'verification/tangent_seed_reference.py','verification/rounding_reference.py','verification/load_reference.py',
        'tools/check_tangent_seed.py','docs/tangent-seed.md','docs/sources.json']
    for s in sources:
        q=output/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,q)
    rows=list(cases());rounded=list(rounded_cases());assert len(rows)==len(rounded) and 0<len(rows)<=10000
    vectors=output/'seed.hex';packing=output/'rounded.hex'
    vectors.write_bytes(''.join(f'{v:064x}\n' for v in rows).encode('ascii'))
    packing.write_bytes(''.join(f'{v:0480x}\n' for v in rounded).encode('ascii'))
    result=dict(schema='palim8087-tangent-seed-v1',passed=False,original_hardware=False,numeric_FPTAN=False,
        original_rounding_profile=False,original_instruction_timing=False,board_tested=False,vectors=len(rows),
        vector_sha256=sha(vectors),rounded_sha256=sha(packing),sources_sha256={s:sha(output/'source'/s) for s in sources},
        tools_sha256={p.name:sha(p) for p in (compiler,runtime)},steps=[])
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    commands=[('compile',[str(compiler),'-g2012','-Wall','-s','tangent_seed_tb','-o',str(output/'seed.vvp'),
                *[str(output/'source'/s) for s in sources if s.endswith('.sv')]]),
        ('simulate',[str(runtime),str(output/'seed.vvp'),'+vectors='+str(vectors),'+rounded='+str(packing),'+count='+str(len(rows))])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step=dict(name=name,command=command,exit_code=run.returncode,log_sha256=sha(log))
        if name=='simulate':
            match=re.search(rb'PASS tangent seed: (\d+) checks',run.stdout);step['checks']=int(match[1]) if match else 0;passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=result['passed'],checks=result['checks'],vectors=len(rows))))
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
