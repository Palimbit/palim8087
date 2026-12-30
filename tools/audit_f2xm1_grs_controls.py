# SPDX-License-Identifier: GPL-3.0-or-later
"""RAM-only audit of pinned public reverse-engineering metadata, not a decoder.

No ROM/listing/opcode words, translated microprogram or third-party code is
saved. Output is limited to counts and explicitly unresolved research leads.
"""
import argparse,hashlib,json,re,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE='https://raw.githubusercontent.com/a-mcego/granite/'
ASSETS={
 'listing':('58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt',101452,'74fc33b8d01e1fc00fdc2f37256fd3383337e5f18dacce34ae86af6deeb0c088'),
 'documentation':('745f0a9c6d4fdfc1b5d6c41b6ae0d2a98a4be03d/tools/8087mc/bin/8087.md',7489,'b3e2cbb165d3aab8d15d7b7a32f9c98edb34f1db3d55354ce4141cb9b8f1ad52')}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);texts={};assets={}
    for name,(path,size,digest) in ASSETS.items():
        data=urllib.request.urlopen(BASE+path,timeout=30).read()
        assert len(data)==size and hashlib.sha256(data).hexdigest()==digest
        texts[name]=data.decode();assets[name]=dict(url=BASE+path,bytes=size,sha256=digest,retained=False)
    rows={}
    for line in texts['listing'].splitlines():
        match=re.match(r'^#(\d{4})\t[^\t]*\t[0-9a-f]{4}\t(.*)$',line)
        if match:rows[int(match[1])]=match[2]
    assert len(rows)==1648
    window=[rows[i] for i in range(900,1002)]
    assert sum('call J14,' in v for v in window)==1
    assert 'tmpC?' in rows[950] and 'fracB' in rows[950]
    assert 'tmpC?' in rows[951] and 'Bop_inY' in rows[951]
    assert '[0x16]' in rows[866]
    assert 'fracA' in rows[995] and 'Bop_outX' in rows[995]
    assert '0x10: sumreg' in texts['documentation'] and '0x11: sumreg and 3 rounding bits' in texts['documentation']
    assert 'J14: \n' in texts['documentation'].replace('\r\n','\n')
    questions=[
        dict(id='fraction-versus-full-residual',status='unqualified',finding='Same residual temporary is routed to fractionB and another operand destination before the arithmetic helpers. Published docs do not establish all low-bit effects.'),
        dict(id='helper-return-low-fields',status='unqualified',finding='One J14 call precedes the factor loop; its helper references the quotient register. The pinned operation documentation leaves J14 undefined. Calling it a fully decoded division/GRS interface would overstate the evidence.'),
        dict(id='modified-transfer-and-scale',status='unqualified',finding='A modified shifted transfer, right shifts and conditional left shift appear in the reconstruction region. Exact scale/low-field predicates remain unresolved.'),
        dict(id='final-round-before-fraction-copy',status='unqualified',finding='The final copy uses the fraction-only sum selector. Controls before that copy, rather than the copy alone, must settle rounding and low-bit lifetime.')]
    result=dict(schema='palim8087-f2xm1-grs-control-audit-v1',passed=True,assets=assets,
        consulted_windows=dict(F2XM1=[900,1001],J14=[859,867]),metadata_checks=7,
        findings=questions,native_capture=False,original_controls_qualified=False,RTL_changed=False,
        listing_retained=False,ROM_or_microprogram_distributed=False,third_party_code_imported=False,
        rights='Granite repository GPL-3.0; documentation consulted, no code imported. Original Intel ROM rights unknown; listing viewed only in RAM. Prior exposure retained, no unexposed clean-room claim.',
        source_git_lf_sha256={'tools/audit_f2xm1_grs_controls.py':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()},
        qualification='Metadata-only primary reverse-engineering consultation at pinned revisions. No assignment of opaque controls and no copied opcode words or translated microprogram.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,pinned_assets=len(assets),metadata_checks=7,unresolved_questions=len(questions))))

if __name__=='__main__':main()
