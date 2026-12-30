# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast actual historical Intel software instruction chains with exact final remainder."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'verification')]
from check_e8087_remainder import observe
from run_e8087_reference import load_reference
from remainder_reference import evaluate
from load_reference import decode_extended,encode_normal
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build folder required')
 out.mkdir(parents=True);sources=['tools/check_e8087_remainder_loops.py','tools/check_e8087_remainder.py','tools/run_e8087_reference.py','tools/audit_e8087_objects.py','tools/link_omf16.py','tools/inspect_omf16.py','verification/remainder_reference.py','verification/load_reference.py','verification/context_reference.py','verification/remainder_partial_reference.py']
 for s in sources:
  q=out/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 reference=load_reference();rows=[];raw_CC_differences=[]
 for gap in [64,65,127,128,1024,32702]:
  for sa,sb in [(1<<63,1<<63),(0xbadc0ffee0ddf00d,0xa123456789abcdef),((1<<64)-1,(1<<63)+1)]:
   for signs in [0,3]:
    number=len(rows);cw=0xff|([0,2,3][number%3]<<8)|((number//3%4)<<10)
    initial=((64+gap)<<64)|sa|((signs&1)<<79);b=(64<<64)|sb|((signs>>1)<<79);aa=initial;cc=number%16;cm=15
    count=(gap+62)//63+1
    for step in range(count):
     v=evaluate(aa,b,1 if aa&((1<<79)-1)==0 else 0,0,cc,cm,1)
     assert not v[3] and not v[2],(gap,step,v)
     aa,tag,flags,unsupported,cc,cm,cycles=v
    assert not cc&4
    av,bv=decode_extended(initial),decode_extended(b);q=abs(av/bv)//1;rem=av-(-q if av/bv<0 else q)*bv
    expected=encode_normal(rem) if rem else (initial>>79)<<79
    assert aa==expected
    row=observe(reference,initial,b,cw,number%16,count);sw=int(row['sw'],16);actual_cc=((sw>>14&1)<<3)|(sw>>8&7)
    assert int(row['result'],16)==aa and (actual_cc&4)==(cc&4) and sw&63==0 and int(row['tags'],16)>>12&3==tag,(row,f'{aa:020X}',cc,tag)
    if actual_cc!=cc:raw_CC_differences.append(dict(case=number,observed=actual_cc,selected_datasheet_history=cc,verdict='Software differs from Intel8087 table4b history; hardware pending'))
    row['final_exact_remainder']=True;rows.append(row);print(json.dumps(dict(software_chains=len(rows),gap=gap,iterations=count,instructions=row['instructions'])),flush=True)
 raw=(json.dumps(rows,indent=2)+'\n').encode();(out/'observations.json').write_bytes(raw)
 d=dict(schema='palim8087-E8087-FPREM-loops-v1',passed=True,software_chains=len(rows),FPREM_instructions=sum(x['steps'] for x in rows),observations_sha256=sha(raw),raw_CC_differences=raw_CC_differences,linker=reference[1],source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},hardware_executed=False,native_timing=False,qualification='Actual Intel E8087 software chains1..521 with a single initial restore and final exact rational remainder; C2/data/tags/flags strictly contrasted; raw small-quotient history differences from Intel8087 table4b retained explicitly. Normal-range operands/results, no tiny path. Integer-only VM and scanned pinned objects; independent physical8087 remains pending.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,software_chains=len(rows))))
if __name__=='__main__':main()
