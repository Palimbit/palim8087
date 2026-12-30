# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate/check normalized atan constants from rational bounds, never ROM data."""
import argparse,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from cordic_reduce_reference import table
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    target=ROOT/'rtl/experimental/palim8087_cordic_reduce.sv';text=target.read_text(encoding='utf-8')
    generated=table();pattern=r'    // BEGIN GENERATED MATHEMATICAL CONSTANTS.*?    // END GENERATED MATHEMATICAL CONSTANTS'
    if args.check:
        match=re.search(pattern,text,re.S);assert match and match.group()==generated,'constant block differs'
    else:
        if '    // TABLE_PLACEHOLDER' in text:text=text.replace('    // TABLE_PLACEHOLDER',generated)
        else:text,count=re.subn(pattern,lambda _:generated,text,flags=re.S);assert count==1
        target.write_text(text,encoding='utf-8',newline='\n')
    print('16 mathematical constants checked' if args.check else '16 mathematical constants generated')
if __name__=='__main__':main()
