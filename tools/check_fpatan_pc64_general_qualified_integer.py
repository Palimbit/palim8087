# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the rational contract using finite-width serial products/division."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,source_hashes
from fpatan_pc64_general_qualified_reference import evaluate as rational
from fpatan_pc64_general_qualified_integer import evaluate as integer

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,action='append',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=('tools/check_fpatan_pc64_general_qualified_integer.py','verification/fpatan_pc64_general_qualified_integer.py','verification/fpatan_pc64_general_qualified_reference.py');hashes=source_hashes(sources)
    counts=Counter();failures=[];inputs=[]
    for file in a.capture:
        raw=file.read_bytes();capture=json.loads(raw);inputs.append(dict(path=str(file),sha256=sha256(raw).hexdigest()))
        for rows in (capture['results'],capture.get('seeded',[])):
            for r in rows:
                if 'x' in r:x,y=(int(r[k],16) for k in ('x','y'));observed=int(r['result'],16)
                else:x,y=r['a'],r['b'];observed=r['expected']
                ex=rational(x,y);it=integer(x,y);counts['cases']+=1
                if ex==it and it==(observed,False):counts['matches']+=1
                else:failures.append(dict(x=f'{x:020X}',y=f'{y:020X}',rational=ex,integer=it,observed=f'{observed:020X}'))
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-general-qualified-integer-v1',passed=not failures,native_capture=False,rtl_changed=False,counts=counts,inputs=inputs,sources_sha256=hashes,serial_products='2 x 35-bit multiplier',serial_division='104/67 bits, 38 quotient steps',failures=failures)
    out.write_bytes(canonical_json(report)+b'\n');print(dict(counts),'failures',len(failures),flush=True)
if __name__=='__main__':main()
