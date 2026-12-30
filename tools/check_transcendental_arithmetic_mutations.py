# SPDX-License-Identifier: GPL-3.0-or-later
"""Inject carry, tail, scaling and handshake faults into isolated arithmetic."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PRODUCT='rtl/palim8087_transcendental_product.sv';SEED='rtl/experimental/palim8087_tangent_seed.sv'
REDUCE='rtl/experimental/palim8087_cordic_reduce.sv';FRONTEND='rtl/experimental/palim8087_tangent_frontend.sv'
MUTATIONS=[
 ('truncate-triple',PRODUCT,'triple<=sum;',"triple<={2'd0,sum[63:0]};"),
 ('lose-high-product-carry',PRODUCT,'accumulator<={sum,accumulator[63:2]};',"accumulator<={2'd0,sum[63:0],accumulator[63:2]};"),
 ('wrong-radix-digit',PRODUCT,'case(accumulator[1:0])','case(accumulator[3:2])'),
 ('omit-final-digit',PRODUCT,'digit_index==31','digit_index==30'),
 ('live-multiplicand',PRODUCT,"2'd1:digit_product={2'd0,multiplicand};","2'd1:digit_product={2'd0,request_a};"),
 ('ignore-product-pause',PRODUCT,'else if(working && step_enable)','else if(working)'),
 ('block-paused-drain',PRODUCT,'if(pending && response_ready)','if(pending && response_ready && step_enable)'),
 ('gate-product-reset',PRODUCT,'if(initialize)begin','if(initialize && step_enable)begin'),
 ('omit-subtraction-borrow',SEED,"-quotient-{67'd0,discarded}",'-quotient'),
 ('lose-coordinate-sticky',SEED,"x_floor | {67'd0,discarded}",'x_floor'),
 ('wrong-square-scale',SEED,"8'(18'sd61-(exponent<<<1))","8'(18'sd60-(exponent<<<1))"),
 ('omit-Y-double-term',SEED,"triple={2'd0,significand}+{1'b0,significand,1'b0};","triple={2'd0,significand};"),
 ('wrong-Y-exponent',SEED,'response_y_exponent<=exponent;',"response_y_exponent<=exponent-18'sd1;"),
 ('live-seed-input',SEED,"triple={2'd0,significand}+{1'b0,significand,1'b0};",
  "triple={2'd0,request_residual[63:0]}+{1'b0,request_residual[63:0],1'b0};"),
 ('child-runs-while-paused',SEED,'.step_enable(step_enable)',".step_enable(1'b1)"),
 ('lose-child-reply-while-paused',SEED,'.response_ready(state==WAIT_PRODUCT && step_enable)', '.response_ready(state==WAIT_PRODUCT)'),
]
def cordic_mutations():
 sys.path.insert(0,str(ROOT/'verification'))
 from cordic_reduce_reference import constants
 last=constants()[15]['word']
 return [
 ('reduce-take-equality',REDUCE,'take=residual>threshold;','take=residual>=threshold;'),
 ('reduce-omit-rescaling',REDUCE,'residual<=remaining<<1;','residual<=remaining;'),
 ('reduce-shift-final',REDUCE,'if(index==15)begin residual<=remaining;','if(index==15)begin residual<=remaining<<1;'),
 ('reduce-reverse-decision-order',REDUCE,"decisions[4'(4'd15-index)]",'decisions[index]'),
 ('reduce-ignore-start-index',REDUCE,'index<=request_first_index;','index<=0;'),
 ('reduce-wrong-table-index',REDUCE,'angle_word(index)',"angle_word(4'(index+4'd1))"),
 ('reduce-ignore-pause',REDUCE,'else if(active && step_enable)','else if(active)'),
 ('reduce-gate-reset',REDUCE,'if(initialize)begin','if(initialize && step_enable)begin'),
 ('reduce-admit-overflow',REDUCE,'active<=!request_value[67];pending<=request_value[67];','active<=1;pending<=0;'),
 ('reduce-corrupt-last-constant',REDUCE,f"4'd15:angle_word=67'h{last:017x};",f"4'd15:angle_word=67'h{last^1:017x};"),
 ('frontend-reinterpret-literal-LSB',FRONTEND,'packing_word<=reduced<<1;','packing_word<=reduced;'),
 ('frontend-wrong-pack-anchor',FRONTEND,".request_exponent(-18'sd17)",".request_exponent(-18'sd16)"),
 ('frontend-wrong-first-index',FRONTEND,"first_index<=4'(15'd16382-request_angle[78:64]);","first_index<=4'(15'd16381-request_angle[78:64]);"),
 ('frontend-live-input',FRONTEND,'.request_value(input_word)',".request_value({1'b0,request_angle[63:0],3'd0})"),
 ('frontend-lose-paused-reduction',FRONTEND,'.response_ready(state==REDUCE_WAIT && step_enable)','.response_ready(state==REDUCE_WAIT)'),
 ('frontend-lose-paused-packing',FRONTEND,'.response_ready(state==PACK_WAIT && step_enable)','.response_ready(state==PACK_WAIT)'),
 ('frontend-lose-paused-seed',FRONTEND,'.response_ready(state==SEED_WAIT && step_enable)','.response_ready(state==SEED_WAIT)'),
 ('frontend-gate-child-reset',FRONTEND,'.initialize(initialize),.step_enable(step_enable),.request_valid(state==REDUCE_START)',
  '.initialize(initialize && step_enable),.step_enable(step_enable),.request_valid(state==REDUCE_START)'),
 ]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--product-fixtures',type=Path,required=True);parser.add_argument('--seed-fixtures',type=Path,required=True)
 parser.add_argument('--reduction-fixtures',type=Path);parser.add_argument('--frontend-fixtures',type=Path)
 parser.add_argument('--output',type=Path,required=True);parser.add_argument('--iverilog-bin',type=Path,required=True)
 args=parser.parse_args();output=args.output.resolve()
 if not output.is_relative_to(ROOT/'build'):parser.error('new output must be below build')
 baselines={};folders=[('product',args.product_fixtures.resolve()),('seed',args.seed_fixtures.resolve())]
 if bool(args.reduction_fixtures)!=bool(args.frontend_fixtures):parser.error('both CORDIC fixtures are required together')
 mutations=MUTATIONS
 if args.reduction_fixtures:
  folders += [('reduce',args.reduction_fixtures.resolve()),('frontend',args.frontend_fixtures.resolve())]
  mutations=mutations+cordic_mutations()
 fixture_names={'product':'products.hex','seed':'seed.hex','reduce':'vectors.hex','frontend':'vectors.hex'}
 for kind,folder in folders:
  data=json.loads((folder/'result.json').read_text(encoding='utf-8'));assert data['passed']
  for s,h in data['sources_sha256'].items():
   assert not Path(s).is_absolute() and '..' not in Path(s).parts
   assert sha(ROOT/s)==h and sha(folder/'source'/s)==h,s
  assert sha(folder/fixture_names[kind])==data['vector_sha256']
  if kind=='seed':assert sha(folder/'rounded.hex')==data['rounded_sha256']
  baselines[kind]=(folder,data)
 output.mkdir(parents=True,exist_ok=False)
 shutil.copyfile(Path(__file__),output/'runner.py')
 suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
 env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
 def check(mutation):
  name,source,old,new=mutation;kind={PRODUCT:'product',SEED:'seed',REDUCE:'reduce',FRONTEND:'frontend'}[source];fixtures,data=baselines[kind]
  folder=output/name;folder.mkdir();text=(fixtures/'source'/source).read_text(encoding='utf-8');assert text.count(old)==1,(name,text.count(old))
  mutated=folder/Path(source).name;mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
  top={'product':'transcendental_product_tb','seed':'tangent_seed_tb','reduce':'cordic_reduce_tb','frontend':'tangent_frontend_tb'}[kind]
  rtl=[mutated if s==source else fixtures/'source'/s for s in data['sources_sha256'] if s.startswith('rtl/')]
  command=[str(compiler),'-g2012','-s',top,'-o',str(folder/'test.vvp'),*[str(p) for p in rtl],str(fixtures/'source/sim'/(top+'.sv'))]
  run=subprocess.run(command,env=env,capture_output=True,timeout=60)
  (folder/'compile.log').write_bytes(run.stdout+run.stderr);assert not run.returncode,(name,run.stderr)
  simulate=[str(runtime),str(folder/'test.vvp'),'+vectors='+str(fixtures/fixture_names[kind]),'+count='+str(data['vectors'])]
  if kind=='seed':simulate+=['+rounded='+str(fixtures/'rounded.hex')]
  run=subprocess.run(simulate,env=env,capture_output=True,timeout=300);log=folder/'simulate.log';log.write_bytes(run.stdout+run.stderr)
  failure=log.read_text(encoding='utf-8');return dict(name=name,source=source,replaced=old,with_text=new,
   killed=run.returncode!=0 and 'FATAL:' in failure and 'timeout' not in failure,exit_code=run.returncode,
   failure=failure.splitlines()[0] if failure else '',mutated_source_sha256=sha(mutated),log_sha256=sha(log),commands=[command,simulate])
 with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(check,mutations))
 passed=all(r['killed'] for r in results)
 report=dict(schema='palim8087-transcendental-arithmetic-mutations-v1',passed=passed,mutations=results,
  runner_sha256=sha(Path(__file__)),baselines={k:dict(receipt_sha256=sha(f/'result.json'),sources_sha256=d['sources_sha256']) for k,(f,d) in baselines.items()},
  tools_sha256={p.name:sha(p) for p in (compiler,runtime)})
 (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(dict(passed=passed,mutations=len(results))));return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
