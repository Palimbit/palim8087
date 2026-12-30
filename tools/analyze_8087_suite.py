# SPDX-License-Identifier: GPL-3.0-or-later
"""Check a complete DOS collection. Integrity is separate from numerical fidelity."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from analyze_8087_probe import analyze as analyze_bcd


FIELDS=['case','crc16','cw','poll_sw','status','pit_start','pit_end','env_le','save_le','memory_le']


def analyze_module(text,manifest,module,allow_incomplete=False):
    lines=text.rstrip('\x1a\r\n ').splitlines()
    if not lines:raise ValueError('empty module log')
    header=lines[0].split(',')
    if len(header)!=7 or header[:3]!=['PALIM8087_SUITE_V1',manifest['suite_id'],module['tag']]:
        raise ValueError('wrong suite/module header')
    if any(not re.fullmatch('[0-9A-Fa-f]{4}',v) for v in header[3:]):raise ValueError('invalid metadata')
    if int(header[3],16)!=module['case_count']:raise ValueError('wrong module count')
    reader=csv.DictReader(io.StringIO('\n'.join(lines[1:])))
    if reader.fieldnames!=FIELDS:raise ValueError('wrong CSV fields')
    cases={c['id']:c for c in module['cases']};seen=set();rows=[]
    if len(cases)!=module['case_count']:raise ValueError('invalid manifest case inventory')
    for row in reader:
        if set(row)!=set(FIELDS) or any(v is None for v in row.values()):raise ValueError('malformed row')
        row={k:v.upper() for k,v in row.items()}
        if row['case'] not in cases or row['case'] in seen:raise ValueError('unknown/duplicate case')
        case=cases[row['case']];seen.add(row['case'])
        sizes=dict(case=4,crc16=4,cw=4,poll_sw=4,status=2,pit_start=4,pit_end=4,
                   env_le=28,save_le=188,memory_le=case['capture']*2)
        for field,size in sizes.items():
            if not re.fullmatch('[0-9A-F]{'+str(size)+'}',row[field]):raise ValueError('invalid field width/hex: '+field)
        if row['crc16']!=case['crc16'] or row['cw']!=case['cw']:raise ValueError('input CRC/control word differs from manifest')
        if int(row['status'],16) not in [0,1,3]:raise ValueError('unknown runner status')
        if not case['timing'] and (row['pit_start']!='FFFF' or row['pit_end']!='FFFF'):
            raise ValueError('untimed case has timing samples')
        rows.append(row)
    complete=len(seen)==module['case_count']
    if not complete and not allow_incomplete:raise ValueError(f'incomplete module {module["tag"]}')
    return dict(tag=module['tag'],complete=complete,rows=len(rows),timeouts=[r['case'] for r in rows if r['status']=='01'],
                recovery_failures=[r['case'] for r in rows if r['status']=='03'],raw_results=rows,
                cs=header[4],dos_version_ax=header[5],equipment_ax=header[6])


def analyze_directory(directory,manifest,origin,allow_incomplete=False):
    if manifest.get('schema')!='palim8087-suite-v1':raise ValueError('wrong manifest schema')
    if (directory/'SUITE.ID').read_text(encoding='ascii').strip()!=manifest['suite_id']:raise ValueError('wrong SUITE.ID')
    results=[];missing=[];hashes={}
    for module in manifest['modules']:
        path=directory/(module['tag']+'.TXT')
        if not path.is_file():missing.append(path.name);continue
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        text=path.read_text(encoding='ascii')
        if module['kind']=='bcd':
            r=analyze_bcd(text,module['manifest'],origin,allow_incomplete)
            results.append(dict(tag=module['tag'],complete=r['complete'],rows=r['rows'],bcd_analysis=r))
        else:results.append(analyze_module(text,manifest,module,allow_incomplete))
    # Batch completion and module exit status are independently checked.
    expected={m['tag'] for m in manifest['modules']};statuses={}
    status_path=directory/'STATUS.CSV'
    if status_path.is_file():
        rows=csv.DictReader(status_path.read_text(encoding='ascii').splitlines())
        if rows.fieldnames!=['module','status']:raise ValueError('invalid batch status header')
        for row in rows:
            if set(row)!= {'module','status'} or row['module'] not in expected or row['module'] in statuses or row['status'] not in ['collected','timeout']:
                raise ValueError('invalid batch status row')
            statuses[row['module']]=row['status']
    done=directory/'DONE.TXT'
    complete=not missing and all(r['complete'] for r in results) and set(statuses)==expected and done.is_file() and done.read_text(encoding='ascii').strip()=='collection-finished'
    for result in results:
        if 'timeouts' in result and result['tag'] in statuses:
            if (statuses[result['tag']]=='timeout')!=bool(result['timeouts']):raise ValueError('batch status disagrees with runner timeout rows')
    if not complete and not allow_incomplete:raise ValueError('incomplete collection, batch status or final marker')
    for filename in ['SUITE.ID','STATUS.CSV','DONE.TXT']:
        path=directory/filename
        if path.is_file():hashes[filename]=hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(schema='palim8087-suite-analysis-v1',suite_id=manifest['suite_id'],declared_origin=origin,
                hardware_origin_verified=False,numerical_pass=None,clock_identification=False,stepping_identification=False,
                complete=complete,missing=missing,statuses=statuses,log_sha256=hashes,modules=results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path);parser.add_argument('--manifest',required=True,type=Path)
    parser.add_argument('--origin',required=True);parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--allow-incomplete',action='store_true');args=parser.parse_args()
    if args.output.resolve().is_relative_to(args.directory.resolve()) or args.output.resolve()==args.manifest.resolve() or args.output.exists():
        parser.error('analysis output must be a new file outside the raw collection and must not replace the manifest')
    result=analyze_directory(args.directory,json.loads(args.manifest.read_text()),args.origin,args.allow_incomplete)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['complete','hardware_origin_verified','numerical_pass','missing']}))


if __name__=='__main__':main()
