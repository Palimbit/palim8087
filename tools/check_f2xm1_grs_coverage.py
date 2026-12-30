# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only cumulative DOS coverage for the GRS study, not native results."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_reconstruction_words_reference import reduction

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cases(m):
    fields='group name code stack80 memory_le capture cw timing note'.split()
    return {(c['group'],c['name']):{k:c[k] for k in fields} for mod in m['modules'] if mod['kind']=='suite' for c in mod['cases']}
def present(m):
    return {(c['stack80'][0],c['cw']) for c in cases(m).values() if c['code']==['d9 f0'] and len(c['stack80'])==1}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['manifest','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    oldpath=ROOT/'evidence/dos-campaign-f2xm1-factor-transfers.json';old=json.loads(oldpath.read_text())
    old_manifest=Path(old['delivery_directory'])/'manifest.json';om=json.loads(old_manifest.read_text());m=json.loads(a.manifest.read_text())
    before,after=cases(om),cases(m);assert all(after[k]==v for k,v in before.items())
    assert m['files']['P87BCD.COM']==om['files']['P87BCD.COM']
    inputs=[ROOT/'evidence'/(n+'.json') for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup','f2xm1-short-product-followup']]
    angles={r['angle'] for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
            16320<=int(r['angle'],16)>>64<=16382}
    assert len(angles)==2322
    bp,ap=present(om),present(m);missing=sorted(s for s in angles if (s,'03FF') not in bp)
    assert len(missing)==1512 and all((s,'03FF') in ap for s in angles)
    factored={s for s in angles if reduction(int(s,16))[1]};assert len(factored)==440
    assert sum(s in factored for s in missing)==412
    for s in old['witnesses']:
        for pc in [0,2,3]:
            for rc in range(4):assert (s,f'{0xff|(pc<<8)|(rc<<10):04X}') in ap
    deliveries=old['prior_deliveries_unchanged']+[dict(receipt=str(oldpath),directory=old['delivery_directory'])]
    for item in deliveries:
        receipt=Path(item['receipt']);receipt=receipt if receipt.is_absolute() else ROOT/receipt
        meta=json.loads(receipt.read_text());folder=Path(item['directory'])
        for n,h in meta['delivery_sha256'].items():assert sha(folder/n)==h
    assert len(deliveries)==12
    assert m['fits_720k_data_disk'] and max(mod['binary_bytes'] for mod in m['modules'])<=65280
    sources=['tools/check_f2xm1_grs_coverage.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
        'verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-grs-coverage-v1',passed=True,suite_id=m['suite_id'],expected_rows=m['expected_rows'],modules=len(m['modules']),
        corpus_arguments=2322,factored_arguments=440,seed_arguments=1882,prior_missing_PC3_RC0=missing,
        added_PC3_RC0=len(missing),new_factored_arguments=412,new_seed_arguments=1100,
        full_PC_RC_witnesses=24,full_PC_RC_combinations=288,all_prior_generic_cases_preserved=True,prior_generic_cases=len(before),
        new_generic_cases=len(after)-len(before),bcd_unchanged=True,prior_deliveries_verified=12,
        allocated_720k_bytes=m['allocated_720k_bytes'],manifest_sha256=sha(a.manifest),
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        input_receipts_sha256={str(f):sha(f) for f in inputs+[oldpath,old_manifest]},
        native_capture=False,numerical_pass=False,
        qualification='Raw PC3/RC0 inputs/CW and cumulative semantic/delivery integrity only. Does not prove physical chip behavior or software-derived factor count on silicon.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,corpus=2322,added=len(missing),factored=440,prior_deliveries=12)))

if __name__=='__main__':main()
