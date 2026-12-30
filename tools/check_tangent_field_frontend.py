# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the integrated literal preparation chain and explicit control capture."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from tangent_field_frontend_reference import cases,certificate


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--verilator-bin',type=Path,required=True)
    p.add_argument('--runtime-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be a new directory below build')
    out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_tangent_field_frontend.sv','rtl/experimental/palim8087_square_x_fields.sv',
        'rtl/experimental/palim8087_cordic_reduce.sv','rtl/palim8087_transcendental_product.sv',
        'sim/tangent_field_frontend_tb.sv','verification/tangent_field_frontend_reference.py',
        'verification/square_x_fields_reference.py','verification/tangent_frontend_reference.py',
        'verification/cordic_reduce_reference.py','verification/tangent_reference.py','verification/tangent_seed_reference.py',
        'verification/constant_reference.py','verification/load_reference.py','verification/rounding_reference.py',
        'tools/check_tangent_field_frontend.py']
    for f in sources:
        target=out/'source'/f;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,target)
    rows=list(cases());assert len(rows)<20000;fixture=out/'frames.hex'
    fixture.write_bytes(''.join(f'{v:080x}\n' for v in rows).encode())
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    sv=[out/'source'/f for f in sources[:4]];bench=out/'source'/sources[4]
    def run(name,cmd):
        r=subprocess.run([str(v) for v in cmd],env=env,capture_output=True,timeout=90)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in cmd],exit_code=r.returncode,log_sha256=sha(log))
    steps={}
    r,steps['lint']=run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_tangent_field_frontend',*sv]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','tangent_field_frontend_tb','-o',out/'chain.vvp',*sv,bench]);assert r.returncode==0
    r,steps['simulate']=run('simulate',[runtime,out/'chain.vvp','+vectors='+str(fixture),'+count='+str(len(rows))])
    match=re.search(rb'PASS tangent field frontend: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    faults={
        'force-normal-leading-bit':('                            fraction<=reduced[66:3];',"                            fraction<=reduced[66:3]|64'h8000000000000000;"),
        'round-residual-copy':('                            fraction<=reduced[66:3];',"                            fraction<=reduced[66:3]+{63'd0,reduced[2]};"),
        'live-carry-after-capture':('.request_carry_in(carry_in)', '.request_carry_in(request_carry_in)'),
        'wrong-Y-scale':("response_y<={triple,2'b00}","response_y<={2'b00,triple}"),
        'leak-X-low-fields':("response_x<={1'b0,fields_x,3'b000}","response_x<={1'b0,fields_x,fields_grs}"),
        'reject-zero-copied-fraction':('reduce_bad || reduced[67]',"reduce_bad || reduced[67] || reduced[66:3]==0"),
        'product-sticky-XOR':('|product[61:0]','^product[61:0]'),
    }
    text=sv[0].read_text();killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==(2 if name=='product-sticky-XOR' else 1),name
        mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','tangent_field_frontend_tb','-o',out/(name+'.vvp'),mutated,*sv[1:],bench]);assert r.returncode==0
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and (b'field frontend result' in r.stdout or b'enabled service count' in r.stdout),name
        killed[name]=meta
    result=dict(schema='palim8087-tangent-field-frontend-v1',passed=True,vectors=len(rows),RTL_checks=int(match[1]),
        steps=steps,detected_faults=killed,mathematical_certificate=certificate(),fixture_sha256=sha(fixture),
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},original_hardware=False,
        original_controls_qualified=False,architectural_numeric_FPTAN_enabled=False,original_instruction_timing=False,
        limitation='Literal preparation and explicit low-field hypotheses; mathematical inverse certificate is not RTL inverse coverage or native bits.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=True,vectors=len(rows),RTL_checks=int(match[1]),faults_detected=len(killed),
        mathematical_error_units=result['mathematical_certificate']['maximum_error_units_2minus64'])))


if __name__=='__main__':main()
