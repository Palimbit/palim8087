# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare experimental RTL directly to recorded E8087 X/Y, plus protocol checks."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_software_candidate_reference import OFFSETS
from fptan_extended_reference import evaluate
from fptan_reconstruction_reference import angle_words
from build_storage import is_build_output


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load_boundary_capture(path):
    report=json.loads(path.read_bytes())
    if report['schema']!='palim8087-fptan-boundaries-v1' or report['native_capture']:
        raise ValueError('expected FPTAN boundary observations from E8087')
    rows=report['results']
    requests=[{key: row[key] for key in ('angle','cw','family')} for row in rows]
    frozen=json.dumps(requests,separators=(',',':'),sort_keys=True).encode('ascii')
    keys={(row['angle'],row['cw']) for row in rows}
    if not rows or len(keys)!=len(rows) or hashlib.sha256(frozen).hexdigest()!=report['plan_sha256']:
        raise ValueError('invalid FPTAN boundary observation plan')
    return rows


def frame(raw,software=None):
    try:predicted=evaluate(raw,True)
    except ValueError:
        if software is not None:raise AssertionError('software input rejected')
        return (raw<<185)|(1<<8),0
    if software is not None:
        assert (predicted['x'],predicted['y'])==(software['x'],software['y'])
        x,y=int(software['x'],16),int(software['y'],16)
    else:x,y=int(predicted['x'],16),int(predicted['y'],16)
    route=predicted['route'];q=int(predicted.get('decisions','0'),16)
    if route in ['zero','tiny'] or (route=='small' and 16383-(raw>>64)>=64):cycles=0
    elif route=='small':cycles=37+int(3*(raw&((1<<64)-1))>=1<<65)
    else:
        steps=16-(16382-(raw>>64));initial_y=12*int(predicted['copied_fraction'],16)
        cycles=steps+53+int(q==0 and initial_y>=1<<67)
    value=raw
    for part,width in [(x,80),(y,80),(q,16),(0,1),(cycles,8)]:value=(value<<width)|part
    return value,cycles


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--tiny-observations',type=Path,default=ROOT/'evidence/fptan-tiny-observations.json')
    p.add_argument('--zero-observations',type=Path,default=ROOT/'evidence/fptan-zero-observations.json')
    p.add_argument('--boundary-observations',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():p.error('new directory under build required')
    out.mkdir(parents=True)
    files=['evidence/e8087-numerics.json','evidence/e8087-reconstruction-comparison.json','evidence/e8087-constant-isolation.json','evidence/e8087-software-candidate.json']
    data=[json.loads((ROOT/f).read_text(encoding='utf-8')) for f in files]
    observations=data[0]['results']+data[1]['fresh_results']+data[2]['observations']+data[3]['fresh_results']
    assert len(observations)==5954
    tiny=json.loads(a.tiny_observations.read_text(encoding='utf-8'));assert tiny['checks_passed'] and tiny['cases']==1648
    observations+=tiny['results']
    zeros=json.loads(a.zero_observations.read_text(encoding='utf-8'));assert zeros['checks_passed'] and zeros['cases']==192
    observations+=zeros['results']
    boundaries=load_boundary_capture(a.boundary_observations) if a.boundary_observations else []
    observations+=boundaries
    rows=[];cycles=[]
    for row in observations:
        f,c=frame(int(row['angle'],16),row);rows.append(f);cycles.append(c)
    # Own structural contract, not 48900 additional software observations.
    for exponent in range(1,16301):
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:rows.append(frame((exponent<<64)|sig)[0])
    invalid=set()
    for exponent in [0,1,16300,16301,16382,16383,32767]:
        for sig in [0,1,1<<62,1<<63,(1<<64)-1]:
            for sign in [0,1]:
                raw=(sign<<79)|(exponent<<64)|sig
                try:evaluate(raw)
                except ValueError:invalid.add(raw)
    invalid.add(0x3FFEC90FDAA22168C235)
    for raw in sorted(invalid):rows.append(frame(raw)[0])
    sources=['rtl/experimental/palim8087_fptan_software_profile.sv','rtl/palim8087_transcendental_product.sv',
        'sim/fptan_software_profile_tb.sv','tools/check_fptan_software_profile_rtl.py',
        'verification/fptan_extended_reference.py','verification/fptan_software_candidate_reference.py','verification/fptan_constant_isolation_reference.py',
        'verification/fptan_reconstruction_reference.py','verification/cordic_reduce_reference.py',
        'verification/constant_reference.py','verification/tangent_seed_reference.py','verification/tangent_reference.py',
        'verification/rounding_reference.py','verification/load_reference.py','tools/probe_fptan_boundaries.py','tools/build_storage.py']
    for f in sources:
        target=out/'source'/f;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,target)
    text=(ROOT/sources[0]).read_text(encoding='utf-8')
    for i,base in enumerate(angle_words('floor67')):
        assert f"4'd{i}:angle_word=67'h{base+OFFSETS[i]:017x};" in text,('constant generation',i)
    fixture=out/'frames.hex';fixture.write_text(''.join(f'{row:068x}\n' for row in rows),encoding='ascii',newline='\n')
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    sv=[out/'source'/f for f in sources[:2]];bench=out/'source'/sources[2];steps={}
    def run(name,command):
        r=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=90)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in command],exit_code=r.returncode,log_sha256=sha(log))
    r,steps['lint']=run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_fptan_software_profile',*sv]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','fptan_software_profile_tb','-o',out/'profile.vvp',*sv,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['simulate']=run('simulate',[runtime,out/'profile.vvp','+vectors='+str(fixture),'+count='+str(len(rows))])
    match=re.search(rb'PASS FPTAN software profile: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    faults={
        'wrong-atan-half':("4'd1:angle_word=67'h76b19c1586ed3da2c;","4'd1:angle_word=67'h76b19c1586ed3da2b;"),
        'strict-reduction':('wire take=residual>=threshold;','wire take=residual>threshold;'),
        'omit-seed-borrow':("-scaled_product-64'd1","-scaled_product"),
        'extra-inverse-decrement':("-(y>>x_distance)","-(y>>x_distance)-68'd1"),
        'updated-X-in-Y':("({1'b0,x,3'b000}>>old_x_distance)","({1'b0,next_x_word[66:3],3'b000}>>old_x_distance)"),
        'force-low-X-shift-bit':('(y>>x_distance)',"((y>>x_distance)|68'd1)"),
        'live-product-input':('.request_a(fraction)','.request_a(request_angle[63:0])'),
        'increment-final-Y':("biased_y[14:0],y[66:3]","biased_y[14:0],(y[66:3]+{63'd0,|y[2:0]})"),
        'old-exponent-limit':("request_angle[78:64]>=15'd1 &&","request_angle[78:64]>=15'd16301 &&"),
        'accept-exponent-zero':("request_angle[78:64]>=15'd1 &&","request_angle[78:64]>=15'd0 &&"),
        'lose-tiny-Y':('response_y<=request_angle;pending<=1;','response_y<=0;pending<=1;'),
        'lose-zero-sign':("response_y<={request_angle[79],79'd0};","response_y<=80'd0;"),
    }
    killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==1,(name,text.count(old))
        mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','fptan_software_profile_tb','-o',out/(name+'.vvp'),mutated,sv[1],bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and (b'FPTAN software-profile result' in r.stdout or b'enabled service count' in r.stdout),name
        killed[name]=meta
    for filename,digest in data[0]['delivery_sha256'].items():assert sha(Path(os.environ.get('PALIM8087_PCS86_DELIVERY','palim8087-pruebas-PCS86-20261029'))/filename)==digest
    result=dict(schema='palim8087-fptan-software-profile-rtl-v1',passed=True,software_observations=len(observations),
        own_exponent_contract_vectors=48900,tiny_software_observations=tiny['cases'],tiny_observations_sha256=sha(a.tiny_observations),
        zero_software_observations=zeros['cases'],zero_observations_sha256=sha(a.zero_observations),
        rejected_domain_vectors=len(invalid),vectors=len(rows),RTL_checks=int(match[1]),steps=steps,detected_faults=killed,
        boundary_observations=len(boundaries),
        boundary_observations_sha256=sha(a.boundary_observations) if a.boundary_observations else None,
        maximum_service_edges=max(cycles),fixture_sha256=sha(fixture),input_receipts_sha256={f:sha(ROOT/f) for f in files},
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},native_capture=False,original_controls_qualified=False,
        architectural_numeric_FPTAN_enabled=False,exception_behavior_qualified=False,original_instruction_timing=False,
        limitation='Software-constrained experimental RTL. X/Y expected bytes come directly from recorded E8087 outputs; Q and service counts use own model/contract. No hardware conformance, exceptions or timing claim.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,software_observations=len(observations),rejected_domains=len(invalid),RTL_checks=int(match[1]),faults=len(killed),maximum_service_edges=max(cycles))))


if __name__=='__main__':main()
