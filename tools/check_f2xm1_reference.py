# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify own mathematical instrument and summarize, never approve chip RTL."""
import argparse,hashlib,importlib.util,json,random,shutil,sys
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def checks(m):
    total=0
    def require(condition,message):
        nonlocal total
        assert condition,message;total+=1
    def value_bounds(raw,bits=192):
        lo,hi,q,_=m.relative_bounds(raw,bits)
        x=Fraction(raw&((1<<64)-1))*Fraction(2)**((raw>>64)-16383-63)
        return x*Fraction(lo,1<<q),x*Fraction(hi,1<<q)
    a,b=m.ln2_words();require(Fraction(2,3)<Fraction(a,1<<192)<Fraction(b,1<<192)<Fraction(3,4),'coefficient sandwich')
    half=0x3ffe8000000000000000;lo,hi=value_bounds(half)
    require((1+lo)**2<2<(1+hi)**2,'sqrt2 anchor')
    quarter=half-(1<<64);ql,qh=value_bounds(quarter)
    require((1+ql)**2<=1+hi and (1+qh)**2>=1+lo,'doubling identity')
    require(m.pack_positive(1,-16382)==0x00018000000000000000,'minimum normal quantum')
    require(m.pack_positive(1,-16445)==1,'subnormal quantum')
    require(m.pack_positive(1,-16446)==0 and m.pack_positive(1,-16446,2)==1,'half subnormal even/up')
    require(m.pack_positive(3,-16446)==2 and m.pack_positive(3,-16446,3)==1,'subnormal odd tie')
    require(m.pack_positive((1<<65)-1,-64)==0x40008000000000000000,'binade carry tie')
    require(m.ideal(0)==0 and m.ideal(1<<79)==1<<79,'signed zero convention')
    for raw in [1,1<<63,half+1,(1<<79)|half,0x7fff8000000000000000]:
        try:m.relative_bounds(raw)
        except ValueError:total+=1
        else:raise AssertionError('outside original domain')
    unnormal=0x3fed162e46d6f26b8b80
    require(m.encoding(unnormal)=='unnormal','observed unnormal classification')
    try:m.rank(unnormal)
    except ValueError:total+=1
    else:raise AssertionError('unnormal cannot have canonical neighbor rank')
    require(m.compare(0x3fee8000000000000001,unnormal)['rne_neighbor_distance'] is None,'unnormal rank is withheld')
    predecessor=quarter-(1<<64)+(1<<63)-1
    angles={half,quarter,predecessor,quarter+1,0x00018000000000000000,0x00018000000000000001,0x0001ffffffffffffffff}
    for e in [-2,-16,-64,-128,-16381]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:angles.add(((e+16383)<<64)|sig)
    rng=random.Random(0xF2C3)
    for _ in range(64):angles.add((rng.randrange(16319,16382)<<64)|rng.randrange(1<<63,1<<64))
    previous=None
    for raw in sorted(angles):
        lo,hi=value_bounds(raw);refined_lo,refined_hi=value_bounds(raw,256)
        require(lo<=refined_lo<=refined_hi<=hi,'refined interval containment')
        require(m.ideal(raw)==m.ideal(raw,bits=256),'refined full64 rounding')
        down,near,up=[m.rank(m.ideal(raw,rc)) for rc in [1,0,2]]
        require(down<=near<=up and up-down<=1,'directed rounding neighbors')
        require(m.compare(raw,m.ideal(raw))['relative_error_less_than_three'],'mathematical quantizer error')
        if previous is not None:require(previous<lo,'strict monotonicity')
        previous=hi
        if raw>>64>1:
            al,ah=value_bounds(raw-(1<<64))
            require(2*al+al*al<=hi and 2*ah+ah*ah>=lo,'dyadic exponential identity')
    return total,len(angles)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--observations',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);sources=['verification/f2xm1_reference.py','tools/check_f2xm1_reference.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    model=out/'source/verification/f2xm1_reference.py';m=module(model,'f2xm1_original_math');passed,angles=checks(m)
    text=model.read_text(encoding='utf-8');faults={
        'halved-ln2':('return floor,floor+1','return floor//2,floor//2+1','coefficient sandwich'),
        'missing-series-tail':('return low_sum,high_sum+2*high_next,bits,n','return low_sum,high_sum,bits,n','sqrt2 anchor'),
        'flush-subnormal':('if integer==0:return 0','if integer==0 or integer.bit_length()-1+power<MIN_EXP:return 0','subnormal quantum')}
    killed={}
    for name,(old,new,message) in faults.items():
        assert text.count(old)==1;path=out/(name+'.py');path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        try:checks(module(path,'mutant_'+name.replace('-','_')))
        except AssertionError as error:assert str(error)==message;killed[name]=message
        else:raise AssertionError('undetected '+name)
    observations=json.loads(a.observations.read_text(encoding='utf-8'));assert observations['capture_checks_passed']
    grids={}
    for row in observations['results']:
        expected=m.compare(int(row['angle'],16),int(row['result'],16));assert expected==row['mathematical_comparison'];passed+=1
        key=f"PC{row['pc']}-RC{row['rc']}";g=grids.setdefault(key,dict(cases=0,nonzero=0,off_precision_grid=0,not_certified_less_than_three=0,proved_at_least_three=0,max_error_upper='0',worst_angle=None,flag_histogram={},encoding_histogram={}))
        g['cases']+=1;g['off_precision_grid']+=int(row['off_reduced_precision_grid'])
        flags=str(int(row['sw'],16)&63);g['flag_histogram'][flags]=g['flag_histogram'].get(flags,0)+1
        kind=expected['output_encoding'];g['encoding_histogram'][kind]=g['encoding_histogram'].get(kind,0)+1
        if 'relative_error_units64_upper' in expected:
            g['nonzero']+=1;error=Fraction(expected['relative_error_units64_upper'])
            g['not_certified_less_than_three']+=int(error>=3)
            g['proved_at_least_three']+=int(Fraction(expected['relative_error_units64_lower'])>=3)
            if error>Fraction(g['max_error_upper']):g['max_error_upper']=str(error);g['worst_angle']=row['angle']
    result=dict(schema='palim8087-f2xm1-reference-analysis-v1',passed=True,mathematical_checks=passed-observations['cases'],rechecked_software_cases=observations['cases'],mathematical_angles=angles,
        detected_faults=killed,observations_sha256=sha(a.observations),grids=grids,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        ln2_floor192=f'{m.ln2_words()[0]:048X}',native_capture=False,numeric_RTL_enabled=False,
        qualification='Own mathematical certificate and software characterization. No bit-exact native profile, ISA implementation, physical exceptions or timing approval. Paper 3*2^-64 accuracy discussion applies to 64-bit precision, not reduced-PC grids.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,math_checks=result['mathematical_checks'],software_cases=observations['cases'],faults=len(killed),grids=len(grids))))


if __name__=='__main__':main()
