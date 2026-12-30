# SPDX-License-Identifier: GPL-3.0-or-later
"""Reject finite quotient-transfer families on existing software observations."""
import argparse,hashlib,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    prepared=[]
    for s,r in rows.items():
        pred=m.evaluate(int(s,16));value=F(pred['numerator'])/F(pred['denominator'],1<<66)
        prepared.append((s,r,value,not pred['decisions']))
    def quant(value,bits,mode):
        if not bits:return value
        if mode!='odd':return m.quantize(value,bits,mode)
        unit=F(2)**(m.exponent_of(value)-bits+1);n,d=(value/unit).as_integer_ratio();word,tail=divmod(n,d)
        return (word|int(bool(tail)))*unit
    scores=[]
    for bits,mode in [(0,'exact')]+[(b,mode) for b in range(64,73) for mode in ['floor','nearest','ceil','odd']]:
        failures=[];seed_failures=0;total_failures=0
        for s,r,value,seed in prepared:
            code=f'{m.packet(quant(value,bits,mode)):020X}'
            if code!=r['result']:
                total_failures+=1;seed_failures+=seed
                if len(failures)<3:failures.append(dict(angle=s,expected=r['result'],actual=code))
        scores.append(dict(bits=bits,mode=mode,matches=len(rows)-total_failures,seed_failures=seed_failures,failure_witnesses=failures))
    assert len(rows)==1810 and len(scores)==37
    assert scores[0]['matches']==1738 and scores[0]['seed_failures']==51
    assert max(r['matches'] for r in scores)==1738 and all(r['failure_witnesses'] for r in scores)
    sources=['tools/check_f2xm1_quotient_controls.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-quotient-controls-v1',passed=True,unique_inputs=len(rows),profiles=scores,
        candidate_rejected=True,native_capture=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        qualification='Finite own intermediate quotient quantizers64..72 before RNE64 cannot repair the fixed denominator/N-reconstruction profile on these observations. Includes round-to-odd preservation. Calibration/negative evidence only, not native transfer selection or fresh capture.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,inputs=len(rows),profiles=len(scores),best_matches=1738,all_rejected=True)))


if __name__=='__main__':main()
