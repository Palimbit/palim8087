# SPDX-License-Identifier: GPL-3.0-or-later
"""Input-only reuse of own frozen context matrix; no native result expected."""
from scale_nan_remainder_c2_reference import remainder_vectors,scale_vectors

def observations():
 c2=list(remainder_vectors());nan=list(scale_vectors())
 for config in range(64,68):
  for prior in range(16):
   for pair in range(9):
    original=(c2[config*144+prior*9+pair]>>117).to_bytes(94,'little')
    for top in range(8):
     im=bytearray(original);sw=int.from_bytes(im[2:4],'little');oldtop=sw>>11&7;tags=int.from_bytes(im[4:6],'little');ta=tags>>(2*oldtop)&3;tb=tags>>(2*((oldtop+1)%8))&3
     im[2:4]=((sw&~0x3800)|(top<<11)).to_bytes(2,'little')
     im[4:6]=sum((ta if s==top else tb if s==(top+1)%8 else 0)<<(2*s) for s in range(8)).to_bytes(2,'little')
     yield 'RC2',f'FPREM-C2-m{config&3}-cc{prior}-pair{pair}-top{top}',bytes(im),'d9 f8'
 for config in range(32,64):
  if (config>>1&3)==1:continue
  for case in range(126):
   im=(nan[config*126+case]>>117).to_bytes(94,'little')
   yield 'SNN',f'FSCALE-NaN-control{config}-case{case}',im,'d9 fd'
   if case in [120,121]:
    changed=bytearray(im);changed[0]^=2
    yield 'SNN',f'FSCALE-NaN-control{config}-case{case}-D-unmasked',bytes(changed),'d9 fd'
