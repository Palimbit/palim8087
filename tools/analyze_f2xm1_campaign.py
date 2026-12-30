# SPDX-License-Identifier: GPL-3.0-or-later
"""Review the F2XM1 panels of one verified DOS collection."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from analyze_8087_suite import analyze_directory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_reduced_software_reference import evaluate as general
from f2xm1_reference import PRECISIONS, encoding, relative_bounds
from f2xm1_masked_underflow_reference import documented_candidate, software_bounds
from f2xm1_division_exact_reference import potentially_exact
from f2xm1_nearest_boundary_reference import nearest_choices
from f2xm1_nearest_divisor_reference import product_bounds
from f2xm1_short_guard_reference import admission, evaluate as tiny, evaluate_minimum
from f2xm1_short_guard_reference import rounding_direction, uncertain_range
from rounding_reference import round_value
from probe_suite_cases import f2xm1_boundary_cases, f2xm1_condition_cases, f2xm1_timing_cases

BOUNDARY_CONTROLS={'F2D','F2E','F2Q','F2R','F2S','F2V','F2W'}
GROUPS={'F2C','F2U','F2N','F2P','F2T'} | BOUNDARY_CONTROLS
CW_MASK=0x1fbf


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def profile(raw,cw):
    pc=(cw>>8)&3
    rc=(cw>>10)&3
    exponent=(raw>>64)&0x7fff
    if pc in (0,2,3) and potentially_exact(raw):
        return 'short-exact-divisor-guard',None,None,False
    if exponent==1:
        if uncertain_range(raw,pc,cw):
            return 'minimum-range-guard',None,None,False
        result,flags,status=evaluate_minimum(raw,cw)
        key='minimum-wrapped' if flags&16 else 'minimum-normal'
        return (key,result,flags,False) if status=='supported' else (status,None,None,False)
    if exponent<16320:
        response=tiny(raw,rc,pc)
        if response['unsupported']:
            return 'tiny-envelope-excluded',None,None,False
        return 'tiny-envelope',response['data'],32 if raw&((1<<79)-1) else 0,False
    result,factors=general(raw,pc)
    key='general-factors' if factors else 'general-no-factors'
    return key,result,32,pc==2


def mathematical_pc53(raw,rc):
    """Round the certified mathematical interval once, to 53 bits."""
    lower,upper,width,_=relative_bounds(raw)
    significand=raw&((1<<64)-1)
    words=set()
    for bound in (lower,upper):
        product=significand*bound
        leading=product.bit_length()-1
        fraction,carry,_,_=round_value(Fraction(product,1<<leading),False,2,rc)
        biased=(raw>>64)-63-width+leading+carry
        words.add((biased<<64)|fraction)
    return sorted(words)


def hypotheses(raw,pc,rc,name,diagnostic,word,flags,tags,saved_tags):
    def describe(words,expected_flags,tag):
        expected_tags=0x3fff|(tag<<14)
        return dict(words=[f'{w:020X}' for w in words],word_matches=word in words,
                    flags=f'{expected_flags:02X}',flags_match=flags==expected_flags,
                    tags=f'{expected_tags:04X}',tags_match=tags==saved_tags==expected_tags)

    if diagnostic:
        return {'mathematical_pc53':describe(mathematical_pc53(raw,rc),32,0)}
    if name!='masked-underflow':
        return {}
    documented,tag=documented_candidate(raw,rc)
    lower,upper=software_bounds(raw,pc,rc)
    candidates=dict(
        intel_s32_mathematical=describe([documented],48,tag),
        e8087_masked=describe(sorted({lower,upper}),48 if rc in (0,3) else 32,2))
    bounded=admission(raw,pc,rc)
    if bounded is not None:
        if pc==3:
            name='experimental_pc64'+{1:'_down',2:'_up'}.get(rc,'')
        else:
            name='experimental_reduced_'+('nearest','down','up','chop')[rc]
        candidates[name]=describe([bounded],32 if rc in (1,2) else 48,2)
        direction=rounding_direction(raw,pc,rc,bounded)
        if direction is not None:
            candidates[name]['c1_prediction']=direction
    if pc in (0,2) and rc==0:
        lower,upper,quantum=product_bounds(raw,pc)
        shift=64-PRECISIONS[pc]
        lower=min(nearest_choices(lower,quantum))<<shift
        upper=max(nearest_choices(upper,quantum))<<shift
        candidates['reduced_nearest_bounds']=dict(lower=f'{lower:020X}',upper=f'{upper:020X}',
            result_within=lower<=word<=upper,promotion_possible=upper>=1<<63)
    return candidates


def get_word(bytes_le,offset):
    return int.from_bytes(bytes_le[offset:offset+2],'little')


def compare(case,row):
    if case['code']!=['d9 f0'] or len(case['stack80'])!=1 or case['timing'] or case['memory_le']:
        raise ValueError(f"unexpected {case['group']} recipe for {case['id']}")
    raw=int(case['stack80'][0],16)
    cw=int(case['cw'],16)
    name,result,flags,diagnostic=profile(raw,cw)
    base=dict(case=case['id'],group=case['group'],profile=name,pc=(cw>>8)&3,rc=(cw>>10)&3,
              input=f'{raw:020X}',declared_cw=f'{cw:04X}',diagnostic_only=diagnostic)
    if row['status']!='00':
        return dict(base,comparison='timeout' if row['status']=='01' else 'recovery-failed')
    env=bytes.fromhex(row['env_le'])
    save=bytes.fromhex(row['save_le'])
    if env==b'\x5a\xa5'*7 or save==b'\x5a\xa5'*47:
        return dict(base,comparison='missing-snapshot')
    status=get_word(env,2)
    saved_status=get_word(save,2)
    top=(status>>11)&7
    tags=get_word(env,4)
    saved_tags=get_word(save,4)
    word=int.from_bytes(save[14:24],'little')
    checks={
        'incoming-cw':(get_word(env,0)&CW_MASK,cw&CW_MASK),
        'cleanup-cw':(get_word(save,0)&CW_MASK,0x3ff&CW_MASK),
        'cleanup-flags':(saved_status&63,0),
        'top':(top,7),
        'saved-top':((saved_status>>11)&7,7),
    }
    if result is not None:
        tag=1 if result&((1<<79)-1)==0 else 0
        tags_expected=0x3fff|(tag<<14)
        checks.update(word=(word,result),flags=(status&63,flags),tags=(tags,tags_expected),
                      saved_tags=(saved_tags,tags_expected))
    differences={label:dict(observed=f'{got:X}',selected=f'{want:X}')
                 for label,(got,want) in checks.items() if got!=want}
    if diagnostic:
        outcome='different-from-e8087-diagnostic' if differences else 'matches-e8087-diagnostic'
    elif result is None:
        outcome='raw-observation'
    else:
        outcome='differs-from-project-profile' if differences else 'matches-project-profile'
    predictions=hypotheses(raw,base['pc'],base['rc'],name,diagnostic,word,status&63,tags,saved_tags)
    for candidate in predictions.values():
        if 'c1_prediction' in candidate:
            candidate['c1_matches']=candidate['c1_prediction']==(status>>9&1)
    return dict(base,comparison=outcome,differences=differences,poll_sw=row['poll_sw'],
                sampled_sw=f'{status:04X}',raw_tags=f'{tags:04X}',saved_tags=f'{saved_tags:04X}',
                result=f'{word:020X}',result_encoding=encoding(word),
                hypotheses=predictions)


def compare_followup(case,row):
    recipe=['d926','@mem_in+0','9b','d9 f0','9b','dd3e','@mem_out+0',
            '9b','d9 e5','9b','dd3e','@mem_out+2','9b','d8 d1','9b',
            'dd3e','@mem_out+4','9b']
    if (case['code']!=recipe or len(case['stack80'])!=2 or case['capture']!=6
            or case['stack80'][1]!='00018000000000000000' or case['timing']):
        raise ValueError(f"unexpected F2P recipe for {case['id']}")
    initial=bytes.fromhex(case['memory_le'])
    cw=int(case['cw'],16)
    if len(initial)!=14 or get_word(initial,0)!=cw or get_word(initial,4)!=0x0fff:
        raise ValueError(f"unexpected F2P environment for {case['id']}")
    initial_status=get_word(initial,2)
    if initial_status&~0x200!=0x3000:
        raise ValueError(f"unexpected F2P incoming SW for {case['id']}")
    info=dict(case=case['id'],group='F2P',input=case['stack80'][0],pc=(cw>>8)&3,rc=(cw>>10)&3,
              incoming_c1=initial_status>>9&1,definition='raw ordered followup')
    if row['status']!='00':
        return dict(info,comparison='timeout' if row['status']=='01' else 'recovery-failed')
    memory=bytes.fromhex(row['memory_le'])
    saved=bytes.fromhex(row['save_le'])
    env=bytes.fromhex(row['env_le'])
    sentinel=bytes.fromhex('5AA5')
    if len(memory)!=6 or memory==sentinel*3 or saved==sentinel*47 or env==sentinel*7:
        return dict(info,comparison='missing-snapshot')
    final_word=int.from_bytes(saved[14:24],'little')
    f2xm1_sw,fxam_sw,fcom_sw=(get_word(memory,offset) for offset in (0,2,4))
    return dict(info,comparison='followup-observation',result=f'{final_word:020X}',result_encoding=encoding(final_word),
                f2xm1_sw=f'{f2xm1_sw:04X}',fxam_sw=f'{fxam_sw:04X}',fcom_sw=f'{fcom_sw:04X}',
                outgoing_c1=f2xm1_sw>>9&1,raw_tags=f'{get_word(env,4):04X}',
                saved_tags=f'{get_word(saved,4):04X}',sampled_sw=f'{get_word(env,2):04X}')


def compare_boundary_control(case, row, scheduled):
    if any(case[key]!=value for key,value in scheduled[case['name']].items()):
        raise ValueError(f"unexpected boundary recipe for {case['id']}")
    _, pc_label, raw_label, variant=case['name'].split('-',3)
    rc = 0
    if case['group'] in ('F2E','F2R','F2S','F2V','F2W','F2T'):
        rounding, variant = variant.split('-', 1)
        rc = int(rounding[2:])
    info=dict(case=case['id'], group=case['group'], pc=int(pc_label[2:]), rc=rc,
              input=raw_label[1:], variant=variant)
    if row['status']!='00':
        return dict(info, comparison='timeout' if row['status']=='01' else 'recovery-failed')
    memory=bytes.fromhex(row['memory_le'])
    env=bytes.fromhex(row['env_le'])
    save=bytes.fromhex(row['save_le'])
    sentinel=b'\x5a\xa5'
    if env==sentinel*7 or save==sentinel*47 or (memory and memory==sentinel*(len(memory)//2)):
        return dict(info, comparison='missing-snapshot')
    incoming=bytes.fromhex(case['memory_le'])
    expected_cw=get_word(incoming,0) if incoming else int(case['cw'],16)
    active_cw=get_word(env,0)
    if (active_cw^expected_cw)&CW_MASK:
        return dict(info, comparison='unexpected-control-word',
                    sampled_cw=f'{active_cw:04X}', expected_cw=f'{expected_cw:04X}')
    status=get_word(env,2)
    top=(status>>11)&7
    tags=get_word(env,4)
    result=int.from_bytes(save[14:24],'little')
    value=dict(info, comparison='boundary-control-observation', result=f'{result:020X}',
               result_encoding=encoding(result), sampled_cw=f'{active_cw:04X}', sampled_sw=f'{status:04X}',
               flags=status&63, c1=(status>>9)&1, top=top, top_tag=(tags>>(2*top))&3,
               tags=f'{tags:04X}', saved_registers=[f'{int.from_bytes(save[o:o+10],"little"):020X}'
                                                    for o in range(14,94,10)])
    if case['group']=='F2T':
        value.update(pit_start=row['pit_start'],pit_end=row['pit_end'],poll_sw=row['poll_sw'])
    if case['group']=='F2Q':
        value['f2xm1_sw']=f'{get_word(memory,0):04X}'
    elif case['group'] in ('F2S','F2V','F2W'):
        initial_status=get_word(memory,0)
        seeded_status=get_word(incoming,2)
        value.update(initial_sw=f'{initial_status:04X}', initial_c1=(initial_status>>9)&1,
                     requested_c1=(seeded_status>>9)&1,
                     seeded_c1_observed=(initial_status&0x3a00)==(seeded_status&0x3a00))
        raw=int(raw_label[1:],16)
        bounded=admission(raw,info['pc'],rc)
        if bounded is not None:
            value['bounded_profile_word']=f'{bounded:020X}'
            value['bounded_profile_word_matches']=result==bounded
            direction=rounding_direction(raw,info['pc'],rc,bounded)
            if direction is not None:
                value['c1_matches_bounded_profile']=value['c1']==direction
    elif memory:
        value['lifted_quotient']=f'{int.from_bytes(memory,"little"):020X}'
    return value


def paired_division(rows, group='F2D'):
    inputs=defaultdict(dict)
    for row in rows:
        if row['group']==group and row['comparison']=='boundary-control-observation':
            inputs[(row['pc'],row['rc'],row['input'])][row['variant']]=row
    pairs=defaultdict(Counter)
    for comparisons in inputs.values():
        original=comparisons.get('f2xm1')
        if original is None:
            continue
        for variant,value in comparisons.items():
            if variant=='f2xm1':
                continue
            count=pairs[variant]
            count['observed']+=1
            count['word_agrees']+=value['result']==original['result']
            count['precision_flag_agrees']+=((value['flags']^original['flags'])&32)==0
            count['c1_agrees']+=value['c1']==original['c1']
            count['word_flags_c1_tag_agree']+=all(value[k]==original[k] for k in
                                                   ('result','flags','c1','top_tag'))
    return pairs


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--origin',required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--allow-incomplete',action='store_true')
    args=parser.parse_args()
    out=args.output.resolve()
    if out.exists() or out.is_relative_to(args.directory.resolve()) or out==args.manifest.resolve():
        parser.error('use a new output outside the collection and manifest')
    manifest=json.loads(args.manifest.read_bytes())
    collection=analyze_directory(args.directory,manifest,args.origin,args.allow_incomplete)
    inputs={case['id']:case for mod in manifest['modules'] for case in mod.get('cases',[])
            if case['group'] in GROUPS}
    if not inputs:
        parser.error('one or more F2XM1 panels are required')
    rows=[]
    scheduled={c.name:c.metadata() for c in (*f2xm1_boundary_cases(),*f2xm1_timing_cases(),*f2xm1_condition_cases())}
    for mod in collection['modules']:
        for row in mod.get('raw_results',[]):
            if row['case'] in inputs:
                case=inputs[row['case']]
                if case['group'] in BOUNDARY_CONTROLS or case['group']=='F2T':
                    rows.append(compare_boundary_control(case,row,scheduled))
                else:
                    analyze=compare_followup if case['group']=='F2P' else compare
                    rows.append(analyze(case,row))
    if collection['complete'] and len(rows)!=len(inputs):
        raise ValueError('missing F2XM1 observations in complete collection')
    bins=defaultdict(Counter)
    hypothesis_totals=defaultdict(Counter)
    for r in rows:
        bins[r['group']][r['comparison']]+=1
        for name,candidate in r.get('hypotheses',{}).items():
            if name=='reduced_nearest_bounds':
                continue
            hypothesis_totals[name]['observed']+=1
            hypothesis_totals[name]['word_matches']+=candidate['word_matches']
            hypothesis_totals[name]['all_match']+=all(candidate[key] for key in ('word_matches','flags_match','tags_match'))
    sources=('tools/analyze_f2xm1_campaign.py','tools/analyze_8087_suite.py',
             'verification/f2xm1_reduced_software_reference.py','verification/f2xm1_tiny_precision_reference.py',
             'verification/f2xm1_tiny_interval_reference.py','verification/f2xm1_reference.py',
             'verification/f2xm1_masked_underflow_reference.py','verification/f2xm1_reduced_underflow_reference.py',
             'verification/f2xm1_nearest_underflow_reference.py','verification/f2xm1_nearest_boundary_reference.py',
             'verification/f2xm1_masked_grid_reference.py','verification/f2xm1_short_guard_reference.py',
             'verification/f2xm1_division_exact_reference.py','verification/f2xm1_full_directed_reference.py',
             'verification/f2xm1_full_masked_reference.py', 'verification/f2xm1_full_narrow_reference.py',
             'verification/f2xm1_nearest_divisor_reference.py','verification/probe_suite_cases.py',
             'verification/rounding_reference.py')
    source_hashes={name:sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
                   for name in sources}
    result=dict(schema='palim8087-f2xm1-native-review-v1',suite_id=manifest['suite_id'],
                declared_origin=args.origin,hardware_origin_verified=False,numerical_pass=None,
                original_timing_qualified=False,complete_collection=collection['complete'],
                rows=len(rows),scheduled_rows=len(inputs),manifest_sha256=digest(args.manifest),
                raw_log_sha256=collection['log_sha256'],sources_sha256=source_hashes,groups=bins,
                hypotheses=hypothesis_totals,paired_division=paired_division(rows),
                paired_exact_division=paired_division(rows,'F2E'),paired_directed_rounding=paired_division(rows,'F2R'),
                results=rows)
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(rows=len(rows),groups=bins,numerical_pass=None)))


if __name__=='__main__':
    main()
