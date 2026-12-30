# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the first PC64 rotation producer, sequencer, and existing PC64 path."""
import argparse,json,os,re,subprocess
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_first_rotation_reference import evaluate,raw_quotient,residue,ANGLE,J,MASK


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','archive','words','holdout','cuts','cuts-final','prior-unit','prior-sequencer','iverilog-bin','output'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    scout,archive,words,holdout=(json.loads(getattr(a,k).read_bytes()) for k in ('scout','archive','words','holdout'))
    assert holdout['passed'] and not holdout['failures']
    rows=[];unit=[]
    def add(x,y,cw,c1,actual,group):
        assert evaluate(x,y)==(actual,False),(hex(x),hex(y),hex(actual),evaluate(x,y))
        unit.append((x&MASK,y&MASK,actual))
        rows.append(make_record(len(rows),dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=3,rc=cw>>10&3,
                    cw=cw,prior_c1=c1,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True))
    # Reconstruct real captured alignment; do not just compare the result.
    assert len(words['results'])==889 and words['counts']=={'matched':889}
    for r in words['results']:
        x,y=(int(r[k],16)&MASK for k in ('x','y'));w=r['words'];aligned=(int(w['aligned_residue'],16)<<3)|(w['aligned_tail']>>5)
        assert (int(w['angle_word'],16)<<3)|(w['angle_tail']>>5)==ANGLE
        assert residue(raw_quotient(x,y))[2]==aligned,(r,hex(aligned))
    for source,items in (('archive',archive['results']),('scout',scout['results']),('holdout',holdout['results'])):
        for r in items:
            x,y=(int(r[k],16) for k in ('x','y'))
            if (x>>64)-(y>>64)!=15 or (x&MASK)>(y&MASK):continue
            assert r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            add(x,y,int(r['control'],16),len(rows)%2,int(r['result'],16),source+'/'+r['family'])
    for r in holdout['seeded']:
        assert r['fields_match'] and r['c1_match']
        add(r['a'],r['b'],r['cw'],r['prior_c1'],r['expected'],r['group'])
    cut_rows=[]
    for path in (a.cuts,a.cuts_final):
        capture=json.loads(path.read_bytes())
        assert len(capture['results'])==192
        for r in capture['results']:
            x,y=(int(r[k],16) for k in ('x','y'));actual=int(r['result'],16)
            assert r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            add(x,y,int(r['control'],16),len(rows)%2,actual,'directed/'+r['family'])
            cut_rows.append(r)
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    unitfile=out/'unit.hex';unitfile.write_text(''.join(f'{x:016x}{y:016x}{v:020x}\n' for x,y,v in unit),encoding='ascii',newline='\n')
    seq=out/'vectors.hex';write_fixture(seq,rows);one=out/'witness.hex';write_fixture(one,rows[:1])
    witness_files=[]
    for family in ('square','product'):
        r=next(r for r in cut_rows if r['family']==family and ((family=='square' and r['result']!=r.get('even')) or
               (family=='product' and r['result']!=r.get('full',r['predicted']))))
        w=out/(family+'-negative.hex');x,y=(int(r[k],16)&MASK for k in ('x','y'))
        w.write_text(f'{x:016x}{y:016x}{int(r["result"],16):020x}\n',encoding='ascii');witness_files.append(w)
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']
    producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';benches={name:ROOT/'sim'/f'{name}.sv' for name in ('fpatan_pc64_first_rotation_tb','fpatan_pc64_general_tb','round_c1_tb')}
    iu=json.loads(a.prior_unit.read_bytes());sq=json.loads(a.prior_sequencer.read_bytes());uv=a.prior_unit.with_name('vectors.hex');sv=a.prior_sequencer.with_name('vectors.hex')
    assert iu['passed'] and sq['passed'] and sha(uv)==iu['fixture_sha256'] and sha(sv)==sq['fixture_sha256']
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1']
    plans=[('unit-first','fpatan_pc64_first_rotation_tb',unitfile,len(unit),[],False),('unit-prior','fpatan_pc64_general_tb',uv,iu['cases'],[],False),
           ('sequencer','round_c1_tb',seq,len(rows),params+['-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1'],False),
           ('sequencer-c1-off','round_c1_tb',seq,len(rows),params+['-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1','-Pround_c1_tb.ENABLED=0'],False),
           ('prior-active','round_c1_tb',sv,sq['rows'],params+['-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1'],False),
           ('disabled-negative','round_c1_tb',one,1,params,True),
           ('square-negative','fpatan_pc64_first_rotation_tb',witness_files[0],1,[],True),
           ('product-negative','fpatan_pc64_first_rotation_tb',witness_files[1],1,[],True)]
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    tests=[];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in [*rtl,*benches.values(),Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_first_rotation_reference.py']}
    for name,top,vec,count,opts,negative in plans:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top=='round_c1_tb' else [producer]
        if name in ('square-negative','product-negative'):
            mutated=folder/producer.name;src=producer.read_text()
            if name=='square-negative':
                old="product_multiplicand=raw_shift ?"
                new="product_multiplicand=(raw_shift || (rotation && state==MUL_COARSE)) ?"
            else:
                old="k1<=quotient+{37'd0,(rotation && q67[0]) ?\n                        remainder>{32'd0,denominator[34:0]} : remainder!=0};"
                new="k1<=quotient+{37'd0,remainder!=0};"
            assert src.count(old)==1;mutated.write_text(src.replace(old,new),newline='\n');sources=[mutated]
        cmd=[str(iv),'-g2012' ,'-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:])
        r=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;(folder/'run.log').write_bytes(raw)
        m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and m and int(m[2])==count,(name,raw[-4000:])
        tests.append(dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log')))
        sim.unlink();print(tests[-1],flush=True)
        if name=='sequencer':
            (out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=tests),indent=2)+'\n',encoding='ascii')
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in [*rtl,*benches.values(),Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_first_rotation_reference.py']}
    report=dict(schema='palim8087-fpatan-pc64-first-rotation-rtl-v1',passed=True,rows=len(rows),tests=tests,
                raw_word_checks=len(words['results']),enabled_edges_after_accept=221,cancellations=15,
                source_sha256=hashes,inputs={k:sha(getattr(a,k)) for k in ('scout','archive','words','holdout','cuts','cuts_final','prior_unit','prior_sequencer')},
                rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),unit_fixture_sha256=sha(unitfile),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
