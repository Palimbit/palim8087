# SPDX-License-Identifier: GPL-3.0-or-later
"""Check that the FPREM D/finite change is confined to the intended operands."""
from argparse import ArgumentParser
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from build_storage import is_build_output
import remainder_reference as current
from remainder_denormal_reference import inputs as denormal_inputs, selected

ROOT = Path(__file__).resolve().parents[1]
BASE = '2b650bec725bf74fa15a24db3ef9764a03e87cd6'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')

    prior = subprocess.check_output(
        ['git', 'show', BASE+':verification/remainder_reference.py'], cwd=ROOT)
    old = {'__name__': 'prior_remainder'}
    exec(compile(prior, 'prior_remainder', 'exec'), old)
    inputs = list(current.inputs())
    assert inputs == list(old['inputs']())
    counts = Counter()

    def compare(values, precision, rounding):
        a,b,ta,tb,_,_,um,dm,_=values
        kwargs=dict(precision=precision,rounding=rounding)
        before,after=(fn(*values,**kwargs) for fn in (old['evaluate'],current.evaluate))
        if before==after:
            counts['unchanged']+=1
            return
        exp_b=b>>64&0x7fff
        assert ta==2 and tb==0 and a>>63&0xffff==0 and a&((1<<63)-1)
        assert dm and b>>63&1 and 0<exp_b<0x7fff
        assert after==selected(a,b,um,dm,**kwargs)
        counts[('copy' if exp_b>1 else 'gradual' if um else 'wrap')]+=1

    for args in inputs:
        compare((*args,1,1) if len(args)==7 else args,3,0)
    for i,values in enumerate(denormal_inputs()):
        compare(values,(0,2,3)[i%3],i//3%4)
    assert all(counts[k] for k in ('copy','gradual','wrap','unchanged'))
    sources=('tools/audit_remainder_denormal_delta.py','tools/build_storage.py',
             'verification/remainder_reference.py','verification/remainder_denormal_reference.py',
             'verification/rounding_reference.py','verification/load_reference.py',
             'verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py')
    result=dict(schema='palim8087-remainder-denormal-delta-v2',passed=True,baseline=BASE,
                counts=counts,legacy_inputs_identical=True,
                baseline_reference_sha256=sha(prior),
                sources_sha256={s:sha((ROOT/s).read_bytes()) for s in sources})
    with out.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(counts,flush=True)


if __name__=='__main__':
    main()
