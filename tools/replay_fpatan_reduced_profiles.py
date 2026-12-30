# SPDX-License-Identifier: GPL-3.0-or-later
"""Requalify the complete R2 FPATAN corpus with the newer reduced and PC64 boundary profiles."""
import argparse,json,os,re,subprocess
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT,pack
from replay_fpatan_p87next_prior import decode
from fpatan_reduced_short_reference import evaluate as short
from fpatan_pc24_middle_reference import evaluate as middle
from fpatan_pc64_gap33_reference import evaluate as frontier
from fpatan_sub33_reference import evaluate as sub33
from fpatan_pc64_sub33_threshold_reference import evaluate as table
from fpatan_pc64_gap31_reference import evaluate as gap31
from fpatan_pc64_general_qualified_reference import evaluate as common
from fpatan_pc64_first_rotation_reference import evaluate as first_rotation
from fpatan_pc64_d14_qualified_reference import evaluate as d14
from fpatan_pc64_fixed_vector_corrected_reference import evaluate as vectoring
from fpatan_reduced_vectoring_pc53_width_reference import evaluate as reduced_vectoring
from fpatan_reduced_no_rotation_extended_reference import evaluate as no_rotation
from fpatan_reduced_underflow_reference import evaluate as reduced_underflow
from fpatan_zero_v2_reference import evaluate as zero_y

