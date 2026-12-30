# SPDX-License-Identifier: GPL-3.0-or-later
"""Own deterministic quadratic-boundary search; no software answers used."""
from f2xm1_seed_envelope_reference import BLOW,evaluate


def generate(limit=12000000,count=2):
    hits=[];aliases=0;lower=1<<48;width=(1<<48)-(1<<31)
    for index in range(limit):
        k=lower+((index*0x9e3779b97f4a7c15)%width);sig=k<<15
        for _ in range(4):sig=(k<<15)+(sig*sig*BLOW>>150)
        for delta in [0,1]:
            s=sig+delta;raw=(16366<<64)|s;p=(s<<150)-s*s*BLOW;q=p-s*s
            if p>>165!=q>>165:
                aliases+=1;pred=evaluate(raw)
                if pred['ambiguous']:
                    hits.append(dict(angle=f'{raw:020X}',prediction=pred,index=index))
                    if len(hits)==count:break
        if len(hits)==count:break
    return dict(tried=index+1,aliases=aliases,results=hits)
