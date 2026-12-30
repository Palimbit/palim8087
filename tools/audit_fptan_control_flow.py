# SPDX-License-Identifier: GPL-3.0-or-later
"""Count direct edges in a pinned published decode, in RAM; never save its listing.

Reference: Angela McEgo, a-mcego/granite, revision below. Its repository is
GPL-3.0; Intel ROM rights are unknown. This original metadata-only parser does
not import the decoder, execute microcode, or qualify a hardware predicate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request

URL = ('https://raw.githubusercontent.com/a-mcego/granite/'
       '58a1c5a0edba10a63124359a85ad2cb77eee7b35/tools/8087mc/bin/8087mc_out.txt')
SHA = '74fc33b8d01e1fc00fdc2f37256fd3383337e5f18dacce34ae86af6deeb0c088'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if not args.output.resolve().is_relative_to(root/'build'):
        parser.error('output must be below build')
    data = urllib.request.urlopen(URL,timeout=30).read()
    if len(data) != 101452 or hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError('published source differs from pinned bytes')
    lines = data.decode('utf-8').splitlines()
    ops = {int(s.split('\t')[0][1:]):s.split('\t')[3] for s in lines if re.match(r'^#\d{4}\t',s)}
    result = dict(schema='palim8087-published-control-flow-audit-v1',date='2026-10-30',
        source_id='granite-8087mc-disassembly-exposure',source_url=URL,source_sha256=SHA,
        source_bytes=len(data),source_lines=len(lines),source_retained=False,
        hardware_observations=False,architectural_numeric_FPTAN_enabled=False)
    for name,lo,hi in [('square',396,408),('FPTAN_body_window',1039,1136),
                       ('precision_adjust',299,317),('multiply_body_window',359,395)]:
        window = [ops[i] for i in range(lo,hi+1)]
        result[name] = dict(start_address=lo,end_address=hi,decoded_operation_count=len(window),
            explicit_call_targets=sorted({int(x) for s in window for x in re.findall(r'call J(\d+)',s)}),
            decoded_condition_selectors=[f'0x{x:02x}' for x in sorted({int(x,16) for s in window
                for x in re.findall(r'cond=[!\(]*(0x[0-9a-f]+)',s)})],
            out_of_window_jump_targets=sorted({int(x) for s in window for x in re.findall(r'jmp->#(\d+)',s) if not lo<=int(x)<=hi}),
            return_count=sum('return' in s for s in window))
    result['square_call_addresses'] = [i for i,s in ops.items() if re.search(r'call J15\b',s)]
    result['square_unqualified_control_addresses'] = [403,405,406,407]
    result['limits'] = [
        'Direct edges in bounded windows of a published decode, not a full reachability proof or executable microprogram.',
        'Direct-call absence does not prove PC/RC independence: opaque nanomachine controls and shared exits are unqualified.',
        'The precision-adjust return uses decoded selector 0x1d; the older tentative condition table labels round-up/down 0x2d. No numeric namespace equivalence is assumed.',
        'Square selector 0x25 remains unresolved for this use; no guessed tag or PC/RC predicate is implemented.']
    assert result['square']['explicit_call_targets'] == []
    assert result['square']['out_of_window_jump_targets'] == []
    assert result['FPTAN_body_window']['explicit_call_targets'] == [15]
    assert result['precision_adjust']['explicit_call_targets'] == []
    assert result['multiply_body_window']['explicit_call_targets'] == [11]
    # Functional metadata only. These differences must not be erased when
    # interpreting SQUARE as an ordinary floating multiply followed by J11.
    assert 'fracA>>40' in ops[371] and 'imm0xb ' in ops[373]
    assert 'fracB>>30' in ops[400] and 'imm0x10 ' in ops[402]
    assert 'param=[0x12]' in ops[377] and 'param=[0x13]' in ops[405]
    assert 'param=[0x12]' in ops[379] and 'param=[0x13]' in ops[407]
    result['multiply_square_differences'] = dict(
        multiply_short_shift=40,multiply_short_counter_literal=11,
        square_short_shift=30,square_short_counter_literal=16,
        multiply_decoded_feedback_selector='0x12',square_decoded_feedback_selector='0x13',
        multiply_explicit_precision_adjust_call=True,square_explicit_precision_adjust_call=False,
        interpretation='Observed fields only; loop scheduling, condition predicates, rounding mode bits and nanomachine controls remain unqualified.')
    # Source/destination access selectors, not a translated microprogram.
    field_moves={
        'residual_fraction_copy':(1080,'0x17','0xa'),
        'square_input_fraction_copy':(1082,'0xa','0xe'),
        'square_zero_initialization':(404,'0x6','0x13'),
        'first_shift_fraction_copy':(1086,'0x15','0x10'),
        'second_shift_fraction_copy':(1088,'0x15','0x6'),
        'X_fraction_copy':(1091,'0x10','0xe'),
        'Y_sign_fraction_round_copy':(1095,'0x13','0x17'),
    }
    result['square_X_access_fields']={}
    for name,(address,source,destination) in field_moves.items():
        movement=re.fullmatch(r'\[(0x[0-9a-f]+)\][^\[]* -> \[(0x[0-9a-f]+)\].*',ops[address])
        assert movement and movement.groups()==(source,destination),(address,name)
        result['square_X_access_fields'][name]=dict(address=address,source_selector=source,destination_selector=destination)
    result['square_X_access_limits']='Access-selector observations only. Hidden carry/rounding actions and field masks are not qualified; fraction copies are not assumed to perform IEEE rounding.'
    result['parser_git_lf_sha256'] = hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    with args.output.open('x',encoding='utf-8',newline='\n') as out:
        out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['source_sha256','square','FPTAN_body_window','precision_adjust']}))


if __name__ == '__main__':
    main()
