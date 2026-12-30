# SPDX-License-Identifier: GPL-3.0-or-later
"""Exploratory reduced-PC FPATAN after CORDIC, based on the PC64 coordinates."""
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,C_OBS,evaluate as pc64,vector,residue


def pack_residue(r,path):
    total=r+sum(C_OBS[i]<<(15-i) for i in path)
    shift=total.bit_length()-67;assert shift>=0 or total>0
    word=(total+(4<<shift))>>(3+shift) if shift>=0 else ((total<<-shift)+4)>>3
    if word==2*J:word=J;shift+=1
    assert J<=word<2*J
    return (16383-16+shift)<<64|word


def ceil(a,b):return (a+b-1)//b


def candidates(q,path,pc):
    if pc==0:
        cell=q>>40
        return {k:pack_residue(v<<41,path) for k,v in [('chop',cell),('borrow-clamp',max(0,cell-1)),('borrow-signed',cell-1)]}
    assert pc==2
    n,k,_=residue(q);q55=q>>11;n53=n>>6
    corrections={'cubic':ceil(q**3,3*(1<<179)),'square64':ceil(n*q55,64*(12*J+n)),
                 'square53':ceil(n53*q55,12*J+n53),'square53-cubic':ceil(n53*q55,12*J),'pc64-correction':ceil(k,1<<17)}
    values={}
    for name,c in corrections.items():
        for inactive in (False,True):
            correction=0 if inactive and n53==0 else c
            values[name+('-inactive' if inactive else '')]=pack_residue(max(0,(q55-correction)>>3)<<9,path)
    return values


def evaluate(x,y,pc):
    if pc64(x,y) is None or pc not in (0,2):return None
    q,path,_=vector(x&MASK,y&MASK,(x>>64)-(y>>64));return candidates(q,path,pc)
