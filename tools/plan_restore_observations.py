# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate bounded original-8087 restore observations without inventing native IR/B."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()


def verify(manifest):
    module=next(m for m in manifest['modules'] if m['tag']=='RST00');cases=module['cases'];assert len(cases)==42
    flags_list=[1,2,4,8,16,32,63]
    expected={f'{op}-{state}-flags{flags:02X}' for op in ['FLDENV','FRSTOR'] for state in ['masked-IEM0','masked-IEM1','pending-IEM1'] for flags in flags_list}
    assert {c['name'] for c in cases}==expected
    rows=[]
    for c in cases:
        assert c['group']=='RST' and c['cw']=='03FF' and c['capture']==6 and not c['timing'] and c['stack80']==[]
        op,tail=c['name'].split('-',1);state,raw_flags=tail.rsplit('-flags',1);flags=int(raw_flags,16);full=op=='FRSTOR'
        env=bytes.fromhex(c['memory_le']);assert len(env)==(94 if full else 14)
        cw=0x37f if state=='masked-IEM0' else 0x3ff^flags if state=='pending-IEM1' else 0x3ff
        assert int.from_bytes(env[:2],'little')==cw
        assert int.from_bytes(env[2:4],'little')==(flags_list.index(flags)<<11)|0x0200|flags
        assert env[4:14]==bytes.fromhex('1b1b4523451378560040')
        if full:assert env[14:]==b''.join(int(s,16).to_bytes(10,'little') for s in manifest['anchors80'])
        code=bytes.fromhex(c['compiled_code_le']);assert len(code)==19
        assert code[:2]==(b'\xdd\x26' if full else b'\xd9\x26') and code[4]==0xbb
        assert code[7:9]==code[17:19]==b'\xff\xd3'
        assert code[9:11]==b'\xdd\x3e' and code[13:15]==b'\xd9\x3e'
        sw=int.from_bytes(code[11:13],'little');cw_out=int.from_bytes(code[15:17],'little');assert cw_out==sw+2 and sw+6<=65536
        rows.append(dict(module='RST00',id=c['id'],name=c['name'],incoming_CW=f'{cw:04X}',incoming_flags=f'{flags:02X}',
            code_bytes=19,compiled_code_sha256=sha(code),capture_bytes=6,after_SW=0,after_CW=2,sentinel=4))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    raw=args.manifest.read_bytes();manifest=json.loads(raw);rows=verify(manifest)
    mutations=['missing-case','pending-IEM0','wrong-flags','wrong-load-opcode','WAIT-entry','missing-delay','overlap-CW','short-capture']
    for name in mutations:
        damaged=copy.deepcopy(manifest);cases=next(m['cases'] for m in damaged['modules'] if m['tag']=='RST00');c=cases[0]
        if name=='pending-IEM0':c=next(c for c in cases if 'pending-IEM1' in c['name'])
        code=bytearray.fromhex(c['compiled_code_le']);env=bytearray.fromhex(c['memory_le'])
        if name=='missing-case':cases.pop()
        elif name=='pending-IEM0':env[0]&=0x7f
        elif name=='wrong-flags':env[2]^=1
        elif name=='wrong-load-opcode':code[1]=0x2e
        elif name=='WAIT-entry':code[0]=0x9b
        elif name=='missing-delay':code[7:9]=b'\x90\x90'
        elif name=='overlap-CW':code[15:17]=code[11:13]
        elif name=='short-capture':c['capture']=4
        c['compiled_code_le']=code.hex();c['memory_le']=env.hex()
        try:verify(damaged)
        except AssertionError:pass
        else:raise AssertionError('undetected '+name)
    sources=['tools/plan_restore_observations.py','verification/probe_suite_cases.py','diagnostics/suite_runner.asm',
             'tools/build_8087_suite.py','tools/check_8087_suite.py','verification/suite_dos_harness.py']
    result=dict(schema='palim8087-restore-observation-plan-v1',suite_id=manifest['suite_id'],manifest_sha256=sha(raw),cases=rows,
        corruption_controls_rejected=mutations,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        hardware_executed=False,native_verdict='INCONCLUSIVE',native_IRQ_edge_qualified=False,
        limitations='Incoming B/IR=0 with independent flags/masks, both masked IEM and pending IEM1; no active/stale/remasked image answer embedded. No WAIT/FNENI in pending body. Bounded delays and intercepted synthetic output do not prove native completion, IR/B or pad edges; original reaction remains to be observed. Collector clears exceptions before cleanup WAIT.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,cases=len(rows),corruptions_rejected=len(mutations),native_verdict='INCONCLUSIVE')))


if __name__=='__main__':main()
