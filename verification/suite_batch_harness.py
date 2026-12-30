# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded model of the generated BAT subset, not a COMMAND.COM emulator."""
import re


def execute(text,modules,occupied=(),fail_module=None,exit_code=0,missing=None):
    lines=text.splitlines();labels={line[1:].upper():i for i,line in enumerate(lines) if line.startswith(':')}
    files={m['tag']+'.COM':b'program' for m in modules};files['SUITE.ID']=b'suite-id\r\n'
    if missing:files.pop(missing)
    dirs=set(occupied);env={};level=0;pc=0;calls=[]
    for _ in range(10000):
        if pc>=len(lines):break
        line=lines[pc];pc+=1
        line=re.sub(r'%([^%]+)%',lambda m:env.get(m[1],''),line)
        if not line or line.startswith(':') or line.lower().startswith('rem ') or line.lower()=='echo off':continue
        match=re.fullmatch(r'if not exist (\S+) goto (\S+)',line,re.I)
        if match:
            name=match[1];exists=(name[:-4] in dirs) if name.upper().endswith('\\NUL') else name in files
            if not exists:pc=labels[match[2].upper()]
            continue
        match=re.fullmatch(r'if errorlevel (\d+) goto (\S+)',line,re.I)
        if match:
            if level>=int(match[1]):pc=labels[match[2].upper()]
            continue
        if line.startswith('goto '):pc=labels[line[5:].upper()];continue
        if line.startswith('set '):key,value=line[4:].split('=',1);env[key]=value;continue
        if line.startswith('md '):
            name=line[3:];assert name not in dirs,'overwrites existing run';dirs.add(name);level=0;continue
        if line.startswith('copy '):
            source,target=line[5:].split(' > ')[0].split();files[target]=files[source];level=0;continue
        if line.startswith('echo '):
            match=re.fullmatch(r'echo (.*?)(>>?)\s*(\S+)',line)
            if match:
                content,mode,name=match.groups()
                files[name]=(files.get(name,b'') if mode=='>>' else b'')+(content+'\r\n').encode()
            continue
        match=re.fullmatch(r'(\w+) > (\S+)',line)
        if match:
            tag,target=match.groups();assert tag+'.COM' in files
            calls.append(tag);files[target]=b'synthetic log\r\n';level=exit_code if tag==fail_module else 0;continue
        raise AssertionError('unmodeled BAT statement: '+line)
    else:raise AssertionError('BAT control flow did not finish')
    return dict(files=files,dirs=dirs,calls=calls)


def check(text,modules):
    tags=[m['tag'] for m in modules];checks=0
    result=execute(text,modules,occupied=['RUN0001'])
    assert result['calls']==tags and 'RUN0002\\DONE.TXT' in result['files'];checks+=1
    assert result['files']['RUN0002\\STATUS.CSV'].decode().splitlines()==['module,status']+[t+',collected' for t in tags];checks+=1
    for code in [1,2,3]:
        tag=tags[len(tags)//2];r=execute(text,modules,fail_module=tag,exit_code=code)
        if code==2:
            assert r['calls']==tags and 'RUN0001\\DONE.TXT' in r['files']
            assert (tag+',timeout').encode() in r['files']['RUN0001\\STATUS.CSV']
        else:assert r['calls']==tags[:tags.index(tag)+1] and 'RUN0001\\DONE.TXT' not in r['files']
        checks+=1
    r=execute(text,modules,occupied=[f'RUN{i:04d}' for i in range(1,33)])
    assert not r['calls'] and len(r['dirs'])==32;checks+=1
    for tag in tags:
        r=execute(text,modules,missing=tag+'.COM');assert not r['calls'] and not r['dirs'];checks+=1
    return checks
