# SPDX-License-Identifier: GPL-3.0-or-later
"""Own fixed-anchor GRS bit-pattern hypotheses, NOT native control selection.

Jam fields are physically added as bits here. Their low bit is not thereby
proved to denote an exact real value or a reversible tail interval.
"""
SCALE=192

def field(value,drop,jam,mask):
    assert 0<=drop<SCALE and value>=0 and 0<=mask<8
    word,tail=divmod(value,1<<drop)
    if jam:word|=int(bool(tail))
    filtered=(word&~7)|(word&mask)
    return filtered<<drop,dict(drop=drop,word=word,tail_nonzero=bool(tail),GRS=word&7,filtered=filtered)

def step(n,d,index,bits,anchor,jam,mask,site,order,normalize):
    assert n%(1<<index)==0 and d%(1<<index)==0
    exact=n+((n+d)>>index)
    exponent=-index if anchor=='factor' else exact.bit_length()-1-SCALE
    if anchor=='factor-plus-one':exponent=-index+1
    drop=SCALE+exponent-bits+1
    terms=[n,(n+d)>>index] if order=='combined' else [n,n>>index,d>>index]
    fields=[field(v,drop,jam,mask if site=='operands' else 7) for v in terms]
    value=sum(v for v,_ in fields)
    before=value
    if normalize:
        newdrop=max(0,value.bit_length()-bits)
        value,output=field(value,newdrop,jam,mask if site=='result' else 7)
    else:value,output=field(value,drop,False,mask if site=='result' else 7)
    return value,dict(index=index,anchor_exponent=exponent,unit_power=drop-SCALE,
        operands=[f for _,f in fields],sum_before_normalize=before,output=output,numerator=value)

def reconstruct(n,d,decisions,controls,trace=False):
    states=[]
    for i in reversed(decisions):
        n,s=step(n,d,i,**controls)
        if trace:states.append(s)
    return n,states
