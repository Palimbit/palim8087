# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate a DOS BCD probe log without certifying its hardware origin."""
import argparse
import csv
from fractions import Fraction
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from store_reference import round_integer
from load_reference import decode_extended


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def decode_bcd(raw):
    digits=[(raw>>(4*i))&15 for i in range(18)]
    if any(d>9 for d in digits):return None
    integer=sum(d*10**i for i,d in enumerate(digits))
    return ('-' if raw>>79 else '')+str(integer)


def analyze(text,manifest,origin,allow_incomplete=False):
    if manifest.get('schema')!='palim8087-bcd-probe-v1':raise ValueError('wrong probe manifest schema')
    cases={c['id']:c for c in manifest['cases']}
    if len(cases)!=manifest['case_count']:raise ValueError('duplicate/missing manifest cases')
    if manifest['expected_rows']!=len(cases)*8:raise ValueError('manifest does not describe the complete RC/variant matrix')
    lines=text.rstrip('\x1a\r\n ').splitlines()
    if not lines or lines[0]!='PALIM8087_BCD_V1':raise ValueError('missing probe version header')
    reader=csv.DictReader(StringIO('\n'.join(lines[1:])))
    expected_fields=['case','cw','variant','input80_be','bcd80_be','sw']
    if reader.fieldnames!=expected_fields:raise ValueError('wrong CSV header')
    lengths={'case':4,'cw':4,'variant':2,'input80_be':20,'bcd80_be':20,'sw':4}
    rows=[];seen=set();raw_outputs={};mismatches=[];erratum=None;indefinite_mismatches=[];reserved_mismatches=[]
    for row in reader:
        if set(row)!=set(expected_fields) or any(row[k] is None or not re.fullmatch('[0-9A-Fa-f]{'+str(n)+'}',row[k]) for k,n in lengths.items()):
            raise ValueError('malformed or non-hex CSV row')
        row={k:v.upper() for k,v in row.items()}
        if row['case'] not in cases:raise ValueError('unknown case ID')
        cw=int(row['cw'],16);variant=int(row['variant'],16)
        if cw not in [0x3ff,0x7ff,0xbff,0xfff] or variant not in [0,1]:raise ValueError('unexpected control word or variant')
        if row['input80_be']!=cases[row['case']]['input80']:raise ValueError('input does not match manifest')
        key=(row['case'],cw,variant)
        if key in seen:raise ValueError('duplicate result row')
        seen.add(key)
        raw=int(row['bcd80_be'],16);value=decode_bcd(raw);status=int(row['sw'],16)
        indefinite=bool(status&1) and raw>>64==0xffff
        # Visually verified Intel July 1980 S-76, table S-29: normal sign-byte
        # bits 78:72 are zero; indefinite has 79:64 all ones and 63:0 undefined.
        defined_mask=(0xffff<<64) if status&1 else (1<<80)-1
        if status&1 and not indefinite:indefinite_mismatches.append(row)
        if not status&1 and value is not None and (raw>>72)&127:reserved_mismatches.append(row)
        rows.append({**row,'numeric_value':value,'invalid_flag':bool(status&1),'precision_flag':bool(status&32),
                     'documented_indefinite_encoding':indefinite,'bcd_defined_mask_be':f'{defined_mask:020X}'})
        if variant==0:
            raw_outputs.setdefault(row['case'],set()).add((defined_mask,raw&defined_mask))
            if cases[row['case']]['exact_value']=='23/2' and cw==0x3ff:erratum=value
        elif cases[row['case']]['exact_value'] is not None:
            source=int(row['input80_be'],16);sign=source>>79
            magnitude=abs(decode_extended(source));rounded,_,_=round_integer(magnitude,sign,(cw>>10)&3)
            if rounded<10**18:
                expected=('-' if sign else '')+str(rounded)
                if value!=expected or status&1:mismatches.append({'case':row['case'],'cw':row['cw'],'expected':expected,'observed':value,'sw':row['sw']})
    complete=len(rows)==manifest['expected_rows']
    if not complete and not allow_incomplete:raise ValueError(f'incomplete probe: {len(rows)}/{manifest["expected_rows"]} rows')
    return {'schema':'palim8087-bcd-probe-analysis-v2','declared_origin':origin,
            'hardware_origin_verified':False,'clock_measurement':False,'stepping_identification':False,
            'complete':complete,'rows':len(rows),'expected_rows':manifest['expected_rows'],
            'observed_11_5_nearest':erratum,'matches_intel_1990_example':None if erratum is None else erratum=='11',
            'raw_rc_sensitive_cases':sorted(k for k,v in raw_outputs.items() if len(v)>1),
            'preround_mismatches':mismatches,'indefinite_prefix_mismatches':indefinite_mismatches,
            'normal_sign_byte_mismatches':reserved_mismatches,'results':rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--origin',default='unverified user-supplied output')
    parser.add_argument('--allow-incomplete',action='store_true')
    args=parser.parse_args();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be inside project build directory')
    if output.exists():parser.error('output already exists; preserve earlier analyses')
    manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
    try:result=analyze(args.input.read_text(encoding='ascii'),manifest,args.origin,args.allow_incomplete)
    except ValueError as error:parser.error(str(error))
    result.update(input_sha256=sha(args.input),manifest_sha256=sha(args.manifest))
    output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(json.dumps({k:result[k] for k in ['complete','rows','hardware_origin_verified','observed_11_5_nearest','matches_intel_1990_example']}))


if __name__=='__main__':main()
