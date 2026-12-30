# SPDX-License-Identifier: GPL-3.0-or-later
"""Check normalized word reduction and the composed experimental frontend."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import cordic_reduce_reference as reduction
import tangent_frontend_reference as frontend
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--kind',choices=['reduce','frontend'],required=True)
 parser.add_argument('--iverilog-bin',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
 args=parser.parse_args();output=args.output.resolve()
 if not output.is_relative_to(ROOT/'build'):parser.error('new output must be below build')
 suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
 assert compiler.is_file() and runtime.is_file();output.mkdir(parents=True,exist_ok=False)
 sources=['rtl/experimental/palim8087_cordic_reduce.sv','rtl/experimental/palim8087_tangent_frontend.sv',
  'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv','rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv',
  'sim/cordic_reduce_tb.sv','sim/tangent_frontend_tb.sv','verification/cordic_reduce_reference.py','verification/tangent_frontend_reference.py',
  'verification/tangent_seed_reference.py','verification/tangent_reference.py','verification/constant_reference.py',
  'verification/rounding_reference.py','verification/load_reference.py','tools/check_cordic_frontend.py',
  'tools/generate_cordic_constants.py','docs/cordic-reduction.md','docs/tangent-seed.md','docs/sources.json']
 for s in sources:
  p=output/'source'/s;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,p)
 assert reduction.table() in (output/'source/rtl/experimental/palim8087_cordic_reduce.sv').read_text(encoding='utf-8')
 model=reduction if args.kind=='reduce' else frontend
 rows=list(model.cases());assert 0<len(rows)<=10000;fixture=output/'vectors.hex'
 width=41 if args.kind=='reduce' else 69;fixture.write_bytes(''.join(f'{v:0{width}x}\n' for v in rows).encode('ascii'))
 certificate=output/'certificate.json'
 certificate.write_text(json.dumps(dict(constants=reduction.constants(),
  reconstruction=frontend.reconstruction_certificate() if args.kind=='frontend' else None),indent=2)+'\n',encoding='utf-8',newline='\n')
 result=dict(schema='palim8087-cordic-frontend-v1',kind=args.kind,passed=False,vectors=len(rows),vector_sha256=sha(fixture),
  certificate_sha256=sha(certificate),sources_sha256={s:sha(output/'source'/s) for s in sources},
  tools_sha256={p.name:sha(p) for p in (compiler,runtime)},original_hardware=False,numeric_FPTAN=False,
  original_rounding_profile=False,original_instruction_timing=False,reconstruction_hardware=False,board_tested=False,steps=[])
 env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
 top='cordic_reduce_tb' if args.kind=='reduce' else 'tangent_frontend_tb'
 commands=[('compile',[str(compiler),'-g2012','-Wall','-s',top,'-o',str(output/'test.vvp'),
  *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim'/(top+'.sv'))]),
  ('simulate',[str(runtime),str(output/'test.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])]
 passed=True
 for name,command in commands:
  run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
  step=dict(name=name,command=command,exit_code=run.returncode,log_sha256=sha(log))
  if name=='simulate':
   match=re.search(rb'PASS (?:cordic reduce|tangent frontend): (\d+) checks',run.stdout);step['checks']=int(match[1]) if match else 0;passed &= bool(match)
  result['steps'].append(step)
  if run.returncode:passed=False;break
 result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
 (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(dict(kind=args.kind,passed=result['passed'],vectors=len(rows),checks=result['checks'])))
 return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
