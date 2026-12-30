# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare admitted RTL words to recorded software, and test envelope rejection."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_division_exact_reference import EXACT_FRACTIONS
from f2xm1_short_guard_reference import evaluate
from f2xm1_tiny_interval_reference import LOWER,UPPER
from f2xm1_reference import rank


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','observations','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    prior=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text());inputs=[a.observations]
    fresh=json.loads(a.observations.read_text());assert fresh['capture_checks_passed'] and fresh['admitted_mismatches']==0 and fresh['outside_envelope']==0
    observations=[r for r in prior['results'] if not evaluate(int(r['angle'],16),r['rc'],r['pc'])['unsupported']]
    observations+=[r for r in fresh['results'] if r['modeled']]
    rows=[];admitted=ambiguous=0
    def frame(raw,pc,rc,software=None):
        pred=evaluate(raw,rc,pc);value=raw
        if software is not None:
            if not pred['unsupported']:assert pred['data']==software
            else:assert pred['ambiguous'] and rank(pred['lower'])<=rank(software)<=rank(pred['upper'])
        expected=software if software is not None and not pred['unsupported'] else pred['data']
        for part,width in [(pc,2),(rc,2),(expected,80),(pred['unsupported'],1),(pred['ambiguous'],1),(pred['cycles'],8)]:value=(value<<width)|part
        return value,pred
    for r in observations:
        f,pred=frame(int(r['angle'],16),r['pc'],r['rc'],int(r['result'],16));rows.append(f)
        admitted+=not pred['unsupported'];ambiguous+=pred['ambiguous']
    invalid=set()
    for exponent in [0,1,2,16318,16319,16320,16382,16383,32767]:
        for sig in [0,1,1<<62,1<<63,(1<<64)-1]:
            for sign in [0,1]:
                raw=(sign<<79)|(exponent<<64)|sig
                for pc in range(4):
                    for rc in range(4):
                        pred=evaluate(raw,rc,pc)
                        if pred['unsupported'] and not pred['ambiguous']:invalid.add((raw,pc,rc))
    for raw,pc,rc in sorted(invalid):rows.append(frame(raw,pc,rc)[0])
    for fraction in sorted(EXACT_FRACTIONS):
        for exponent in (2,16319):
            for pc in (0,2,3):
                for rc in range(4):
                    rows.append(frame(exponent << 64 | fraction,pc,rc)[0])
    assert len(rows)<=8192
    fixture=out/'frames.hex';fixture.write_text(''.join(f'{v:044x}\n' for v in rows),encoding='ascii',newline='\n')
    sources=['rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv','rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv',
        'sim/f2xm1_tiny_precision_envelope_tb.sv','tools/check_f2xm1_tiny_precision.py','verification/f2xm1_tiny_interval_reference.py','verification/f2xm1_tiny_precision_reference.py','verification/f2xm1_reference.py',
        'verification/f2xm1_short_guard_reference.py','verification/f2xm1_division_exact_reference.py',
        'verification/f2xm1_masked_grid_reference.py','verification/f2xm1_nearest_divisor_reference.py',
        'verification/f2xm1_full_directed_reference.py','verification/f2xm1_full_masked_reference.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    text=(ROOT/sources[0]).read_text();assert f"72'h{UPPER:018x}" in text and LOWER==UPPER-1
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','');env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    rtl=[out/'source'/f for f in sources[:3]];bench=out/'source'/sources[3];steps={}
    def run(name,command):
        r=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in command],exit_code=r.returncode,log_sha256=sha(log))
    r,steps['lint']=run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_f2xm1_tiny_precision_envelope',*rtl]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','f2xm1_tiny_precision_envelope_tb','-o',out/'envelope.vvp',*rtl,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['simulate']=run('simulate',[runtime,out/'envelope.vvp','+vectors='+str(fixture),'+count='+str(len(rows))]);match=re.search(rb'PASS F2XM1 tiny precision envelope: (\d+) checks',r.stdout)
    assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    faults={
        'shift-coefficient':("72'hb17217f7d1cf79abc9","72'hb17217f7d1cf79abca"),
        'accept-ambiguity':('response_unsupported<=blocked_masked || ambiguous;','response_unsupported<=blocked_masked;'),
        'lose-zero-sign':('response_data<=request_data;','response_data<=0;'),
        'ignore-rounding':('rounding<=request_rounding;','rounding<=0;'),
        'wrong-exponent':("-(low_product[135] ? 16'd0 : 16'd1)","-(low_product[135] ? 16'd0 : 16'd0)"),
        'live-input':('.request_a(fraction)','.request_a(request_data[63:0])'),
        'lose-low-product':("{product,8'd0}+{64'd0,interval_correction}","{product,8'd0}"),
        'uncanceled-child':('.clk(clk),.initialize(initialize),.step_enable(step_enable)', '.clk(clk),.initialize(initialize && !working),.step_enable(step_enable)'),
        'ignore-precision':('precision<=request_precision;','precision<=3;'),
        'drop-PC24-sticky':('|word_value[108:0]',"1'b0"),
        'wrong-cut-position':("word_value[135:109],108'd0,|word_value[108:0]","word_value[135:108],107'd0,|word_value[107:0]"),
        'ignore-exact-divisor':(' || could_divide_exactly;', ';'),
        'old-domain-limit':('request_data[78:64]>16319','request_data[78:64]>16318'),
    };killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==1,(name,text.count(old));path=out/(name+'.sv');path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','f2xm1_tiny_precision_envelope_tb','-o',out/(name+'.vvp'),path,*rtl[1:],bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and any(v in r.stdout for v in [b'F2XM1 envelope result',b'recovery timeout',b'recovery data',b'response timeout',b'enabled service count']),name
        killed[name]=meta
    result=dict(schema='palim8087-f2xm1-tiny-envelope-RTL-v1',passed=True,software_observations=len(observations),admitted_software=admitted,ambiguous_software=ambiguous,
        own_rejected_domain_vectors=len(invalid),vectors=len(rows),RTL_checks=int(match[1]),detected_faults=killed,steps=steps,fixture_sha256=sha(fixture),
        input_receipts_sha256={str(v):sha(v) for v in [ROOT/'evidence/f2xm1-reference.json',*inputs]},
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},maximum_enabled_service_edges=36,
        native_capture=False,instruction_F2XM1_enabled=False,original_controls_qualified=False,original_instruction_timing=False,
        limitation='Data-only normal-output software envelope, PC0/2/3 tiny software domain biased2..16319.72-bit endpoints are fitted proxies below mathematical ln2, not native constants or datapath width. Ambiguity rejects, no architectural flags/stack/ISA integration.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','software_observations','admitted_software','ambiguous_software','vectors','RTL_checks']}))


if __name__=='__main__':main()
