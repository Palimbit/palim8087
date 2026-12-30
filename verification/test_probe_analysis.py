# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic parser tests only. This file supplies NO hardware observations."""
import csv
from io import StringIO
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_8087_probe import probe_cases
from analyze_8087_probe import analyze
from load_reference import decode_extended
from store_reference import round_integer


def synthetic_log(cases):
    output=StringIO();output.write('PALIM8087_BCD_V1\r\n')
    writer=csv.writer(output);writer.writerow(['case','cw','variant','input80_be','bcd80_be','sw'])
    for case in cases:
        raw=int(case['input80'],16);sign=raw>>79
        for rc in range(4):
            for variant in range(2):
                status=0
                if case['exact_value'] is None:
                    encoded=0xffffc000000000000000;status=1
                else:
                    value=abs(decode_extended(raw))
                    if variant:magnitude,_,_=round_integer(value,sign,rc)
                    else:
                        magnitude=(value.numerator*2+value.denominator)//(2*value.denominator)
                        if case['exact_value']=='23/2':magnitude=11
                    if magnitude>=10**18:encoded=0xffffc000000000000000;status=1
                    else:
                        digits=sum(int(d)<<(4*i) for i,d in enumerate(reversed(str(magnitude))))
                        encoded=(sign<<79)|digits
                writer.writerow([case['id'],f'{0x3ff|(rc<<10):04X}',f'{variant:02X}',case['input80'],f'{encoded:020X}',f'{status:04X}'])
    return output.getvalue()


class ProbeAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=probe_cases()
        cls.manifest={'schema':'palim8087-bcd-probe-v1','cases':cls.cases,'case_count':len(cls.cases),'expected_rows':len(cls.cases)*8}
        cls.log=synthetic_log(cls.cases)

    def test_complete_synthetic_parser_fixture(self):
        result=analyze(self.log,self.manifest,'synthetic parser test')
        self.assertTrue(result['complete'])
        self.assertTrue(result['matches_intel_1990_example'])
        self.assertEqual(result['preround_mismatches'],[])
        self.assertEqual(result['raw_rc_sensitive_cases'],[])
        self.assertFalse(result['hardware_origin_verified'])
        self.assertFalse(result['clock_measurement'])

    def test_incomplete_requires_explicit_flag(self):
        partial='\n'.join(self.log.splitlines()[:4])
        with self.assertRaisesRegex(ValueError,'incomplete'):analyze(partial,self.manifest,'synthetic')
        self.assertFalse(analyze(partial,self.manifest,'synthetic',True)['complete'])

    def test_indefinite_low_bits_are_unqualified(self):
        lines=self.log.splitlines();target=next(c['id'] for c in self.cases if c['exact_value'] is None)
        for index in range(2,len(lines)):
            fields=lines[index].split(',')
            if fields[0]==target:
                fields[4]=f'{(0xffff<<64)|int(fields[1],16):020X}';lines[index]=','.join(fields)
        result=analyze('\n'.join(lines),self.manifest,'synthetic')
        self.assertNotIn(target,result['raw_rc_sensitive_cases'])
        self.assertEqual(result['indefinite_prefix_mismatches'],[])
        for row in result['results']:
            if row['case']==target:self.assertEqual(row['bcd_defined_mask_be'],'FFFF0000000000000000')

    def test_bad_indefinite_prefix_is_retained_and_reported(self):
        lines=self.log.splitlines()
        index=next(i for i in range(2,len(lines)) if lines[i].endswith(',0001'))
        fields=lines[index].split(',');fields[4]='FFFE0000000000000000';lines[index]=','.join(fields)
        result=analyze('\n'.join(lines),self.manifest,'synthetic')
        self.assertEqual(len(result['indefinite_prefix_mismatches']),1)
        self.assertEqual(result['indefinite_prefix_mismatches'][0]['bcd80_be'],fields[4])
        damaged=next(r for r in result['results'] if r['case']==fields[0] and r['cw']==fields[1] and r['variant']==fields[2])
        self.assertEqual(damaged['bcd_defined_mask_be'],'FFFF0000000000000000')

    def test_normal_sign_byte_is_documented_zero(self):
        lines=self.log.splitlines();fields=lines[2].split(',')
        fields[4]=f'{int(fields[4],16)|(0x55<<72):020X}';lines[2]=','.join(fields)
        result=analyze('\n'.join(lines),self.manifest,'synthetic')
        self.assertEqual(len(result['normal_sign_byte_mismatches']),1)
        self.assertIn(fields[0],result['raw_rc_sensitive_cases'])

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):analyze(self.log+self.log.splitlines()[2]+'\n',self.manifest,'synthetic')

    def test_wrong_input_rejected(self):
        damaged=self.log.replace(self.cases[0]['input80'],'0'*20,1)
        with self.assertRaisesRegex(ValueError,'input does not match'):analyze(damaged,self.manifest,'synthetic')

    def test_wrong_control_rejected(self):
        with self.assertRaisesRegex(ValueError,'control'):analyze(self.log.replace(',03FF,',',037F,',1),self.manifest,'synthetic')

    def test_before_status_mismatch_is_reported(self):
        row=self.log.splitlines()
        # Corrupt one pre-rounded valid result without changing input identity.
        fields=row[3].split(',');fields[4]='0'*20;fields[5]='0001';row[3]=','.join(fields)
        result=analyze('\n'.join(row),self.manifest,'synthetic')
        self.assertTrue(result['preround_mismatches'])


if __name__=='__main__':unittest.main()
