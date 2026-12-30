# SPDX-License-Identifier: GPL-3.0-or-later
"""General residue contract, with the separately tested raw d15 B<A edge."""
from fpatan_pc64_general_residue_reference import J,MASK,components,evaluate as core

def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if d!=15:return core(x,y)
    if not (0<yb<xb<0x7fff and x&y&J and b<a):return None
    q,t,shift,n,num,den=components(a,b,d)
    exp=16383-d-shift
    if num<8*J*den:exp-=1;num*=2
    result=(num+4*den)//(8*den)
    if exp==16383-d-shift:result=min(q,result)
    if result>=2*J:result>>=1;exp+=1
    assert J<=result<2*J
    return (exp<<64)|result,False
