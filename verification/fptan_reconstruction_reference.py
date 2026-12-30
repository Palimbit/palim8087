# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit arithmetic hypotheses, compared to E8087 software, not silicon.

Constants are regenerated from project rational intervals, never ROM words.
No selected profile is installed in RTL or used as a hardware oracle.
"""
from dataclasses import dataclass,asdict
from fractions import Fraction
from functools import lru_cache
from itertools import product
from cordic_reduce_reference import constants
from tangent_seed_reference import encode
from tangent_reference import LIMIT


@dataclass(frozen=True)
class Profile:
    constants: str='floor67'
    include_equal: bool=False
    seed_borrow: int=1
    inverse_decrement: int=0
    jam_shift: bool=False
    y_store: int=0  # 0=67-bit fields; 1=normalized64 after rotations; 2=also seed
    final_rc: int=3
    residual: str='fraction'  # otherwise literal low-field alternatives

    def identity(self):
        return '|'.join(str(value) for value in asdict(self).values())


# Selected from the retained set BEFORE obtaining fresh follow-up answers.
FOLLOWUP=Profile(constants='nearest66',include_equal=True)


@lru_cache(None)
def angle_words(policy):
    result=[]
    for row in constants():
        i=row['index'];lo,hi=Fraction(row['lower']),Fraction(row['upper'])
        width={'floor67':67,'ceil67':67,'nearest67':67,'nearest66':66,
               'nearest65':65,'floor64':64,'nearest64':64,'jam67':67}[policy]
        a,b=lo*(1<<(width+i)),hi*(1<<(width+i))
        if policy.startswith('nearest'):a+=Fraction(1,2);b+=Fraction(1,2)
        word=a.numerator//a.denominator
        assert word==b.numerator//b.denominator,'interval does not certify constant'
        if policy=='ceil67':word+=1
        word<<=67-width
        if policy=='jam67':word|=1
        result.append(word)
    return tuple(result)


@lru_cache(None)
def prepare(raw,policy,include_equal):
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw>>79 or not sig>>63 or not 16367<=exponent<=16382 or raw>LIMIT:
        raise ValueError('outside experimental reconstruction domain')
    residual=sig<<(exponent-16364);q=0
    for i in range(16382-exponent,16):
        threshold=angle_words(policy)[i]<<(15-i)
        if residual>threshold or include_equal and residual==threshold:
            residual-=threshold;q|=1<<(15-i)
    assert 0<=residual<1<<67
    return residual,residual>>3,q


def shift(value,distance,jam=False):
    if distance<0:raise ValueError('right-shift distance')
    if not distance:return value
    return (value>>distance)|int(jam and bool(value&((1<<distance)-1)))


def copy_y(value,anchor):
    if not value:return 0,anchor
    data=encode(Fraction(value)*Fraction(2)**(anchor-66),3,3)
    return (data&((1<<64)-1))<<3,((data>>64)&32767)-16383


def reconstruct(raw,profile=FOLLOWUP,trace=False):
    residual,s,q=prepare(raw,profile.constants,profile.include_equal)
    return reconstruct_fields(residual,q,profile,trace)


def reconstruct_fields(residual,q,profile=FOLLOWUP,trace=False):
    """Same reconstruction, with an explicit reduction result for isolation probes."""
    if not 0<=residual<1<<67 or not 0<=q<1<<16:raise ValueError('reduction fields')
    s=residual>>3
    x=0xC000000000000000-(s*s>>96)-profile.seed_borrow
    y=12*s;anchor=-16
    if profile.residual=='full':y=3*residual//2
    elif profile.residual=='half-ceil':y=3*((residual+1)//2)
    elif profile.residual=='fixed-copy':y=(y>>3)<<3
    elif profile.residual!='fraction':raise ValueError('unknown residual policy')
    if profile.y_store==2:y,anchor=copy_y(y,anchor)
    steps=[]
    for i in range(15,-1,-1):
        if not q&(1<<(15-i)):continue
        old_x,old_y,old_anchor=x,y,anchor;new_anchor=max(anchor,-i)
        x=((old_x<<3)-shift(old_y,i-old_anchor,profile.jam_shift)-profile.inverse_decrement)>>3
        y=shift(old_y,new_anchor-old_anchor,profile.jam_shift)+shift(old_x<<3,new_anchor+i,profile.jam_shift)
        anchor=new_anchor
        if y>=1<<67:y=shift(y,1,profile.jam_shift);anchor+=1
        if profile.y_store:y,anchor=copy_y(y,anchor)
        assert 0<x<1<<64 and 0<=y<1<<67
        if trace:steps.append(dict(index=i,x_fraction=f'{x:016X}',y_fields=f'{y:017X}',y_anchor=anchor))
    assert x>0 and y>0
    result=dict(x=f'{((16383<<64)|x):020X}',
        y=f'{encode(Fraction(y)*Fraction(2)**(anchor-66),3,profile.final_rc):020X}',
        residual=f'{residual:017X}',copied_fraction=f'{s:016X}',decisions=f'{q:04X}')
    if trace:result['steps']=steps
    return result


def profiles():
    variants={Profile(seed_borrow=b,inverse_decrement=d,jam_shift=j,y_store=y,final_rc=r)
        for b,d,j,y,r in product([0,1],[0,1],[False,True],range(3),[0,3])}
    variants.update(Profile(constants=c,include_equal=ge) for c,ge in product(
        ['floor67','ceil67','nearest67','nearest66','nearest65','floor64','nearest64','jam67'],[False,True]))
    variants.update(Profile(residual=r) for r in ['full','half-ceil','fixed-copy'])
    return sorted(variants,key=lambda p:p.identity())


def small_seed(raw):
    """Software-constrained endpoint hypothesis; native path threshold unqualified."""
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1);k=16383-exponent
    if raw>>79 or not sig>>63 or not 17<=k<=82:raise ValueError('small seed domain')
    if k>=64:return '3FFF8000000000000000',f'{raw:020X}'
    x=(16383<<64)|(0xC000000000000000-(sig*sig>>(64+2*k))-1)
    y=encode(Fraction(3,2)*Fraction(sig)*Fraction(2)**(-k-63),3,3)
    return f'{x:020X}',f'{y:020X}'