WIDTHS=(1,80,80,16,80,2,6,1,3)
def sha(p):return sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('historical','output','iverilog-bin'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--first-rotation',action='store_true')
    p.add_argument('--d14',action='store_true')
    p.add_argument('--vectoring',action='store_true')
    p.add_argument('--reduced-vectoring',action='store_true')
    p.add_argument('--no-rotation',action='store_true')
    p.add_argument('--reduced-underflow',action='store_true')
    p.add_argument('--zero-y',action='store_true')
    p.add_argument('--signed',action='store_true')
    p.add_argument('--raw-special',action='store_true')
    a=p.parse_args(); out=a.output.resolve(); old=a.historical.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    receipt=json.loads((ROOT/'evidence/mister-p87next-fixes-20261203.json').read_bytes()); assert sha(old/'result.json')==receipt['evidence']['previous_fpatan']['sha256']; baseline=json.loads((old/'result.json').read_bytes()); assert baseline['passed'] and sha(old/'vectors.hex')==baseline['fixture_sha256']; rows=(old/'vectors.hex').read_text(encoding='ascii').splitlines(); assert len(rows)==38510
    out.mkdir(parents=True); revised=[]; changes=[]; admitted=0
    for index,line in enumerate(rows):
        k,x,y,cw,result,tag,flags,reject,top=decode(line); pc,rc=cw>>8&3,cw>>10&3; v=short(x,y,pc,rc); kind='short'
        if v is None and pc==0:v=middle(x,y);kind='middle'
        if v is None and pc==3:v=frontier(x,y);kind='pc64-gap33'
        if v is None:v=sub33(x,y,pc);kind='sub33'
        if v is None and pc==3:v=table(x,y);kind='pc64-table'
        if v is None and pc==3:v=gap31(x,y);kind='pc64-gap31'
        if v is None and pc==3:v=common(x,y);kind='pc64-general'
        if v is None and pc==3 and a.first_rotation:v=first_rotation(x,y);kind='pc64-first-rotation'
        if v is None and pc==3 and a.d14:v=d14(x,y);kind='pc64-d14'
        if v is None and pc==3 and a.vectoring:v=vectoring(x,y);kind='pc64-vectoring'
        if v is None and pc in (0,2) and a.reduced_vectoring:v=reduced_vectoring(x,y,pc);kind='reduced-vectoring'
        if v is None and a.no_rotation:
            if pc in (0,2,3) and x==y and 0<x>>64<0x7fff and x&(1<<63):
                v=(0x3ffec90fdaa22168c235,False);kind='equal'
            elif pc==2 or (pc==0 and ((x>>64)-(y>>64))<=23):
                v=no_rotation(x,y,pc);kind='no-rotation'
        expected_tag,expected_flags=0,32
        if v is None and a.reduced_underflow:
            u=reduced_underflow(x,y,pc,rc,cw>>4&1)
            if u is not None:
                expect,expected_flags,tag_word,inc=u
                expected_tag={'3FFF':0,'7FFF':1,'BFFF':2}[tag_word]
                v=(expect,inc);kind='reduced-underflow'
        if v is None and a.zero_y and pc in (0,2,3):
            z=zero_y(x,y)
            if z is not None:
                expect,expected_flags,tag_word,inc=z
                expected_tag={'3FFF':0,'7FFF':1}[tag_word]
                v=(expect,inc);kind='zero-y'
        if v is None and a.signed and pc==3 and (x^y)>>79 and (x>>64&32767)-(y>>64&32767)==64 and (x&((1<<64)-1))==(y&((1<<64)-1))==(1<<63):
            # These 16 historical cases are exact signed 2^-64 with two sign orientations.
            v=(0xbfbf8000000000000000,0);kind='signed-exact-d64'
        if v is not None:
            admitted+=1; expect=v[0]
            if reject:
                assert flags==0; changes.append(dict(index=index,kind=kind,word=f'{expect:020X}',cw=f'{cw:04X}')); line=f'{pack((k,x,y,cw,expect,expected_tag,expected_flags,0,top),WIDTHS):068x}'
            else:assert (result,tag,flags)==(expect,expected_tag,expected_flags),(index,kind,line)
        revised.append(line)
    vec=out/'vectors.hex';vec.write_text('\n'.join(revised)+'\n',encoding='ascii',newline='\n'); rtl=sorted((ROOT/'rtl').rglob('*.sv')); bench=ROOT/'sim/fyl2x_numeric_slice_tb.sv'; files=[*rtl,bench,Path(__file__).resolve()]; hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}; iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');sim=out/'sim.vvp'; cmd=[str(iv),'-g2012','-s','fyl2x_numeric_slice_tb','-Pfyl2x_numeric_slice_tb.FPATAN=1',f'-Pfyl2x_numeric_slice_tb.FPATAN_PC53_FIXED={int(not a.no_rotation)}','-Pfyl2x_numeric_slice_tb.FPATAN_REDUCED_SHORT=1','-Pfyl2x_numeric_slice_tb.FPATAN_PC24_MIDDLE=1','-Pfyl2x_numeric_slice_tb.FPATAN_PC64_GAP33=1','-Pfyl2x_numeric_slice_tb.FPATAN_SUB33=1','-Pfyl2x_numeric_slice_tb.FPATAN_PC64_TABLE=1','-Pfyl2x_numeric_slice_tb.FPATAN_PC64_GAP31=1','-Pfyl2x_numeric_slice_tb.FPATAN_PC64_GENERAL=1',f'-Pfyl2x_numeric_slice_tb.FPATAN_PC64_FIRST_ROTATION={int(a.first_rotation)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_PC64_D14={int(a.d14)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_PC64_VECTORING={int(a.vectoring)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_REDUCED_VECTORING={int(a.reduced_vectoring)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_NO_ROTATION={int(a.no_rotation)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_REDUCED_UNDERFLOW={int(a.reduced_underflow)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_ZERO_Y={int(a.zero_y)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_SIGNED={int(a.signed)}',f'-Pfyl2x_numeric_slice_tb.FPATAN_RAW_SPECIAL={int(a.raw_special)}','-o',str(sim),*map(str,rtl),str(bench)]; p=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(out/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode; p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(len(rows))],env=env,capture_output=True,timeout=3600); raw=p.stdout+p.stderr;(out/'run.log').write_bytes(raw);m=re.search(rb'PASS binary transcendental slice: (\d+) checks, (\d+) vectors',raw);assert not p.returncode and m and int(m[2])==len(rows),raw[-4000:]; sim.unlink(); assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}; report=dict(schema='palim8087-replay-fpatan-reduced-profiles-v1',passed=True,cases=len(rows),checks=int(m[1]),new_admissions=changes,selected_admitted=admitted,unchanged_expectations=len(rows)-len(changes),source_sha256=hashes,baseline_sha256=sha(old/'result.json'),fixture_sha256=sha(vec),original_chip_tested=False,first_rotation=a.first_rotation,d14=a.d14,vectoring=a.vectoring,reduced_vectoring=a.reduced_vectoring,no_rotation=a.no_rotation,reduced_underflow=a.reduced_underflow,zero_y=a.zero_y,signed=a.signed,raw_special=a.raw_special); (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n'); print('historical FPATAN',len(rows),'new admissions',len(changes),'checks',int(m[1]),flush=True)
if __name__=='__main__':main()
