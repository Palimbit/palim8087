# SPDX-License-Identifier: GPL-3.0-or-later
"""Opt-in tiny F2XM1 instruction integration, recorded software data and P retirement.

Precision after-commit ordering uses Intel S-19; the returning software handler
observations do not qualify native IRQ/IR or instruction timing.
"""
import argparse,hashlib,json,os,random,re,shutil,subprocess,sys
from build_storage import is_build_output
from check_lint import write_optional_parameter_config
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from load_reference import convert
from f2xm1_tiny_interval_reference import evaluate
from f2xm1_division_exact_reference import potentially_exact
from f2xm1_short_guard_reference import admission, evaluate as expanded_evaluate, evaluate_minimum
from f2xm1_short_guard_reference import rounding_direction, uncertain_range
from f2xm1_nearest_boundary_reference import admission as previous_nearest
from f2xm1_masked_grid_reference import directed_regression_rows
from f2xm1_short_guard_reference import full_masked_regression_rows


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','observations','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--precision-observations',type=Path)
    p.add_argument('--precision-retirement',type=Path)
    p.add_argument('--general-observations',type=Path)
    p.add_argument('--pc24-observations',type=Path)
    p.add_argument('--pc53-observations',type=Path)
    p.add_argument('--minimum-exponent',type=Path)
    p.add_argument('--masked-underflow',type=Path)
    p.add_argument('--reduced-underflow',type=Path)
    p.add_argument('--nearest-underflow',type=Path)
    p.add_argument('--double-round-observations',type=Path)
    p.add_argument('--divisor-observations',type=Path)
    p.add_argument('--directed-observations',type=Path)
    p.add_argument('--exact-divisor-observations',type=Path)
    p.add_argument('--directed-c1-observations',type=Path)
    p.add_argument('--full-directed-observations',type=Path)
    p.add_argument('--full-nearest-observations',type=Path)
    p.add_argument('--full-c1-observations',type=Path)
    p.add_argument('--full-narrow-observations',type=Path)
    p.add_argument('--reduced-narrow-observations',type=Path)
    p.add_argument('--simulation-timeout',type=int,default=300,help='maximum seconds for the full fixture replay')
    a=p.parse_args();out=a.output.resolve()
    if a.simulation_timeout <= 0: p.error('simulation timeout must be positive')
    predict=expanded_evaluate if a.precision_observations else evaluate
    extra_sources=[];precision_rows=0
    if not is_build_output(out,ROOT) or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    ref=json.loads(a.observations.read_text(encoding='utf-8'));assert ref['capture_checks_passed'] and ref['cases']==256
    if a.precision_retirement:
        assert a.precision_observations,'expanded retirement requires expanded profile'
        retired=json.loads(a.precision_retirement.read_text());assert retired['capture_checks_passed'] and retired['cases']==512
        ref['results']+=retired['results']
    rows=[];admitted=0;ambiguities=0;invalid=0
    def frame(raw,cw,data,flags,code,rejected,full,top,check_c1=False,c1=None):
        value=raw
        for part,width in [(cw,16),(data,80),(top,3),(flags,6),(code,2),(rejected,1),(full,1)]:value=(value<<width)|int(part)
        if check_c1:
            value|=(1 << 189) | (int(c1 is not None) << 190) | (int(c1==1) << 191)
        rows.append(value)
    for row in ref['results']:
        raw=int(row['angle'],16);cw=int(row['cw'],16);flags=int(row['sw'],16)&63
        guarded=bool(a.precision_observations and potentially_exact(raw))
        for top in range(8):
            if guarded:
                frame(raw,cw,raw,0,1,True,row['full_stack'],top)
                invalid+=1
            else:
                frame(raw,cw,int(row['result'],16),flags,2 if flags&~cw&63 else 0,False,row['full_stack'],top)
                admitted+=1
    if a.precision_observations:
        extra=json.loads(a.precision_observations.read_text());assert extra['capture_checks_passed'] and extra['admitted_mismatches']==0 and extra['outside_envelope']==0
        selected=[];rng=random.Random(0xF2C032)
        for pc in [0,2,3]:
            for rc in range(4):
                candidates=[r for r in extra['results'] if r['modeled'] and r['pc']==pc and r['rc']==rc and not r['prediction']['unsupported'] and int(r['angle'],16)&((1<<79)-1)]
                selected+=rng.sample(candidates,24)
        selected+=[r for r in extra['results'] if r['modeled'] and r['pc'] in [0,2] and int(r['angle'],16) in [0,1<<79]]
        for index,row in enumerate(selected):
            raw=int(row['angle'],16);cw=int(row['cw'],16);flags=int(row['sw'],16)&63
            guarded=potentially_exact(raw)
            for top in range(8):
                if guarded:
                    frame(raw,cw,raw,0,1,True,index%2,top)
                    invalid+=1
                else:
                    frame(raw,cw,int(row['result'],16),flags,0,False,index%2,top)
                    admitted+=1
                precision_rows+=1
        extra_sources=['rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv','rtl/experimental/palim8087_numeric_f2xm1_precision_slice.sv']
    general_rows=0
    if a.general_observations:
        assert a.precision_observations, 'general profile requires the expanded tiny tests'
        capture=json.loads(a.general_observations.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        historical_path=ROOT/'evidence/f2xm1-residual-pair-observations.json'
        witnesses=[r for r in json.loads(historical_path.read_bytes())['pairs']
                   if r['previous_result']!=r['predicted_original']]
        assert len(witnesses)==21
        boundary_path=ROOT/'evidence/f2xm1-reference.json'
        boundaries=[r for r in json.loads(boundary_path.read_bytes())['results']
                    if r['pc']==3 and r['cw']=='03FF' and r['angle'] in ('3FC08000000000000000','3FFE8000000000000000')]
        assert len(boundaries)==2
        rng_general=random.Random(0xF2_1566)
        for rc in range(4):
            candidates=[r for r in capture['results'] if r['rc']==rc]
            assert len(candidates)==1242 and all(r['observed']==r['predicted'] for r in candidates)
            selected=[(int(r['angle'],16), int(r['previous_result'],16)) for r in witnesses]
            selected += [(int(r['angle'],16), int(r['result'],16)) for r in boundaries]
            selected += [(int(r['angle'],16), int(r['observed'],16)) for r in rng_general.sample(candidates,24)]
            for index, (raw,data) in enumerate(selected):
                for top in range(8):
                    masks=0x3f ^ (0x20 if (top+index)%2 else 0)
                    cw=0x0300 | (rc<<10) | (0x80 if top&2 else 0) | masks
                    frame(raw,cw,data,32,0 if masks&32 else 2,False,index%2,top)
                    general_rows+=1
                    admitted+=1
        extra_sources+=['rtl/experimental/palim8087_f2xm1_software_words.sv',
                        'rtl/experimental/palim8087_exponential_reduce.sv']
    pc24_rows=0
    if a.pc24_observations:
        assert a.general_observations, 'PC24 requires the general profile'
        pc24=json.loads(a.pc24_observations.read_bytes())
        assert pc24['passed'] and not pc24['native_capture']
        rng_pc24=random.Random(0x8087_2400)
        for rc in range(4):
            candidates=[r for r in pc24['results'] if (r['pc'],r['rc'])==(0,rc)]
            equality=[r for r in candidates if r['raw']=='3FF7B84E236BD563BA57']
            assert len(equality)==1 and all(r['observed']==r['predicted'] for r in candidates)
            selected=equality+rng_pc24.sample([r for r in candidates if r not in equality],24)
            for index,row in enumerate(selected):
                for top in range(8):
                    masks=0x1f if (top+index)%2 else 0x3f
                    cw=(rc<<10)|(0x80 if top&2 else 0)|masks
                    frame(int(row['raw'],16),cw,int(row['observed'],16),32,
                          0 if masks&32 else 2,False,index%2,top)
                    pc24_rows+=1
                    admitted+=1
    pc53_rows=0
    if a.pc53_observations:
        assert a.general_observations, 'PC53 requires the general profile'
        pc53=json.loads(a.pc53_observations.read_bytes())
        assert pc53['passed'] and not pc53['native_capture']
        for name,digest in pc53['source_git_lf_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest
        sampler=random.Random(0x8087_5300)
        for rc in range(4):
            candidates=[r for r in pc53['results'] if (r['pc'],r['rc'])==(2,rc)]
            assert all(r['observed']==r['predicted'] and r['tag']=='3FFF' for r in candidates)
            for has_factors in (False,True):
                group=[r for r in candidates if bool(r['factors'])==has_factors]
                for index,row in enumerate(sampler.sample(group,24)):
                    for top in range(8):
                        masks=0x1f if (top+index)%2 else 0x3f
                        cw=0x200|(rc<<10)|(0x80 if top&2 else 0)|masks
                        frame(int(row['raw'],16),cw,int(row['observed'],16),32,
                              0 if masks&32 else 2,False,index%2,top)
                        pc53_rows+=1
                        admitted+=1
    minimum_vectors=masked_vectors=reduced_vectors=nearest_vectors=0
    reduced_rows=[]
    nearest_rows=[]
    directed_rows=[]
    exact_rows=[]
    full_rows=[]
    exception_mutation_frames={}
    if a.minimum_exponent:
        assert a.general_observations, 'minimum exponent requires the general profile'
        capture=json.loads(a.minimum_exponent.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        assert capture['counts']['wrapped-U/P'] and capture['counts']['normal-P'] and capture['counts']['masked-underflow']
        rng_minimum=random.Random(0x8087_F201)
        for pc in (0,2,3):
            for rc in range(4):
                for kind in ('normal-P','wrapped-U/P','masked-underflow'):
                    eligible=[r for r in capture['results'] if (r['pc'],r['rc'])==(pc,rc) and
                              kind==('wrapped-U/P' if r['expected_flags']&16 else
                                     'normal-P' if r['outcome']=='supported' else r['outcome'])]
                    for index,row in enumerate(rng_minimum.sample(eligible,8)):
                        raw,cw=int(row['raw'],16),int(row['cw'],16)
                        data,flags,outcome=evaluate_minimum(raw,cw)
                        if uncertain_range(raw,pc,cw):
                            data,flags,outcome=0,0,'ambiguous'
                        if outcome=='masked-underflow':
                            gradual_word=admission(raw,pc,rc)
                            if gradual_word is not None:
                                data,flags,outcome=gradual_word,32 if rc in (1,2) else 48,'supported'
                        rejected=outcome!='supported'
                        code=1 if rejected else 2 if flags&~cw&63 else 0
                        if not rejected:
                            assert int(row['result'],16)==data and int(row['sw'],16)&63==flags
                        for top in range(8):
                            frame(raw,cw,raw if rejected else data,flags,code,rejected,(index+top)%2,top)
                            if not rejected and flags&16:
                                exception_mutation_frames.setdefault('drop-underflow-flag',rows[-1])
                                if not cw&16 and cw&32:
                                    exception_mutation_frames.setdefault('ignore-unmasked-U',rows[-1])
                                if cw&16 and data>>64==0:
                                    exception_mutation_frames.setdefault('drop-denormal-tag',rows[-1])
                            minimum_vectors+=1
                            invalid+=int(rejected)
                            admitted+=int(not rejected)
    if a.masked_underflow:
        assert a.minimum_exponent, 'masked U requires the minimum exponent profile'
        capture=json.loads(a.masked_underflow.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        rng_masked=random.Random(0x8087_F2D5)
        for pc in (0,2,3):
            for rc in range(4):
                candidates=[r for r in capture['results'] if (r['pc'],r['rc'])==(pc,rc)]
                selected=candidates[-4:]+rng_masked.sample(candidates[:-4],8)
                selected+=[r for r in candidates[:-4] if pc==3 and rc in (0,3) and not r['admitted']]
                for index,row in enumerate(selected):
                    raw,cw=int(row['raw'],16),int(row['cw'],16)
                    word=admission(raw,pc,rc)
                    rejected=word is None
                    assert rejected or word==int(row['result'],16)
                    flags=0 if rejected else row['flags']
                    code=1 if rejected else 2 if flags&~cw&63 else 0
                    for top in range(8):
                        frame(raw,cw,raw if rejected else int(row['result'],16),flags,code,rejected,(index+top)%2,top)
                        masked_vectors+=1
                        invalid+=int(rejected)
                        admitted+=int(not rejected)
    if a.reduced_underflow:
        assert a.minimum_exponent, 'reduced U requires the minimum exponent profile'
        capture=json.loads(a.reduced_underflow.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        rng=random.Random(0x8087_F2D6)
        for pc in (0,2):
            candidates=[r for r in capture['results'] if r['pc']==pc]
            selected=[r for r in candidates if not r['admitted']]
            old_admissions=[r for r in candidates if r['admitted']]
            still_admitted=[r for r in old_admissions if admission(int(r['raw'],16),pc,3) is not None]
            newly_excluded=[r for r in old_admissions if r not in still_admitted]
            selected+=rng.sample(still_admitted,24)+rng.sample(newly_excluded,8)
            for index,row in enumerate(selected):
                raw,cw=int(row['raw'],16),int(row['cw'],16)
                word=admission(raw,pc,3)
                assert word is None or word==int(row['result'],16)
                rejected=word is None
                flags=0 if rejected else row['flags']
                code=1 if rejected else 2 if flags&~cw&63 else 0
                for top in (0,3,5,7):
                    c1=rounding_direction(raw,pc,3,word)
                    if c1 is not None:
                        assert c1==int(row['sw'],16)>>9&1
                    full=(index+top)%2
                    frame(raw,cw,raw if rejected else word,flags,code,rejected,full,top,not full,c1)
                    reduced_rows.append(rows[-1])
                    reduced_vectors+=1
                    invalid+=int(rejected)
                    admitted+=int(not rejected)
    if a.nearest_underflow:
        assert a.minimum_exponent, 'reduced nearest requires the minimum exponent profile'
        capture=json.loads(a.nearest_underflow.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        quarters=[]
        if a.double_round_observations:
            followup=json.loads(a.double_round_observations.read_bytes())
            assert followup['passed'] and not followup['native_capture']
            for name,h in followup['sources_sha256'].items():
                assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
            quarters=followup['results']
        discriminators=[]
        if a.divisor_observations:
            followup=json.loads(a.divisor_observations.read_bytes())
            assert followup['passed'] and not followup['native_capture']
            for name,h in followup['sources_sha256'].items():
                assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
            discriminators=followup['results']
        rng=random.Random(0x8087_F2D7)
        for pc in (0,2):
            candidates=[r for r in capture['results'] if r['pc']==pc]
            def prediction(row):
                return admission(int(row['raw'],16),pc,0)

            agreement=[r for r in candidates if r['classification']=='agreement' and prediction(r) is not None]
            promotions=[r for r in candidates if prediction(r)==1<<63]
            excluded=[r for r in candidates if prediction(r) is None]
            early=[r for r in excluded if r['classification']=='agreement']
            widened=[r for r in excluded if r['latest']!=r['software_upper']]
            with_c1=[r for r in agreement if rounding_direction(int(r['raw'],16),pc,0,prediction(r)) is not None]
            without_c1=[r for r in agreement if r not in with_c1]
            selected=(rng.sample(with_c1,8)+rng.sample(without_c1,6)+rng.sample(promotions,5)
                      +rng.sample(excluded,6)+rng.sample(early,8)+widened[:8])
            early_carry=[row for row in quarters if row['pc']==pc and row['family']=='early-promotion']
            if early_carry:
                selected+=[row for row in early_carry if prediction(row) is not None][-3:]
                selected+=[row for row in early_carry if prediction(row) is None][:3]
            anchors=[r for r in discriminators if r['pc']==pc and
                     previous_nearest(int(r['raw'],16),pc,0) is not None]
            if discriminators:
                assert anchors and all(prediction(r) is None for r in anchors)
            selected += [dict(row,**row['f2xm1'],flags=48) for row in anchors[:8]]
            for row in {r['raw']:r for r in selected}.values():
                raw,cw=int(row['raw'],16),int(row['cw'],16)
                word=admission(raw,pc,0)
                rejected=word is None
                flags=0 if rejected else row['flags']
                c1=rounding_direction(raw,pc,0,word)
                if not rejected:
                    assert word==int(row['result'],16)
                    assert c1 is None or c1==(int(row['sw'],16)>>9&1)
                code=1 if rejected else 2 if flags&~cw&63 else 0
                for top in (0,3,5,7):
                    frame(raw,cw,raw if rejected else word,flags,code,rejected,False,top,True,c1)
                    nearest_rows.append(rows[-1])
                    nearest_vectors+=1
                    invalid+=int(rejected)
                    admitted+=int(not rejected)
    if a.directed_observations:
        assert a.reduced_underflow, 'directed U requires the reduced minimum-exponent tests'
        directed=json.loads(a.directed_observations.read_bytes())
        assert directed['passed'] and not directed['native_capture']
        for name,h in directed['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for row in directed_regression_rows(directed['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            word=admission(raw,row['pc'],row['rc'])
            rejected=word is None
            if not rejected:
                assert word==int(row['result'],16) and row['flags']==32 and row['tag']=='BFFF'
            flags=0 if rejected else 32
            code=1 if rejected else 2 if not cw&32 else 0
            for top in (1,4,7):
                c1=rounding_direction(raw,row['pc'],row['rc'],word)
                if c1 is not None:
                    assert c1==int(row['sw'],16)>>9&1
                frame(raw,cw,raw if rejected else word,flags,code,rejected,top%2,top,not top%2,c1)
                directed_rows.append(rows[-1])
                invalid+=int(rejected)
                admitted+=int(not rejected)
    if a.directed_c1_observations:
        assert a.directed_observations, 'C1 tests require the directed grid'
        capture=json.loads(a.directed_c1_observations.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for index,row in enumerate(capture['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            word=admission(raw,row['pc'],row['rc'])
            direction=rounding_direction(raw,row['pc'],row['rc'],word)
            assert word==int(row['f2xm1']['result'],16)
            if row['candidate_c1'] is not None:
                assert direction==row['candidate_c1']
            if direction is not None:
                assert direction==row['f2xm1']['c1']
            flags=row['f2xm1']['flags']
            frame(raw,cw,word,flags,0,False,False,index%8,True,direction)
            directed_rows.append(rows[-1])
            admitted+=1
    if a.exact_divisor_observations:
        assert a.directed_observations, 'exact-divisor tests require the masked grid tests'
        exact=json.loads(a.exact_divisor_observations.read_bytes())
        assert exact['passed'] and not exact['native_capture']
        for name,h in exact['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for index,row in enumerate(exact['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            for mask in (0,16):
                active=(cw&~16)|mask
                if raw >> 64 == 1:
                    assert evaluate_minimum(raw,active)[2]=='short-exact-divisor-guard'
                else:
                    assert predict(raw,row['rc'],row['pc'])['ambiguous']
                frame(raw,active,raw,0,1,True,index%2,index%8)
                exact_rows.append(rows[-1])
                invalid+=1
    for profile_capture in (a.full_directed_observations,a.full_nearest_observations):
        if not profile_capture:
            continue
        assert a.directed_observations, 'full PC64 tests require masked grid tests'
        capture=json.loads(profile_capture.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for row in full_masked_regression_rows(capture['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            result=admission(raw,3,row['rc'])
            rejected=result is None
            flags=0 if rejected else 32 if row['rc'] in (1,2) else 48
            if not rejected:
                assert result==int(row['result'],16) and row['flags']==flags and row['tag']=='BFFF'
            code=1 if rejected else 2 if not cw&32 else 0
            direction=rounding_direction(raw,3,row['rc'],result)
            if direction is not None:
                assert direction==(int(row['sw'],16)>>9&1)
            for top in (0,3,6):
                frame(raw,cw,raw if rejected else result,flags,code,rejected,top%2,top,not top%2,direction)
                full_rows.append(rows[-1])
                admitted+=int(not rejected)
                invalid+=int(rejected)
    if a.full_c1_observations:
        capture=json.loads(a.full_c1_observations.read_bytes())
        assert capture['passed'] and not capture['native_capture']
        for name,h in capture['sources_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for index,row in enumerate(capture['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            word=admission(raw,3,row['rc'])
            direction=rounding_direction(raw,3,row['rc'],word)
            assert word==int(row['f2xm1']['result'],16)
            if row['candidate_c1'] is not None:
                assert direction==row['candidate_c1']
            if direction is not None:
                assert direction==row['f2xm1']['c1']
            flags=row['f2xm1']['flags']
            for pm in (0,1):
                active=cw&~32|pm<<5
                frame(raw,active,word,flags,0 if pm else 2,False,False,index%8,True,direction)
                full_rows.append(rows[-1])
                admitted+=1
    for reference in (a.full_narrow_observations,a.reduced_narrow_observations):
        if not reference:
            continue
        capture=json.loads(reference.read_bytes())
        assert capture.get('passed',capture.get('passed_word_and_c1')) and not capture['native_capture']
        for name,h in capture.get('sources_sha256',{}).items():
            assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
        for index,row in enumerate(capture['results']):
            raw,cw=int(row['raw'],16),int(row['cw'],16)
            word=admission(raw,row['pc'],row['rc'])
            direction=rounding_direction(raw,row['pc'],row['rc'],word)
            rejected=word is None
            if row['candidate'] is not None:
                assert not rejected and f'{word:020X}'==row['candidate']
            if row['candidate_c1'] is not None:
                assert direction==row['candidate_c1']
            if not rejected:
                assert word==int(row['observed']['result'],16) and row['observed']['tags']=='BFFF'
                if direction is not None:
                    assert direction==row['observed']['c1']
            flags=0 if rejected else 48 if row['rc'] in (0,3) else 32
            assert rejected or flags==row['observed']['flags']
            pm=bool(index&1)
            active=cw&~32|int(pm)<<5
            frame(raw,active,raw if rejected else word,flags,1 if rejected else 0 if pm else 2,
                  rejected,False,index%8,True,direction)
            full_rows.append(rows[-1])
            admitted+=int(not rejected)
            invalid+=int(rejected)
    receipts=['evidence/f2xm1-tiny67-rejected.json','evidence/f2xm1-tiny72-rejected.json','evidence/f2xm1-tiny-envelope-followup.json']
    ambiguous=set()
    for path in receipts:
        for row in json.loads((ROOT/path).read_text())['results']:
            raw=int(row['angle'],16);rc=row['rc']
            if predict(raw,rc)['ambiguous']:ambiguous.add((raw,rc))
    for index,(raw,rc) in enumerate(sorted(ambiguous)):
        for top in range(8):frame(raw,0x3ff|(rc<<10),raw,0,1,True,index%2,top);ambiguities+=1
    for raw in [0,1<<79,0x3f7f8000000000000000,0x00018000000000000000,0x3fc08000000000000000,0xbf7f8000000000000000,0x3ffe8000000000000000]:
        for pc in [0,1,2,3]:
            if 0x3fc08000000000000000<=raw<=0x3ffe8000000000000000:
                if (a.general_observations and pc==3) or (a.pc24_observations and pc==0) or (a.pc53_observations and pc==2):
                    continue
            if a.general_observations and raw>>64==1 and admission(raw,pc,0) is not None:continue
            if not predict(raw,0,pc)['unsupported']:continue
            for top in range(8):frame(raw,0xff|(pc<<8),raw,0,1,True,top%2,top);invalid+=1
    assert len(rows)<=32768
    fixture=out/'frames.hex';fixture.write_text(''.join(f'{v:048x}\n' for v in rows),encoding='ascii',newline='\n')
    # Own existing load-sequencer fixtures from tools/check_numeric.py.
    sequences=[]
    for fmt,opcode,raw in [(0,0xdf00,0),(1,0xdb00,0x80000000),(2,0xdf28,0x7fffffffffffffff),
            (3,0xd900,0x3f800000),(4,0xdd00,0x8000000000000000),(3,0xd900,1),
            (4,0xdd00,0x000fffffffffffff),(2,0xdf28,0x8000000000000000)]:
        payload,tag,flags,unsupported,_=convert(fmt,raw);assert not unsupported
        sequences.append(((((opcode<<64)|raw)<<80|payload)<<8)|(tag<<6)|flags)
    sequence_file=out/'load-sequences.hex';sequence_file.write_text(''.join(f'{v:048x}\n' for v in sequences),encoding='ascii',newline='\n')
    sources=[v.relative_to(ROOT).as_posix() for v in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['rtl/experimental/palim8087_fptan_software_profile.sv','rtl/experimental/palim8087_f2xm1_tiny_envelope.sv','rtl/experimental/palim8087_numeric_transcendental_slice.sv',
        'sim/f2xm1_numeric_slice_tb.sv','sim/tangent_stack_tb.sv','sim/numeric_slice_tb.sv','tools/check_f2xm1_numeric_slice.py',
        'verification/load_reference.py','tools/check_numeric.py','verification/f2xm1_tiny_interval_reference.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_precision_reference.py']
    sources+=extra_sources+['tools/build_storage.py','tools/check_lint.py','verification/f2xm1_masked_underflow_reference.py',
                           'verification/f2xm1_reduced_underflow_reference.py','verification/f2xm1_nearest_underflow_reference.py',
                           'verification/f2xm1_nearest_boundary_reference.py',
                           'verification/f2xm1_short_guard_reference.py',
                           'verification/f2xm1_full_directed_reference.py',
                           'verification/f2xm1_full_masked_reference.py',
                           'verification/f2xm1_full_narrow_reference.py','verification/f2xm1_endpoint_reference.py',
                           'verification/f2xm1_division_exact_reference.py',
                           'verification/f2xm1_masked_grid_reference.py',
             'verification/f2xm1_nearest_divisor_reference.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    rtl=[out/'source'/f for f in sources if f.startswith('rtl/')];core=out/'source/rtl/palim8087_numeric_slice.sv';bench=out/'source/sim/f2xm1_numeric_slice_tb.sv'
    def run(name,command,timeout=300):
        result=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=timeout)
        log=out/(name+'.log');log.write_bytes(result.stdout+result.stderr)
        return result,dict(command=[str(v) for v in command],exit_code=result.returncode,log_sha256=sha(log))
    steps={}
    lint_config=write_optional_parameter_config(out)
    parameters=['-P','f2xm1_numeric_slice_tb.EXPANDED=1'] if a.precision_observations else []
    lint_top='palim8087_numeric_f2xm1_precision_slice' if a.precision_observations else 'palim8087_numeric_transcendental_slice'
    lint_parameters=[]
    if a.general_observations:
        parameters+=['-P','f2xm1_numeric_slice_tb.GENERAL=1']
        lint_parameters.append("-GGENERAL_F2XM1=1'b1")
    if a.pc24_observations:
        parameters+=['-P','f2xm1_numeric_slice_tb.GENERAL_PC0=1']
        lint_parameters.append("-GGENERAL_PC0=1'b1")
    if a.pc53_observations:
        parameters+=['-P','f2xm1_numeric_slice_tb.GENERAL_PC53=1']
        lint_parameters.append("-GGENERAL_PC53=1'b1")
    r,steps['lint-enabled']=run('lint-enabled',[lint,'--lint-only','-Wall','--top-module',lint_top,*lint_parameters,lint_config,*rtl]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','f2xm1_numeric_slice_tb',*parameters,'-o',out/'slice.vvp',*rtl,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['simulate']=run('simulate',[runtime,out/'slice.vvp','+vectors='+str(fixture),'+count='+str(len(rows))],
                            timeout=a.simulation_timeout)
    match=re.search(rb'PASS F2XM1 numeric slice: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    rtl_checks=int(match[1]);print(json.dumps(dict(experimental_vectors=len(rows),experimental_checks=rtl_checks)),flush=True)
    for top in ['tangent_stack_tb','numeric_slice_tb']:
        r,steps[top+'-compile']=run(top+'-compile',[compiler,'-g2012','-Wall','-s',top,'-o',out/(top+'.vvp'),*rtl,out/'source/sim'/(top+'.sv')]);assert r.returncode==0,r.stderr.decode(errors='replace')
        arguments=['+sequences='+str(sequence_file)] if top=='numeric_slice_tb' else []
        r,steps[top]=run(top,[runtime,out/(top+'.vvp'),*arguments]);assert r.returncode==0 and b'PASS' in r.stdout,r.stdout.decode(errors='replace')
        print(json.dumps(dict(default_regression=top,passed=True)),flush=True)
    text=core.read_text(encoding='utf-8')
    faults={
        'wrong-data':('transfer_data<=f2xm1_data;', 'transfer_data<=operand_a;'),
        'ignore-unmasked-P':("|(f2xm1_exceptions & ~saved_masks) ? 2'd2 : 2'd0",
                              "f2xm1_underflow ? 2'd2 : 2'd0"),
        'precision-on-zero':("completion_exceptions<=f2xm1_exceptions;", "completion_exceptions<=f2xm1_exceptions|6'd32;"),
        'discard-unmasked-result':('if(f2xm1_unsupported || f2xm1_ambiguous)', 'if(f2xm1_unsupported || f2xm1_ambiguous || !saved_masks[5])'),
        'ignore-rejection':('if(f2xm1_unsupported || f2xm1_ambiguous)', "if(1'b0)"),
        'uncanceled-child':('.clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),\n                .request_valid(exponential_start && !use_general)', '.clk(clk),.initialize(initialize),.step_enable(step_enable),\n                .request_valid(exponential_start && !use_general)'),
        'live-RC':('.request_rounding(saved_rounding),\n                .response_valid(tiny_valid)', '.request_rounding(control_word[11:10]),\n                .response_valid(tiny_valid)'),
        'premature-P':('.neu_valid(numeric_begin || state==METADATA || state==POP_METADATA)', '.neu_valid(numeric_begin || state==METADATA || state==POP_METADATA || (f2xm1_kind && state==WRITE_REQUEST))'),
    }
    if a.minimum_exponent:
        faults['drop-underflow-flag']=("f2xm1_underflow && !f2xm1_masked_directed,4'd0","1'b0,4'd0")
        faults['ignore-unmasked-U']=('|(f2xm1_exceptions & ~saved_masks) ? 2\'d2 : 2\'d0',
                                    'f2xm1_exceptions[5] && !saved_masks[5] ? 2\'d2 : 2\'d0')
        faults['drop-denormal-tag']=("f2xm1_underflow && saved_masks[4] ? 2'd2 : 2'd0", "2'd0")
    # The premature-P fault deliberately publishes the existing completion flags
    # at the first write request, before any of the five words retire.
    killed={}
    focused_fault_frames={'uncanceled-child':rows[0],
                          'ignore-rejection':next(v for v in reversed(rows) if v&2),
                          **exception_mutation_frames}
    for name,(old,new) in faults.items():
        assert text.count(old)==(2 if name in ['uncanceled-child','live-RC'] else 1),(name,text.count(old));mutated=out/(name+'.sv');modified=text.replace(old,new)
        if name=='premature-P':modified=modified.replace('state==METADATA && !(tangent_kind && exchange_more) ? completion_exceptions','(state==METADATA || (f2xm1_kind && state==WRITE_REQUEST)) && !(tangent_kind && exchange_more) ? completion_exceptions')
        mutated.write_text(modified,encoding='utf-8',newline='\n')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','f2xm1_numeric_slice_tb',*parameters,'-o',out/(name+'.vvp'),mutated,*[v for v in rtl if v!=core],bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        selected=fixture
        count=len(rows)
        if name in focused_fault_frames:
            selected=out/(name+'-frames.hex')
            selected.write_text(f'{focused_fault_frames[name]:048x}\n',encoding='ascii',newline='\n')
            count=1
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(selected),'+count='+str(count)])
        assert r.returncode!=0 and any(v in r.stdout for v in [b'P only after full',b'all physical payloads',b'updates only its own tag',b'stable held completion',b'completion',b'child recovery',b'post-cancel',b'response timeout']),name
        killed[name]=meta
    if reduced_rows or nearest_rows or directed_rows or exact_rows or full_rows:
        reduced_fixture=out/'reduced-frames.hex'
        boundary_rows=reduced_rows+nearest_rows+directed_rows+exact_rows+full_rows
        reduced_fixture.write_text(''.join(f'{v:048x}\n' for v in boundary_rows),encoding='ascii',newline='\n')
        child=out/'source/rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv'
        child_text=child.read_text(encoding='utf-8')
        reduced_faults={
            'drop-reduced-precision':("{units[52:0],11'd0}","{11'd0,units[52:0]}"),
            'ignore-chop-interval':("underflow_mask && !product[127];",
                                    "underflow_mask && (!reduced_precision || rounding!=2'd3) && !product[127];"),
        }
        if not reduced_rows:
            reduced_faults.clear()
        if nearest_rows:
            reduced_faults.update({
                'omit-lower-double-rounding':("guard_bit && (odd_units || round_bit)", "guard_bit"),
                'omit-upper-double-rounding':("guard_bit || (round_bit && tail_nonzero)",
                                               "guard_bit && (round_bit || tail_nonzero)"),
                'ignore-widened-upper-nearest':("masked_fields(high_product,precision,rounding,1'b1)",
                                                "masked_fields(high_product,precision,rounding,1'b0)"),
                'normalize-promotion-word':("low_exponent[14:0],low_significand}",
                    "(low_reduced && low_significand[63] ? 15'd1 : low_exponent[14:0]),low_significand}"),
                'publish-uncertain-c1':("nearest_c1_stable=same_floor && (!low_increment || !upper_at_three_quarters)",
                                         "nearest_c1_stable=1'b1"),
            })
        if a.double_round_observations:
            reduced_faults['allow-early-promotion']=(
                "rounding==2'd0 && !upper_at_three_quarters", "rounding==2'd0")
        if full_rows:
            reduced_faults['ignore-full-interval']=(
                "use_divisor_interval=minimum_input && underflow_mask",
                "use_divisor_interval=minimum_input && reduced_precision && underflow_mask")
        if a.full_c1_observations:
            reduced_faults['lose-PC64-directed-c1']=(
                'response_c1_known<=gradual_low &&', 'response_c1_known<=low_reduced &&')
        if a.full_narrow_observations:
            reduced_faults['ignore-full-narrow-lower'] = (
                "+{5'd0,fraction,3'd0}+{7'd0,fraction,1'b0};",
                "+{7'd0,fraction,1'b0};")
            reduced_faults['drop-PC64-floor-in-C1'] = (
                "low_product[135:72]==high_product[135:72];",
                "1'b0;")
        if a.full_nearest_observations:
            reduced_faults['omit-PC64-double-rounding']=(
                "        masked_fields={units,{2{increment}},1'b0};",
                "        if(pc==2'd3 && rc==2'd0)increment=guard_bit && (odd_units || round_bit || tail_nonzero);\n"
                "        masked_fields={units,{2{increment}},1'b0};")
        if a.divisor_observations:
            reduced_faults['ignore-divisor-interval']=(
                "use_divisor_interval=minimum_input && underflow_mask && !product[127]",
                "use_divisor_interval=minimum_input && !reduced_precision && underflow_mask && !product[127]")
        if exact_rows:
            reduced_faults['ignore-exact-divisor']=(' || could_divide_exactly;',';')
        if directed_rows:
            reduced_faults.update({
                'omit-upward-increment':("if(rc==2'd2)increment=guard_bit || round_bit || tail_nonzero;",
                                          "if(rc==2'd2)increment=0;"),
                'allow-directed-early-promotion':("rounding==2'd2 && !upper_above_half", "rounding==2'd2"),
                'publish-uncertain-upward-C1':("upward_c1_stable=same_floor && !upper_above_half",
                                               "upward_c1_stable=1'b1"),
            })
            name='raise-masked-directed-U'
            mutated=out/(name+'.sv')
            old='f2xm1_underflow && !f2xm1_masked_directed'
            assert text.count(old)==1
            mutated.write_text(text.replace(old,'f2xm1_underflow'),encoding='utf-8',newline='\n')
            compiled=out/(name+'.vvp')
            r,_=run(name+'-compile',[compiler,'-g2012','-s','f2xm1_numeric_slice_tb',*parameters,
                    '-o',compiled,mutated,*[v for v in rtl if v!=core],bench])
            assert r.returncode==0,r.stderr.decode(errors='replace')
            r,meta=run(name,[runtime,compiled,'+vectors='+str(reduced_fixture),'+count='+str(len(boundary_rows))])
            assert r.returncode!=0 and b'completion' in r.stdout,name
            killed[name]=meta
        for name,(old,new) in reduced_faults.items():
            assert child_text.count(old)==1
            mutated=out/(name+'.sv')
            mutated.write_text(child_text.replace(old,new),encoding='utf-8',newline='\n')
            r,_=run(name+'-compile',[compiler,'-g2012','-s','f2xm1_numeric_slice_tb',*parameters,
                                     '-o',out/(name+'.vvp'),mutated,*[v for v in rtl if v!=child],bench])
            assert r.returncode==0,r.stderr.decode(errors='replace')
            r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(reduced_fixture),'+count='+str(len(boundary_rows))])
            assert r.returncode!=0 and any(v in r.stdout for v in (b'all physical payloads', b'completion', b'F2XM1 C1 qualification')),name
            killed[name]=meta
    if nearest_rows:
        # C1 must be written with the other metadata, once all payload
        # words were acknowledged. The focused frames expose early writes.
        original=".neu_condition_write_mask(state==METADATA && condition_kind ?"
        early=".neu_condition_write_mask((state==METADATA || (f2xm1_kind && state==WRITE_REQUEST)) && condition_kind ?"
        assert text.count(original)==1
        path=out/'premature-c1.sv'
        altered=text.replace(original,early)
        valid=".neu_valid(numeric_begin || state==METADATA || state==POP_METADATA)"
        waking=".neu_valid(numeric_begin || state==METADATA || state==POP_METADATA || (f2xm1_kind && state==WRITE_REQUEST))"
        assert altered.count(valid)==1
        path.write_text(altered.replace(valid,waking),encoding='utf-8',newline='\n')
        image=out/'premature-c1.vvp'
        r,_=run('premature-c1-compile',[compiler,'-g2012','-s','f2xm1_numeric_slice_tb',*parameters,
                                       '-o',image,path,*[v for v in rtl if v!=core],bench])
        assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run('premature-c1',[runtime,image,'+vectors='+str(reduced_fixture),'+count='+str(len(boundary_rows))])
        assert r.returncode!=0 and b'C1 only after full ST0 payload' in r.stdout,'premature-c1'
        killed['premature-c1']=meta
    receipt=dict(schema='palim8087-f2xm1-numeric-slice-v1',passed=True,observations_sha256=sha(a.observations),experimental_vectors=len(rows),expanded_precision_vectors=precision_rows,expanded_profile=bool(a.precision_observations),precision_observations_sha256=sha(a.precision_observations) if a.precision_observations else None,precision_retirement_sha256=sha(a.precision_retirement) if a.precision_retirement else None,admitted_vectors=admitted,ambiguous_vectors=ambiguities,domain_PC_rejections=invalid,RTL_checks=rtl_checks,steps=steps,detected_faults=killed,
        general_pc53_vectors=pc53_rows,pc53_observations_sha256=sha(a.pc53_observations) if a.pc53_observations else None,
        general_pc24_vectors=pc24_rows,pc24_observations_sha256=sha(a.pc24_observations) if a.pc24_observations else None,
        general_pc3_vectors=general_rows,general_observations_sha256=sha(a.general_observations) if a.general_observations else None,
        minimum_vectors=minimum_vectors,minimum_capture_sha256=sha(a.minimum_exponent) if a.minimum_exponent else None,
        masked_vectors=masked_vectors,masked_capture_sha256=sha(a.masked_underflow) if a.masked_underflow else None,
        reduced_vectors=reduced_vectors,reduced_capture_sha256=sha(a.reduced_underflow) if a.reduced_underflow else None,
        nearest_vectors=nearest_vectors,nearest_capture_sha256=sha(a.nearest_underflow) if a.nearest_underflow else None,
        double_round_capture_sha256=sha(a.double_round_observations) if a.double_round_observations else None,
        divisor_capture_sha256=sha(a.divisor_observations) if a.divisor_observations else None,
        directed_vectors=len(directed_rows),
        directed_capture_sha256=sha(a.directed_observations) if a.directed_observations else None,
        directed_c1_capture_sha256=sha(a.directed_c1_observations) if a.directed_c1_observations else None,
        full_masked_vectors=len(full_rows),
        full_c1_capture_sha256=sha(a.full_c1_observations) if a.full_c1_observations else None,
        full_narrow_capture_sha256=sha(a.full_narrow_observations) if a.full_narrow_observations else None,
        reduced_narrow_capture_sha256=sha(a.reduced_narrow_observations) if a.reduced_narrow_observations else None,
        full_nearest_capture_sha256=sha(a.full_nearest_observations) if a.full_nearest_observations else None,
        full_directed_capture_sha256=sha(a.full_directed_observations) if a.full_directed_observations else None,
        exact_divisor_vectors=len(exact_rows),
        exact_divisor_capture_sha256=sha(a.exact_divisor_observations) if a.exact_divisor_observations else None,
        fixture_sha256=sha(fixture),source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        published_input_receipts_sha256={f:sha(ROOT/f) for f in receipts},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},experimental_numeric_F2XM1=True,default_numeric_F2XM1_enabled=False,
        native_capture=False,original_instruction_timing=False,physical_control_profile_qualified=False,
        limitation='Opt-in normalized laboratory: admitted words in the selected opt-in profile, canonical tags, single ST0 replacement and P after write. Ambiguity/domain/PC/empty/special remain diagnostics, not native exceptions. Minimum exponent wrap and masked PC64 nearest/chop admit U/P within their bounds. Masked PC24/PC53/PC64 qualify all four modes, with U suppressed for up/down. Native entry state, IRQ and timing remain unqualified.')
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,vectors=len(rows),checks=rtl_checks,faults=len(killed),production_default_enabled=False)))


if __name__=='__main__':main()
