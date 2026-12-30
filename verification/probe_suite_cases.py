# SPDX-License-Identifier: GPL-3.0-or-later
"""Original, bounded 8087 observation campaign. No expected chip answers."""
from dataclasses import dataclass, field
from fractions import Fraction
from math import isqrt
from f2xm1_division_exact_reference import DIVISORS, EXACT_FRACTIONS
from load_reference import encode_normal
from tangent_reference import physical_transition_angles,LIMIT as TANGENT_LIMIT


def ext(value):
    return encode_normal(Fraction(value)) if value else 0


def raw(value):
    return int(value).to_bytes(10, 'little')


ZERO=0; ONE=ext(1); TWO=ext(2)
VALUES = {
    'zero': ZERO, 'negative-zero': 1<<79, 'one': ONE, 'minus-one': ONE|(1<<79),
    'half': ext(Fraction(1,2)), 'one-plus-ulp': ONE+1,
    'three-halves': ext(Fraction(3,2)), 'tiny-normal': (1<<64)|(1<<63),
    'maximum': (0x7ffe<<64)|((1<<64)-1),
    'denormal': 1, 'large-denormal': (1<<63)-1,
    'unnormal': (0x3fff<<64)|(1<<62), 'pseudo-zero': 0x4000<<64,
    'pseudo-denormal': 1<<63,
    'pseudo-infinity': 0x7fff<<64,
    'infinity': (0x7fff<<64)|(1<<63),
    'negative-infinity': (1<<79)|(0x7fff<<64)|(1<<63),
    'nan-low': (0x7fff<<64)|(1<<63)|0x123,
    'nan-high': (0x7fff<<64)|(3<<62)|0x456,
    'negative-nan': (1<<79)|(0x7fff<<64)|(3<<62)|0x456,
}
ANCHORS=[ext(i) for i in range(11,19)]


@dataclass
class Case:
    group: str
    name: str
    code: list
    stack: list = field(default_factory=list)  # logical ST0, ST1, ...
    memory: bytes = b''
    capture: int = 0
    cw: int = 0x3ff
    timing: bool = False
    note: str = 'observation; no chip answer embedded'

    def metadata(self):
        return dict(group=self.group,name=self.name,code=self.code,
                    stack80=[f'{v:020X}' for v in self.stack],memory_le=self.memory.hex().upper(),
                    capture=self.capture,cw=f'{self.cw:04X}',timing=self.timing,note=self.note)


def memop(escape, group, target='mem_in', offset=0):
    return [bytes([escape,(group<<3)|6]).hex(), f'@{target}+{offset}']


def regop(escape, group, index=1):
    return [bytes([escape,0xc0|(group<<3)|index]).hex()]


def f2xm1_division_controls(group, value, pc, rc, lifted_controls):
    final_cw = 0xff | (pc << 8) | (rc << 10)
    stem = f'{group}-pc{pc}-x{value:020X}-'
    if group != 'F2D':
        stem += f'rc{rc}-'
    yield Case(group, stem+'f2xm1', ['d9 f0'], [value], cw=final_cw)
    # The literals enclose mathematical log2(e); FLDL2E is observed separately.
    floor, ceiling = (0x3fff << 64 | divisor for divisor in DIVISORS)
    for name, literal in (('fldl2e', None), ('floor', floor), ('ceiling', ceiling)):
        prefix = ['d9 ea','9b','d9 c9','9b'] if literal is None else []
        middle = [] if literal is None else [literal]
        yield Case(group, stem+'direct-'+name, [*prefix,'d8 f1'], [value,*middle], cw=final_cw)
        if lifted_controls:
            lifted = value + (32 << 64)
            shared = ['d8 f1','9b','dd d9','9b','d9 c0','9b']
            saved = memop(0xdb,7,'mem_out')
            finish = ['9b','db e2','9b',*memop(0xd9,5),'9b','d9 fd','9b']
            for mode, early_pc in (('same-pc', pc), ('pc64', 3)):
                yield Case(group, stem+mode+'-'+name, [*prefix,*shared,*saved,*finish],
                           [lifted,*middle,ext(-32)], final_cw.to_bytes(2,'little'), 10,
                           (final_cw & ~0x300) | (early_pc << 8),
                           note='Observe the lifted quotient before changing PC and applying FSCALE')


def f2xm1_boundary_cases():
    """Inputs for paired division and comparison controls on an original chip."""
    divided = (
        (0, (0x000180EA9F063B2ADB84, 0x00019E24FD6D882DBFFC, 0x00018795E1B758B7AB49,
             0x0001A7D71442C990BD24, 0x00018228E05764F894BE, 0x0001A4AE6E81BC118026,
             0x0001B8AA3A9CBB30EB32, 0x0001B8AA3B295C17F0BB)),
        (2, (0x000180207695A8BD2BBE, 0x0001A00DC3E8CFF54473, 0x00018A4E9C68E75136BC,
             0x0001A66F5126F59C0AD5, 0x00018007E8EF02B17ED5, 0x0001A4227D5CA839EC66,
             0x0001B8AA3B295C17EC68, 0x0001B8AA3B295C17F0BB)),
    )
    for pc, samples in divided:
        for value in samples:
            yield from f2xm1_division_controls('F2D', value, pc, 0, True)

    for pc, values in (
        (0, (0x0001B8AA3A70B1DCC758, 0x0001B8AA3A9CBB30EB32)),
        (2, (0x0001B8AA3B295C17EAEF, 0x0001B8AA3B295C17EC68)),
    ):
        cw = 0xff | (pc << 8)
        for value in values:
            for name, opcode in (('fcom','d8 d1'), ('fcomp','d8 d9'),
                                 ('fcompp','de d9'), ('ftst','d9 e4')):
                for dm in (0,1):
                    compare_cw = (cw & ~2) | (dm << 1)
                    # The case starts with all exceptions masked. The
                    # status after F2XM1 is sampled before FNCLEX.
                    # FLDCW unmasks D only after FNCLEX. No WAIT follows
                    # the comparison, so the runner can record a trap.
                    code = (['d9 f0','9b']+memop(0xdd,7,'mem_out')
                            +['9b','db e2','9b']+memop(0xd9,5)+['9b',opcode])
                    yield Case('F2Q', f'F2Q-pc{pc}-x{value:020X}-{name}-dm{dm}', code,
                               [value, VALUES['tiny-normal']], compare_cw.to_bytes(2,'little'), 2, cw,
                               note='Observe the comparison after clearing U/P, with both denormal masks')


    for exponent in (1, 2, 16319):
        for fraction in sorted(EXACT_FRACTIONS):
            value = exponent << 64 | fraction
            for pc in (0, 2, 3):
                for rc in range(4):
                    yield from f2xm1_division_controls('F2E', value, pc, rc, False)

    # The controls disagree on the final upward increment for some of
    # these inputs while the rounded words still agree.
    for pc, samples in (
        (0, (0x00018AC9D5EC42F74EA2, 0x0001A218D5B738FAABEC, 0x0001B89876AEF5C118FD)),
        (2, (0x0001AA851EB5E852C0E2, 0x000182480495677D77BA, 0x0001A570D1C6624232DF)),
    ):
        for value in samples:
            yield from f2xm1_division_controls('F2R', value, pc, 2, True)


def f2xm1_timing_cases():
    """Record comparable PIT pairs around short, general and masked paths."""
    samples = (0, VALUES['tiny-normal'], 0x0001B8AA3A70B1DCC758, 0x3FBF8000000000000000,
               0x3FC08000000000000000, ext(Fraction(1, 4)), VALUES['half'])
    note = 'Raw PIT samples around single ESC and collector WAIT; no native cycle count'
    for pc in (0, 2, 3):
        for rc in (0, 2):
            cw = 0xff | pc << 8 | rc << 10
            for trial in range(8):
                for value in samples:
                    name = f'F2T-pc{pc}-x{value:020X}-rc{rc}-f2xm1-trial{trial}'
                    yield Case('F2T', name, ['d9 f0'], [value], cw=cw, timing=True, note=note)
                value = VALUES['tiny-normal']
                name = f'F2T-pc{pc}-x{value:020X}-rc{rc}-fdiv-trial{trial}'
                divisor = 0x3fff << 64 | DIVISORS[1]
                yield Case('F2T', name, ['d8 f1'], [value, divisor], cw=cw, timing=True, note=note)
    for trial in range(16):
        name = f'F2T-pc3-x{0:020X}-rc0-nop-trial{trial}'
        yield Case('F2T', name, ['90'], cw=0x3ff, timing=True, note=note)


def f2xm1_condition_cases():
    """Keep the incoming and outgoing C1 in the same bounded collection."""
    witnesses = (
        (0x000190364F564943A17B, 0x0001ABEEC6618A17CA6B, 0x0001B8AA3B295C17F0B3,
         0x00018F220C9F5B603C69, 0x00018F3D15DBE195E0EF, 0x000192D4D318E3EFED87,
         0x000184733D7A9DC5D0A0),
        (0x000180FE1EC437C9C12F, 0x00018471D1B880075276),
        (0x000188FDDAA981892A02, 0x000180BF4DE73E671D0B, 0x0001837D15FC40CD2674,
         0x0001B8AA3B295C17F0A8, 0x0001831201D37C8218F4),
        (0x000186B52651D062B530, 0x0001808B781B326447C2, 0x000180BC45DFB415BD5F),
    )
    narrow_centres = (
        (0x000180000000000000A3, 0x000183EBCC19008CEBBB,
         0x0001800000000000008D, 0x0001B40F9604349D340E),
        (0x000180000000000000C6, 0x0001B76AB1A52AE0616A),
        (0x00018000000000000009, 0x000183FC433415F21BF6,
         0x000180470A99DE8CAE43, 0x0001B826AB1DF188C34D),
        (0x00018000000000000009, 0x0001B7986B5CE69888AB),
    )
    pc24_centres = (
        (0x0001803CF8E6C04AE37A, 0x0001805448F8574C114B, 0x0001B7A2C4CEC7245C55),
        (0x00018006007E46E190FD, 0x0001B88FD422A2B01BF8),
        (0x00018006007E46E190FD, 0x0001B774D95E2C05F953),
        (0x0001803CF88A6B2D4ECD, 0x0001B85EB70C4A9E17B2),
    )
    pc53_centres = (
        (0x0001811D1325A030E03B, 0x0001822B32A6A1DCE353, 0x0001B48F230056227742),
        (0x0001806FECC660CF1574, 0x0001B8AA3B295C17E530),
        (0x0001806FECC660CF1573, 0x0001B793C12DC306867B),
        (0x0001806FECC660CF1574, 0x0001B897DF23D2A09849),
    )
    panels = (('F2S', 3, witnesses), ('F2V', 3, narrow_centres),
              ('F2W', 0, pc24_centres), ('F2W', 2, pc53_centres))
    for group, pc, panel in panels:
        precision = {0:24, 2:53, 3:64}[pc]
        for rc, centres in enumerate(panel):
            cw = 0xff | pc << 8 | rc << 10
            deltas = (0,) if group == 'F2S' else (-1, 0, 1)
            for value in (centre + delta for centre in centres for delta in deltas):
                for c1 in (0, 1):
                    initial = (cw.to_bytes(2, 'little')
                               + (0x3800 | c1 << 9).to_bytes(2, 'little')
                               + bytes.fromhex('FF3F') + bytes(8))
                    code = memop(0xd9, 4) + ['9b'] + memop(0xdd, 7, 'mem_out') + ['9b', 'd9 f0']
                    yield Case(group, f'{group}-pc{pc}-x{value:020X}-rc{rc}-c1{c1}',
                               code, [value], initial, 2, cw,
                               note=f'Raw PC{precision} F2XM1 C1 before and after, with all exceptions masked')


def campaign():
    out=[]
    def add(group,name,code,stack=(),memory=b'',capture=0,cw=0x3ff,timing=False,note='observation; no chip answer embedded'):
        case=Case(group,name,code,list(stack),memory,capture,cw,timing,note)
        assert len(stack)<=8 and len(memory)<=128 and capture<=128
        assert cw&63==63 or cw&128, 'unmasked tests must inhibit INT'
        assert not timing or cw&63==63
        out.append(case)
    modes=[(pc,rc,0x80|0x40|63|(pc<<8)|(rc<<10)) for pc in [0,2,3] for rc in range(4)]
    for pc,rc,cw in modes:
        add('CTL',f'control-word-pc{pc}-rc{rc}',[],cw=cw)
        for opcode,name in [('db e0','FENI'),('db e1','FDISI'),('db e2','FNCLEX'),('db e3','FNINIT'),('d9 d0','FNOP')]:
            add('CTL',f'{name}-pc{pc}-rc{rc}',[opcode],cw=cw)
    for top in range(8):
        add('CTL',f'TOP-increment-{top}',['d9 f7']*top,[ONE,TWO])
        add('CTL',f'TOP-decrement-{top}',['d9 f6']*top,[ONE,TWO])
    for bit in range(16):
        add('CTL',f'control-word-toggle-bit{bit}',[],cw=0x3ff^(1<<bit))
    for escape,group,name in [(0xd9,3,'FSTP-alias'),(0xdd,1,'FXCH-alias'),(0xdf,1,'FXCH-alias'),(0xdf,2,'FSTP-alias'),(0xdf,3,'FSTP-alias')]:
        for index in range(8):
            add('REG',f'{name}-{escape:02X}-g{group}-ST{index}',regop(escape,group,index),ANCHORS)
    for count in [0,1,2,7,8]:
        stack=[ext(i+1) for i in range(count)]
        for index in range(8):
            for escape,group,name in [(0xd9,0,'FLD'),(0xd9,1,'FXCH'),(0xdd,0,'FFREE'),
                                      (0xdd,2,'FST'),(0xdd,3,'FSTP'),(0xdf,0,'FFREEP-alias')]:
                add('REG',f'{name}-ST{index}-depth{count}',regop(escape,group,index),stack)
    for name,value in VALUES.items():
        for opcode,instruction in [('d9 e0','FCHS'),('d9 e1','FABS'),('d9 e4','FTST'),('d9 e5','FXAM')]:
            add('REG',f'{instruction}-{name}',[opcode],[value])
        for opcode,instruction in [('d9 c0','FLD-ST0'),('d9 c9','FXCH-ST1'),('dd d1','FST-ST1'),('dd d9','FSTP-ST1')]:
            add('REG',f'{instruction}-{name}',[opcode],[value,TWO])
    loads=[(0xdf,0,2,'i16'),(0xdb,0,4,'i32'),(0xdf,5,8,'i64'),
           (0xd9,0,4,'real32'),(0xdd,0,8,'real64'),(0xdb,5,10,'temp80'),(0xdf,4,10,'bcd')]
    stores=[(0xdf,2,2,'i16'),(0xdb,2,4,'i32'),(0xdf,7,8,'i64'),
            (0xd9,2,4,'real32'),(0xdd,2,8,'real64'),(0xdb,7,10,'temp80'),(0xdf,6,10,'bcd')]
    for esc,grp,width,kind in loads:
        if kind.startswith('i'):
            bits=width*8; values=[0,1,-1,(1<<(bits-1))-1,-(1<<(bits-1))]
            samples=[(str(v),(v&((1<<bits)-1)).to_bytes(width,'little')) for v in values]
        elif kind=='temp80':samples=[(name,raw(v)) for name,v in VALUES.items()]
        elif kind=='bcd':
            samples=[]
            for n in [0,1,11,999999999999999999]:
                for sign in [0,1]:
                    packed=sum(int(d)<<(4*i) for i,d in enumerate(str(n)[::-1]))
                    for unused in [0,0x7f]:samples.append((f'{n}-s{sign}-unused{unused}',raw(packed|(sign<<79)|(unused<<72))))
            for position in [0,8,17]:
                for digit in [10,15]:samples.append((f'undefined-digit{digit}-position{position}',raw(digit<<(position*4))))
        else:
            bits=width*8; fbits=23 if width==4 else 52; ebits=bits-fbits-1; bias=(1<<(ebits-1))-1
            packed=[0,1<<fbits,1,(1<<fbits)-1,bias<<fbits,((1<<ebits)-2)<<fbits,
                    ((1<<ebits)-1)<<fbits,(((1<<ebits)-1)<<fbits)|1,(((1<<ebits)-1)<<fbits)|(1<<(fbits-1))]
            samples=[(f'{n:X}-s{s}',(n|(s<<(bits-1))).to_bytes(width,'little')) for n in packed for s in [0,1]]
        for label,data in samples:
            for offset in [0,1]:
                add('FMT',f'FLD-{kind}-{label}-align{offset}',memop(esc,grp,offset=offset),memory=b'\x55'*offset+data)
    store_values=dict(VALUES)
    for n in [Fraction(1,2),Fraction(3,2),Fraction(23,2),32767,32768,-32768,-32769,2147483648,1<<63,999999999999999999,1000000000000000000]:
        store_values[str(n)]=ext(n)
    for esc,grp,width,kind in stores:
        for name,value in store_values.items():
            for rc in range(4):
                for offset in [0,1]:
                    add('FMT',f'FST-{kind}-{name}-rc{rc}-align{offset}',memop(esc,grp,'mem_out',offset),
                        [value],capture=width+2,cw=0x3ff|(rc<<10))
    for n in [0,1,123456789012345678,999999999999999999]:
        for sign in range(2):
            for unused in [0,0x7f]:
                packed=sum(int(d)<<(4*i) for i,d in enumerate(str(n)[::-1])) | (sign<<79) | (unused<<72)
                add('FMT',f'FBLD-FBSTP-exact-{n}-s{sign}-unused{unused}',
                    memop(0xdf,4)+['9b']+memop(0xdf,6,'mem_out'),memory=raw(packed),capture=12,
                    note='fully masked exact-decimal roundtrip; explicit WAIT serializes FBLD before FBSTP')
    pairs=[('ordinary',ext(Fraction(7,4)),ext(Fraction(5,8))),('signed-zero',0,1<<79),
           ('cancellation',ONE,ONE|(1<<79)),('rounding',ONE,ext(Fraction(1,1<<64))),
           ('overflow',VALUES['maximum'],TWO),('underflow',VALUES['tiny-normal'],ext(Fraction(1,4))),
           ('zero-divisor',ONE,0),('both-zero',0,0),('infinities',VALUES['infinity'],VALUES['negative-infinity']),
           ('nan-order',VALUES['nan-low'],VALUES['nan-high']),('nan-tie-sign',VALUES['nan-high'],VALUES['negative-nan']),
           ('denormal',ONE,1),('unnormal',ONE,VALUES['unnormal']),('pseudo-zero',ONE,VALUES['pseudo-zero'])]
    for escape in [0xd8,0xdc,0xde]:
        for group in [0,1,4,5,6,7]:
            for label,a,b in pairs:
                for pc,rc,cw in modes:
                    add('ARI',f'{escape:02X}-g{group}-{label}-pc{pc}-rc{rc}',regop(escape,group),[a,b],cw=cw,
                        timing=label in ['ordinary','cancellation','rounding','overflow','underflow'])
    for escape in [0xd8,0xdc,0xde]:
        for group in [0,1,4,5,6,7]:
            for index in range(8):
                for top in range(8):
                    add('ARI',f'all-registers-{escape:02X}-g{group}-ST{index}-TOP{top}',
                        ['d9 f7']*top+regop(escape,group,index),ANCHORS)
    # Every original numerical memory ModR/M byte pair. Inputs selected by format.
    for escape,operand in [(0xd8,bytes.fromhex('00000040')),(0xda,(2).to_bytes(4,'little')),
                           (0xdc,bytes.fromhex('0000000000000040')),(0xde,(2).to_bytes(2,'little'))]:
        for mod in range(3):
            for group in range(8):
                for rm in range(8):
                    offset=int(mod!=0)
                    # All default segments are CS in this DOS COM runner.
                    regs=([3,6],[3,7],[5,6],[5,7],[6],[7],([] if mod==0 else [5]),[3])[rm]
                    code=[]
                    if regs:
                        code += [bytes([0xb8+regs[0]]).hex(),'@mem_in']
                        for reg in regs[1:]:code += [bytes([0xb8+reg,0,0]).hex()]
                    code += [bytes([escape,(mod<<6)|(group<<3)|rm]).hex()]
                    if mod==0 and rm==6:code+=['@mem_in']
                    elif mod==1:code+=['01']
                    elif mod==2:code+=['0100']
                    add('MEM',f'ESC-{escape:02X}-modrm{(mod<<6)|(group<<3)|rm:02X}',code,
                        [ext(3),ext(5)],memory=b'\x55'*offset+operand)
    for label,a,b in pairs:
        for affine in [False,True]:
            for index in [0,1,7]:
                for esc,grp,name in [(0xd8,2,'FCOM'),(0xd8,3,'FCOMP'),(0xdc,2,'FCOM-alias'),(0xdc,3,'FCOMP-alias')]:
                    add('CMP',f'{name}-{label}-ST{index}-affine{affine}',regop(esc,grp,index),[a,b],cw=0x3ff|(int(affine)<<12))
            add('CMP',f'FCOMPP-{label}-affine{affine}',['de d9'],[a,b],cw=0x3ff|(int(affine)<<12))
    for pc,rc,cw in modes:
        for low,name in [(0xe8,'1'),(0xe9,'log2(10)'),(0xea,'log2(e)'),(0xeb,'pi'),(0xec,'log10(2)'),(0xed,'ln(2)'),(0xee,'0')]:
            add('SPC',f'constant-{name}-pc{pc}-rc{rc}',[bytes([0xd9,low]).hex()],cw=cw)
        for name,value in store_values.items():
            for opcode,instruction in [('d9 fa','FSQRT'),('d9 fc','FRNDINT'),('d9 f4','FXTRACT')]:
                add('SPC',f'{instruction}-{name}-pc{pc}-rc{rc}',[opcode],[value],cw=cw)
    # FSCALE valid nonzero scale magnitudes >=1, exact zero and known shortcut questions.
    for scale in [-32768,-16384,-65,-1,0,1,63,16384,32767,Fraction(3,2),Fraction(-3,2)]:
        for name in ['zero','negative-zero','one','maximum','tiny-normal','infinity','nan-high']:
            add('SPC',f'FSCALE-{name}-scale{scale}',['d9 fd'],[VALUES[name],ext(scale)])
    for a,b in [(0,VALUES['nan-high']),(0,VALUES['infinity']),(VALUES['nan-high'],0)]:
        add('SPC',f'FSCALE-shortcut-{a:020X}-{b:020X}',['d9 fd'],[a,b])
    for value in [0,1<<79,ONE]:add('SPC',f'FSCALE-empty-factor-{value:020X}',['d9 fd'],[value])
    add('SPC','FSCALE-empty-ST0-zero-factor',['dd c0','d9 fd'],[ONE,0])
    # Resolve FSCALE-specific masked range/PC/P questions in the same DOS visit.
    # All are untimed: no WAIT occurs after a potentially unmasked operation.
    scale_boundaries=[('overflow-one',VALUES['maximum'],ext(1)),
                      ('underflow-exact',VALUES['tiny-normal'],ext(-1)),
                      ('underflow-tail',(1<<64)|0x8000000000000001,ext(-1)),
                      ('underflow-tie',(1<<64)|0x8000000000000000,ext(-64)),
                      ('overflow-extreme',VALUES['maximum'],ext(32767)),
                      ('underflow-extreme',VALUES['tiny-normal'],ext(-32768))]
    for label,a,b in scale_boundaries:
        for pc,rc,cw in modes:
            for masks in [63,55,47,39,0]:
                add('SPC',f'FSCALE-{label}-pc{pc}-rc{rc}-mask{masks:02X}',['d9 fd'],[a,b],cw=(cw&~63)|masks)
    for n in [Fraction(1,2),Fraction(-1,2),Fraction(1,4),Fraction(-1,4),Fraction(1,1<<32),
              32768,-32769,Fraction(-65537,2),Fraction(65535,2),Fraction(-65535,2)]:
        for name in ['one','minus-one','zero','nan-high','pseudo-zero']:
            add('SPC',f'FSCALE-domain-edge-{name}-factor{n}',['d9 fd'],[VALUES[name],ext(n)],
                note='fully masked raw observation; undefined factors impose no conformance answer')
    # Controlled inconsistent tags distinguish tag shortcuts from bit decoding.
    # CW is fully masked and IR clear in every restored context.
    for tag_a,tag_b,a,b,label in [(1,2,ONE,VALUES['nan-high'],'zero-tag-A-nan-B'),
                                 (2,1,VALUES['nan-high'],ONE,'nan-A-zero-tag-B'),
                                 (1,3,ONE,TWO,'zero-tag-A-empty-B'),
                                 (3,1,ONE,TWO,'empty-A-zero-tag-B')]:
        tags=(0xffff&~15)|tag_a|(tag_b<<2)
        environment=(0x3ff).to_bytes(2,'little')+bytes(2)+tags.to_bytes(2,'little')+bytes(8)
        payload=b''.join(raw(v) for v in [a,b]+ANCHORS[:6])
        add('SPC',f'FSCALE-restored-{label}',memop(0xdd,4)+['9b','d9 fd'],memory=environment+payload,
            note='raw observation of inconsistent tags; no conformance answer assumed')
    # Preload CC through the original 14-byte environment after the two stack
    # loads. FLDENV restores TOP=6 and the matching physical tag map.
    def prior_cc_case(label,a,b,cc):
        sw=(6<<11)|((cc&8)<<11)|((cc&7)<<8)
        tags=0x0fff|(0x1000 if a&((1<<79)-1)==0 else 0)
        env=(0x3ff).to_bytes(2,'little')+sw.to_bytes(2,'little')+tags.to_bytes(2,'little')+bytes(8)
        add('SPC',label,memop(0xd9,4)+['9b','d9 f8'],[a,b],memory=env,
            note='raw FPREM history/sign observation; old CC known through FLDENV')
    for quotient in range(16):
        for signs in range(4):
            a=ext(Fraction(4*quotient+3,4))|((signs&1)<<79);b=ONE|((signs>>1)<<79)
            for cc in range(16):prior_cc_case(f'FPREM-q{quotient}-signs{signs}-oldCC{cc:X}',a,b,cc)
    for signs in range(4):
        for cc in range(16):prior_cc_case(f'FPREM-zero-signs{signs}-oldCC{cc:X}',(signs&1)<<79,ONE|((signs>>1)<<79),cc)
    for gap in [63,64,65]:
        for signs in range(4):
            a=((0x3fff+gap)<<64)|0xa123456789abcdef|((signs&1)<<79)
            b=(0x3fff<<64)|0x9123456789abcdef|((signs>>1)<<79)
            for cc in range(16):prior_cc_case(f'FPREM-boundary{gap}-signs{signs}-oldCC{cc:X}',a,b,cc)
    for tail in [1,0x4000000000000001]:
        for sign in range(2):
            a=(1<<64)|(1<<63)|tail|(sign<<79)
            for pc,rc,cw in modes:
                for um in [0,1]:
                    add('SPC',f'FPREM-underflow-tail{tail:X}-sign{sign}-pc{pc}-rc{rc}-UM{um}',['d9 f8'],
                        [a,VALUES['tiny-normal']],cw=(cw&~16)|(um<<4))
    remainder_classes=[('zero-divisor',ONE,0),('both-zero',0,0),('unnormal-divisor',ONE,VALUES['unnormal']),
                       ('denormal-divisor',ONE,1),('infinite-dividend',VALUES['infinity'],ONE),
                       ('infinite-modulus',ONE,VALUES['infinity']),('NAN-pair',VALUES['nan-low'],VALUES['nan-high']),
                       ('pseudo-zero-dividend',VALUES['pseudo-zero'],ONE)]
    for label,a,b in remainder_classes:
        for cw in [0x3ff,0x3fe,0x3fd,0x3fc]:add('SPC',f'FPREM-{label}-CW{cw:04X}',['d9 f8'],[a,b],cw=cw)
    for cw in [0x3ff,0x3fe,0x3fd,0x3fc]:add('SPC',f'FPREM-zero-empty-modulus-CW{cw:04X}',['d9 f8'],[0],cw=cw)
    # Resolve remainder-specific NaN/denormal priority and tie selection in
    # the same physical campaign, keeping IEM set and no unmasked WAIT.
    remainder_specials=[('nan-negative-tie',VALUES['nan-high'],VALUES['negative-nan']),
                        ('nan-negative-tie-reversed',VALUES['negative-nan'],VALUES['nan-high']),
                        ('nan-denormal',VALUES['nan-high'],1),('denormal-nan',1,VALUES['nan-high']),
                        ('zero-infinite-modulus',0,VALUES['infinity']),
                        ('negative-zero-negative-infinite-modulus',1<<79,VALUES['negative-infinity'])]
    for label,a,b in remainder_specials:
        for cw in [0x3ff,0x3fe,0x3fd,0x3fc]:
            add('SPC',f'FPREM-special-{label}-CW{cw:04X}',['d9 f8'],[a,b],cw=cw,
                note='raw original remainder special/priority observation; IEM1, no assumed chip result')
    for q in [65,66,4097,4098]:
        for signs in range(4):
            for cc in [0,15]:
                prior_cc_case(f'FPREM-quotient-erratum-q{q}-signs{signs}-oldCC{cc:X}',
                    ext(Fraction(4*q+3,4))|((signs&1)<<79),ONE|((signs>>1)<<79),cc)
    # Nonzero unnormal dividends: exact value is normalizable, but raw
    # payload/significance differs. Observe normalization and U boundaries.
    for leading in [1,2,7,31,32,62,63]:
        for region in ['minimum','small','large']:
            exponent=leading+1 if region=='minimum' else 0x3fff if region=='small' else 0x4005+leading
            significand=(1<<(63-leading))|1
            modulus=VALUES['tiny-normal'] if region=='minimum' else ONE
            for sign in range(2):
                for um in range(2):
                    a=(sign<<79)|(exponent<<64)|significand
                    add('SPC',f'FPREM-unnormal-lz{leading}-{region}-sign{sign}-UM{um}',
                        ['d9 f8'],[a,modulus],cw=0x3ef|(um<<4),
                        note='raw original unnormal dividend normalization and underflow; IEM1; no assumed chip answer')
    for leading in [1,2,7,31,32,62,63]:
        for exponent in sorted({1,leading}):
            for modulus_name,modulus in [('one',ONE),('minimum',VALUES['tiny-normal'])]:
                for sign in range(2):
                    for um in range(2):
                        a=(sign<<79)|(exponent<<64)|(1<<(63-leading))|1
                        add('SPC',f'FPREM-tiny-unnormal-lz{leading}-exp{exponent}-{modulus_name}-sign{sign}-UM{um}',
                            ['d9 f8'],[a,modulus],cw=0x3ef|(um<<4),
                            note='raw normalization-underflow observation for valid unnormal dividend; IEM1, no assumed flags/encoding')
    for sign_a in range(2):
        for sign_b in range(2):
            for um in range(2):
                add('SPC',f'FPREM-tiny-unnormal-infinity-signs{sign_a}{sign_b}-UM{um}',
                    ['d9 f8'],[(sign_a<<79)|(1<<64)|1,VALUES['infinity']|(sign_b<<79)],cw=0x3ef|(um<<4),
                    note='raw excluded tiny-unnormal/infinite-modulus corner; no assumed chip answer')
    for cc in [0,5,10,15]:
        prior_cc_case(f'FPREM-tiny-unnormal-knownCC{cc:X}',(1<<64)|1,VALUES['tiny-normal'],cc)
    for difference in [0,1,31,63,64,65,100,1000,16000,32760]:
        # Both finite and normal; reduction steps are exact and C2 is observed.
        exponent_a=min(0x7ffe,0x3fff+difference);exponent_b=exponent_a-difference
        if exponent_b<1:exponent_b=1;exponent_a=1+difference
        a=(exponent_a<<64)|0xa123456789abcdef;b=(exponent_b<<64)|0x9123456789abcdef
        for sign in [0,1]:
            for repetitions in [1,2,4,16,64,512]:
                # MOV CX,n; FPREM; WAIT; LOOP -5. Relative branch stays inside copied body.
                code=[(b'\xb9'+repetitions.to_bytes(2,'little')+b'\xd9\xf8\x9b\xe2\xfb').hex()]
                add('SPC',f'FPREM-diff{difference}-sign{sign}-count{repetitions}',code,[a|(sign<<79),b])
    # Known CC history across comparisons, then FPREM. The snapshots retain
    # both pre-compare and post-compare SW, independently of the final ENV.
    def comparison_history_body(prefix,comparison,remainder=True):
        return prefix+memop(0xdd,7,'mem_out')+['9b']+comparison+['9b']+memop(0xdd,7,'mem_out',2)+['9b']+(['d9 f8'] if remainder else [])
    compare_registers=[base+i for base in [0xd8d0,0xd8d8,0xdcd0,0xdcd8,0xded0] for i in range(8)]+[0xded9,0xd9e4]
    for instruction in compare_registers:
        for cc in range(16):
            sw=((cc&8)<<11)|((cc&7)<<8)
            # The runner loads eight anchors before FNINIT. FLDENV marks their
            # retained canonical payloads valid at TOP=0 without duplicating data.
            env=(0x3ff).to_bytes(2,'little')+sw.to_bytes(2,'little')+bytes(10)
            code=comparison_history_body(memop(0xd9,4)+['9b'],[instruction.to_bytes(2,'big').hex()])
            add('SPC',f'CCCHAIN-reg{instruction:04X}-oldCC{cc:X}',code,memory=env,capture=4,
                note='known retained runner anchors; FLDENV seeds CC and valid tags; SW snapshots around comparison')
    for escape,data in [(0xd8,bytes.fromhex('00008040')),(0xdc,bytes.fromhex('0000000000001040')),
                        (0xda,(4).to_bytes(4,'little')),(0xde,(4).to_bytes(2,'little'))]:
        for group in [2,3]:
            for cc in range(16):
                sw=((cc&8)<<11)|((cc&7)<<8)
                env=(0x3ff).to_bytes(2,'little')+sw.to_bytes(2,'little')+bytes(10)
                code=comparison_history_body(memop(0xd9,4)+['9b'],memop(escape,group,offset=14))
                add('SPC',f'CCCHAIN-mem{escape:02X}-g{group}-oldCC{cc:X}',code,memory=env+data,capture=4,
                    note='known retained runner anchors; snapshots before/after memory comparison')
    chains=[('FCOM',['d8 d1'],[ext(Fraction(-7,4)),ext(4)],b''),
            ('FTST',['d9 e4'],[ext(Fraction(-7,4)),ext(4)],b''),
            ('FCOM-memory',memop(0xd8,2),[ext(Fraction(-7,4)),ext(4)],bytes.fromhex('00008040')),
            ('FCOMP',['d8 d9'],[ext(Fraction(-7,4)),ONE,ext(4)],b''),
            ('FCOMPP',['de d9'],[ext(Fraction(-7,4)),ONE,ext(3),ext(4)],b'')]
    for label,comparison,stack,memory in chains:
        add('SPC','CCCHAIN-FXAM-'+label,comparison_history_body(['d9 e5','9b'],comparison),stack,memory=memory,capture=4)
    add('SPC','CCCHAIN-masked-NAN-pop',comparison_history_body(['d9 e5','9b'],['d8 d9'])[:-1]+['db e2','9b','d9 f8'],
        [VALUES['negative-nan'],ONE,ext(4)],capture=4)
    for label,value in [('negative-normal',ext(Fraction(-7,4))),('negative-zero',1<<79)]:
        code=comparison_history_body(['d9 e5','9b'],['dd c0','9b','d9 e5'],False)
        add('SPC','CCCHAIN-empty-FXAM-'+label,code,[value,ext(4)],capture=4,
            note='empty FXAM contrast: C2/C1 not certified even after a known prior sign')
    for pc,rc,cw in modes:
        for x in [Fraction(1,1<<30),Fraction(1,8),Fraction(1,4),Fraction(1,2)]:
            add('TRN',f'F2XM1-x{x}-pc{pc}-rc{rc}',['d9 f0'],[ext(x)],cw=cw)
            add('TRN',f'FPTAN-x{x}-pc{pc}-rc{rc}',['d9 f2'],[ext(x)],cw=cw)
            add('TRN',f'FPATAN-ratio{x}-pc{pc}-rc{rc}',['d9 f3'],[TWO,ext(x)],cw=cw)
        for x in [Fraction(1,1<<30),Fraction(1,2),Fraction(3,4),1,Fraction(5,4),2,10]:
            for y in [-2,Fraction(1,2),3]:
                add('TRN',f'FYL2X-x{x}-y{y}-pc{pc}-rc{rc}',['d9 f1'],[ext(x),ext(y)],cw=cw)
        for x in [Fraction(-1,4),Fraction(-1,1<<30),Fraction(1,1<<30),Fraction(1,4)]:
            for y in [-2,Fraction(1,2),3]:
                add('TRN',f'FYL2XP1-x{x}-y{y}-pc{pc}-rc{rc}',['d9 f9'],[ext(x),ext(y)],cw=cw)
    # Source conflict: Intel 1981 S-37 excludes FPATAN endpoints and zero X
    # for FYL2XP1; the designer's 1983 table includes them. Observe, do not
    # silently expand the numerical contract or embed a modern x87 answer.
    for label,code,stack in [
        ('F2XM1-positive-zero',['d9 f0'],[0]),('F2XM1-negative-zero',['d9 f0'],[1<<79]),
        ('FPATAN-Y-zero',['d9 f3'],[ONE,0]),('FPATAN-Y-equals-X',['d9 f3'],[ONE,ONE]),
        ('FPATAN-both-zero',['d9 f3'],[0,0]),
        ('FYL2XP1-positive-zero',['d9 f9'],[0,ONE]),('FYL2XP1-negative-zero',['d9 f9'],[1<<79,ONE])]:
        for rc in range(4):
            add('TRN',f'original-domain-{label}-rc{rc}',code,stack,cw=0x3ff|(rc<<10),
                note='1981 manual/1983 designer-domain qualification; collect raw result and flags without assumed answer')
    for label,a,b in [
        ('same-exponent',ONE,(0x3fff<<64)|(1<<62)),
        ('raw-exponent-inversion',ONE,(0x4008<<64)|(1<<53)),
        ('minimum-cancellation',(1<<64)|(1<<63),(1<<64)|((1<<63)-1)),
        ('overflow',VALUES['maximum'],(0x7ffe<<64)|((1<<63)-1))]:
        for sign in range(2):
            for opcode,instruction in [('d8 c1','FADD'),('d8 e1','FSUB'),('d8 e9','FSUBR')]:
                for mask in [63,47]:
                    add('ARI',f'normal-dominant-unnormal-{label}-s{sign}-{instruction}-mask{mask}',[opcode],
                        [a|(sign<<79),b],cw=0x3c0|mask)
    for index,offset,angle in physical_transition_angles():
        for rc in ([0,1,2,3] if index in [1,16] else [0]):
            add('TRN',f'FPTAN-atan2minus{index}-neighbor{offset}-rc{rc}',['d9 f2'],[angle],cw=0x3ff|(rc<<10),
                note='mathematical atan transition; raw X/Y and flags; no original-ROM or prototype answer embedded')
    for label,angle in [('pi4-cutoff',TANGENT_LIMIT),('small-argument',ext(Fraction(1,1<<32)))]:
        for offset in [-1,0,1]:
            add('TRN',f'FPTAN-{label}-neighbor{offset}',['d9 f2'],[angle+offset],
                note='boundary observation, including above original pi/4 domain; no expected numerical answer')
    # Mathematical polynomial boundaries, not expected original-chip answers.
    # Two neighboring significands straddle r^2/2 = half an extended ULP
    # below 1.5; a second pair straddles the normalization of 3*r/2.
    square_boundary=isqrt(1<<127)
    for offset in [0,1]:
        angle=((16383-32)<<64)|(square_boundary+offset)
        for rc in [0,3]:
            add('TRN',f'FPTAN-seed-square-neighbor{offset}-rc{rc}',['d9 f2'],[angle],cw=0x3ff|(rc<<10),
                note='raw coordinate/flag observation at an exact-integer constructed polynomial rounding boundary; no profile answer embedded')
        add('TRN',f'FPTAN-seed-square-neighbor{offset}-unmaskedP',['d9 f2'],[angle],cw=0x3df,
            note='same polynomial boundary with P unmasked; capture raw results and status, no WAIT after operation')
    y_boundary=(1<<65)//3
    for offset in [0,1]:
        angle=((16383-17)<<64)|(y_boundary+offset)
        add('TRN',f'FPTAN-seed-Y-normalization-neighbor{offset}',['d9 f2'],[angle],
            note='raw original coordinates around mathematical 3*r/2 normalization; no assumed scale or bits')
    # Original 64+GRS/tiny-path questions: raw observations, no predicted bits.
    for exponent in [-64,-63,-17,-16]:
        angle=ext(Fraction(1,1<<(-exponent)))
        for offset in [-1,0,1]:
            add('TRN',f'FPTAN-exp{exponent}-neighbor{offset}',['d9 f2'],[angle+offset],
                note='observe original path boundary, both raw coordinates and status; no predicted answer')
    for label,angle in [('minsig',(0x3fbf<<64)|(1<<63)),('maxsig',(0x3fbf<<64)|((1<<64)-1))]:
        for pc in [0,2,3]:
            for rc in range(4):
                add('TRN',f'FPTAN-expminus64-{label}-pc{pc}-rc{rc}',['d9 f2'],[angle],
                    cw=0xff|(pc<<8)|(rc<<10),note='test tiny-copy hypothesis and effective PC/RC without a numerical oracle')
        for rc in range(4):
            add('TRN',f'FPTAN-expminus64-{label}-unmaskedP-rc{rc}',['d9 f2'],[angle],cw=0x3df|(rc<<10),
                note='P unmasked, IEM remains masked; bounded collector recovery; observe whether pair retires')
    for im in [0,1]:
        for pm in [0,1]:
            cw=0x3ff & ~(int(not im)|(int(not pm)<<5))
            for label,stack in [('empty',[]),('full',[ext(Fraction(1,4)),*ANCHORS[:7]])]:
                add('TRN',f'FPTAN-stack-{label}-IM{im}-PM{pm}',['d9 f2'],stack,cw=cw,
                    note='original I/P priority, destination-only overwrite versus pair replacement; raw full saved stack')
            for instruction,opcode in [('FPTAN','d9 f2'),('FXTRACT','d9 f4')]:
                for source_empty in [False,True]:
                    if instruction=='FPTAN' and not source_empty:continue # prior cases retained above
                    code=(['dd c0'] if source_empty else [])+[opcode]
                    add('TRN',f'{instruction}-occupied-push-sourceempty{int(source_empty)}-IM{im}-PM{pm}',
                        code,[ext(Fraction(1,4)),*ANCHORS[:7]],cw=cw,
                        note='observe common overflow exit and retained old ST0 bits/tag, even when FFREE marked it empty; no numeric oracle')
    for sign in [0,1]:
        for rc in range(4):
            add('TRN',f'FPTAN-zero-sign{sign}-unmaskedP-rc{rc}',['d9 f2'],[sign<<79],cw=0x3df|(rc<<10),
                note='outside manual domain; test reverse-engineered zero hypothesis; no expected bits or flags')
    exception_ops=[('invalid',0,['d8 f1'],[0,0]),('denormal',1,['d8 c1'],[ONE,1]),
                   ('zero-divide',2,['d8 f1'],[ONE,0]),('overflow',3,['d8 c9'],[VALUES['maximum'],TWO]),
                   ('underflow',4,['d8 f1'],[VALUES['tiny-normal'],ext(3)]),
                   ('precision',5,['d8 f1'],[ONE,ext(3)])]
    for name,flag,code,stack in exception_ops:
        for mask in [63,63^(1<<flag),0]:
            for affine in [0,1]:
                add('EXC',f'{name}-mask{mask:02X}-affine{affine}',code,stack,cw=0x3c0|mask|(affine<<12))
    for count in [0,8]:
        add('EXC',f'stack-empty-full-{count}',['d9 c0'],[ONE]*count,cw=0x3fe)
    for label,value,esc,grp,width,flag in [('integer-invalid',ext(32768),0xdf,3,2,0),
                                         ('integer-precision',ext(Fraction(3,2)),0xdf,3,2,5),
                                         ('real-overflow',VALUES['maximum'],0xd9,3,4,3),
                                         ('real-underflow',VALUES['tiny-normal'],0xd9,3,4,4),
                                         ('bcd-invalid',VALUES['nan-high'],0xdf,6,10,0)]:
        for mask in [63,63^(1<<flag),0]:
            add('EXC',f'store-{label}-mask{mask}',memop(esc,grp,'mem_out'),[value],capture=width+2,cw=0x3c0|mask)
    # IR remasking ambiguity: no WAIT until runner FNCLEX. Guard is an integer CALL.
    for label,value in [('range-positive',ext(10**18)),('range-negative',ext(-10**18)),
                        ('unnormal',VALUES['unnormal']),('infinity',VALUES['infinity']),('empty',None)]:
        for mask in [63,62]:
            add('EXC',f'FBSTP-{label}-mask{mask}',memop(0xdf,6,'mem_out'),
                [] if value is None else [value],capture=12,cw=0x3c0|mask)
    add('EXC','IR-sticky-after-remask',['d8 f1','bb','@guard_delay','ff d3']+memop(0xd9,5),
        [ONE,0],memory=(0x3ff).to_bytes(2,'little'),cw=0x3fb)
    # CU overtaking: raw snapshots before WAIT, and abort of a pending long operation.
    for opcode,name,stack in [('d9 fa','FSQRT',[TWO]),('d9 f2','FPTAN',[ext(Fraction(1,4))]),('d8 f1','FDIV',[ONE,ext(3)])]:
        for delay in [0,1,4,16]:
            prefix=[opcode]+['90']*delay
            for esc,grp,cu,width in [(0xdd,7,'FNSTSW',2),(0xd9,7,'FNSTCW',2),(0xd9,6,'FNSTENV',14)]:
                add('CTL',f'{name}-overtake-{cu}-delay{delay}',prefix+memop(esc,grp,'mem_out'),stack,capture=width+2)
            add('CTL',f'{name}-abort-FNINIT-delay{delay}',prefix+['db e3'],stack)
    for opcode,name in [('d9 36','FNSTENV'),('dd 36','FNSAVE')]:
        for offset in [0,1]:
            add('ENV',f'{name}-align{offset}',[opcode,f'@mem_out+{offset}'],[ONE,TWO,VALUES['negative-zero']],capture=(14 if name=='FNSTENV' else 94)+2)
    # Save/restore round trips record raw environment and all eight payloads.
    add('ENV','FSAVE-FRSTOR-roundtrip',memop(0xdd,6)+['9b']+memop(0xdd,4),ANCHORS,capture=0)
    add('ENV','FSTENV-FLDENV-roundtrip',memop(0xd9,6)+['9b']+memop(0xd9,4),[ONE,TWO])
    for top in range(8):
        # Intel 14-byte image: CW,SW,TW and packed physical 20-bit pointers/opcode.
        env=(0x3ff).to_bytes(2,'little')+(top<<11).to_bytes(2,'little')+(0xffff).to_bytes(2,'little')+bytes(8)
        add('ENV',f'FLDENV-empty-TOP{top}',memop(0xd9,4),memory=env)
    for tags in [0x0000,0x5555,0xaaaa,0xffff,0xe4e4]:
        env=(0x3ff).to_bytes(2,'little')+bytes(2)+tags.to_bytes(2,'little')+bytes(8)
        add('ENV',f'FRSTOR-raw-tags-{tags:04X}',memop(0xdd,4),memory=env+b''.join(raw(v) for v in ANCHORS))
    # Full image order across nonzero TOP and mixed physical tags. The input
    # payloads are distinct logical ST0..7 values; capture the whole saved image
    # before the runner's own reset/save can hide ordering or tag behavior.
    for top in range(8):
        for tags in [0xe4e4,0x1b1b,0xffff]:
            env=(0x3ff).to_bytes(2,'little')+(top<<11).to_bytes(2,'little')+tags.to_bytes(2,'little')+bytes(8)
            add('ENV',f'CONTEXT-TOP{top}-tags{tags:04X}',
                memop(0xdd,4)+['9b']+memop(0xdd,6,'mem_out')+['9b'],
                memory=env+b''.join(raw(v) for v in ANCHORS),capture=94,
                note='raw full context: logical payload order versus physical tags, including empty registers')
    # No numerical instruction between loading and storing these pointers.
    # Fully masked, IR/BUSY clear: supplied addresses are data, never executed.
    for ip,opcode,dp in [(0,0,0),(0xfffff,0x7ff,0xfffff),(0xabcde,0x5a3,0x12345),
                         (0x10000,1,0x80000),(0xffff,0x400,0x10000),(0x80000,0x155,0xffff),
                         (0x54321,0x2aa,0xedcba),(0xf0000,0x7,0x0000f)]:
        fields=[0x3ff,0,0xffff,ip&0xffff,((ip>>16)<<12)|opcode,dp&0xffff,(dp>>16)<<12]
        env=b''.join(value.to_bytes(2,'little') for value in fields)
        add('ENV',f'CONTEXT-pointer-{ip:05X}-{opcode:03X}-{dp:05X}',
            memop(0xd9,4)+['9b']+memop(0xd9,6,'mem_out')+['9b'],memory=env,capture=14,
            note='raw packed physical pointer/opcode retention; no assumed hardware answer')
    for flag in range(6):
        for masked in [False,True]:
            for ir in [False,True]:
                cw=0x3ff if masked else 0x3ff^(1<<flag)
                sw=(1<<flag)|(int(ir)<<7)
                env=cw.to_bytes(2,'little')+sw.to_bytes(2,'little')+b'\xff\xff'+bytes(8)
                add('ENV',f'FLDENV-flag{flag}-masked{masked}-IR{ir}',memop(0xd9,4),memory=env,cw=cw)
    # Deliberately restored BUSY/IR/reserved fields must never be followed by
    # WAIT here. Only self-synchronizing CU snapshots and integer delay execute
    # before the runner's bounded polling, clear or verified INIT recovery.
    for busy in [0,1]:
        for ir in [0,1]:
            for reserved in [0,1]:
                for flags in [0,63]:
                    sw=(busy<<15)|(ir<<7)|(reserved<<6)|flags
                    env=(0x3ff).to_bytes(2,'little')+sw.to_bytes(2,'little')+b'\xff\xff'+bytes(8)
                    code=memop(0xd9,4)+['bb','@guard_delay','ff d3']+memop(0xdd,7,'mem_out')+memop(0xd9,7,'mem_out',2)
                    add('ENV',f'RESTORE-B{busy}-IR{ir}-R6{reserved}-flags{flags:02X}',code,memory=env,capture=4,
                        note='raw SW/CW after restored control fields; fully masked/IEM1; no WAIT before runner clear/recovery')
    # Pointer-image reserved bits are not given an assumed restore meaning.
    # Observe raw readback with no numerical instruction or WAIT in the body.
    for bit in [75]+list(range(96,108)):
        fields=[0x3ff,0,0xffff,0xbcde,0xa5a3,0x2345,0x1000]
        env=bytearray(b''.join(value.to_bytes(2,'little') for value in fields))
        env[bit//8]|=1<<(bit%8)
        code=memop(0xd9,4)+['bb','@guard_delay','ff d3']+memop(0xd9,6,'mem_out')
        add('ENV',f'RESTORE-pointer-reserved-bit{bit}',code,memory=bytes(env),capture=14,
            note='raw reserved pointer-field readback; masked/IEM1 and no WAIT before runner clear/recovery')
    # Pending-context campaign: IEM stays set; integer delay replaces WAIT.
    # Capture unknown original behavior before the runner clears/reinitializes.
    delay=['bb','@guard_delay','ff d3']
    for flag in range(6):
        cw=0x3ff^(1<<flag)
        for canonical in [False,True]:
            sw=(1<<flag)|(0x8080 if canonical else 0)
            fields=[cw,sw,0,0xbcde,0xa5a3,0x2345,0x1000]
            env=b''.join(value.to_bytes(2,'little') for value in fields)
            code=memop(0xdd,4)+delay+memop(0xdd,6,'mem_out')+delay
            add('ENV',f'PENDING-FRSTOR-FNSAVE-flag{flag}-canonical{canonical}',code,
                memory=env+b''.join(raw(v) for v in ANCHORS),capture=94,cw=cw,
                note='raw pending full-restore/full-save; IEM1, no WAIT before collector recovery; no assumed B/IR or payload answer')
        env=b''.join(value.to_bytes(2,'little') for value in [cw,1<<flag,0xffff,0xbcde,0xa5a3,0x2345,0x1000])
        code=memop(0xd9,4)+delay+memop(0xd9,6,'mem_out')+delay+memop(0xdd,7,'mem_out',14)+memop(0xd9,7,'mem_out',16)
        add('ENV',f'PENDING-FNSTENV-effect-flag{flag}',code,memory=env,capture=18,cw=cw,
            note='observe FNSTENV old image and subsequent SW/CW to resolve pending IR after masking; IEM1, no WAIT, no expected chip answer')
    add('ENV','PENDING-FDIV-FNSAVE',['d8 f1']+delay+memop(0xdd,6,'mem_out')+delay,
        stack=[ONE,ZERO],capture=94,cw=0x3fb,
        note='actual unmasked zero-divide followed by no-wait full save; IEM1; integer guard and collector clear/recovery, no assumed latency')
    # Seed recognizable physical pointers and two valid retained runner anchors.
    # Capture ENV before/after one operation. The module header supplies CS;
    # an executed integer marker supplies op_buffer's offset, so the host can
    # identify the exact ESC address without guessing relocation or prefixes.
    pointer_env=b''.join(v.to_bytes(2,'little') for v in [0x3ff,0,0xfff0,0xbcde,0xa5a3,0x2345,0x1000])
    pointer_ops=[('FNINIT',['db e3']),('FNCLEX',['db e2']),('FNDISI',['db e1']),('FNENI',['db e0']),
                 ('FNOP',['d9 d0']),('FINCSTP',['d9 f7']),('FDECSTP',['d9 f6']),('FFREE',['dd c0']),
                 ('FCHS',['d9 e0']),('FABS',['d9 e1']),('FLD-ST1',['d9 c1']),('FXCH-ST1',['d9 c9']),
                 ('FLD1',['d9 e8']),('FSQRT',['d9 fa']),('FRNDINT',['d9 fc']),('FCOM',['d8 d1']),
                 ('FTST',['d9 e4']),('FXAM',['d9 e5']),('FPREM',['d9 f8']),('FSCALE',['d9 fd'])]
    for name,operation in pointer_ops:
        code=memop(0xd9,4)+['9b']+memop(0xd9,6,'mem_out')+['9b']+operation+['9b']+memop(0xd9,6,'mem_out',14)+['9b','b8','@op_buffer','a3','@mem_out+28']
        add('ENV','PTR-'+name,code,memory=pointer_env,capture=30,
            note='raw pointer retention/update; ENV pair and integer code-offset marker; no expected chip answer')
    for name,operation,data in [('FLDCW',memop(0xd9,5,offset=14),(0x13ff).to_bytes(2,'little')),
                               ('FNSTCW',memop(0xd9,7,'mem_out',30),b''),
                               ('FNSTSW',memop(0xdd,7,'mem_out',30),b''),
                               ('FLD-m32',memop(0xd9,0,offset=14),bytes.fromhex('0000803f')),
                               ('FILD-m16',memop(0xdf,0,offset=14),(7).to_bytes(2,'little')),
                               ('FADD-m32',memop(0xd8,0,offset=14),bytes.fromhex('0000803f')),
                               ('FCOM-m32',memop(0xd8,2,offset=14),bytes.fromhex('00008040'))]:
        code=memop(0xd9,4)+['9b']+memop(0xd9,6,'mem_out')+['9b']+operation+['9b']+memop(0xd9,6,'mem_out',14)+['9b','b8','@op_buffer','a3','@mem_out+28']
        add('ENV','PTR-'+name,code,memory=pointer_env+data,capture=32 if name in ['FNSTCW','FNSTSW'] else 30,
            note='raw memory/CU pointer policy; header CS plus code-offset marker identifies physical ESC/operand addresses')
    code=memop(0xd9,4)+['9b']+memop(0xdd,6,'mem_out')+['9b','b8','@op_buffer','a3','@mem_out+94']
    add('ENV','PTR-FNSAVE',code,memory=pointer_env,capture=96,
        note='full saved image after recognizable pointer load; integer code-offset marker after all 94 bytes')
    for label,opcode,stack in [('NOP','90',()),('FADD','d8 c1',(ONE,TWO)),('FMUL','d8 c9',(ext(3),ext(5))),
                               ('FDIV','d8 f1',(ONE,ext(3))),('FSQRT','d9 fa',(TWO,)),('FRNDINT','d9 fc',(ext(Fraction(3,2)),)),
                               ('FPTAN','d9 f2',(ext(Fraction(1,4)),)),('FPATAN','d9 f3',(TWO,ONE)),
                               ('F2XM1','d9 f0',(ext(Fraction(1,4)),)),('FYL2X','d9 f1',(TWO,ext(3))),
                               ('FYL2XP1','d9 f9',(ext(Fraction(1,4)),TWO))]:
        for trial in range(16):
            add('TIM',f'{label}-trial{trial}',[opcode],stack,timing=True,
                note='raw counter-0 samples; includes call/WAIT/latch overhead; no MHz inference')
    # Focused control/special-result probes complement the broad TRN grid.
    # Software PC53 can emit an unnormal fraction here; record original-chip
    # raw state without embedding that software result as the expected answer.
    for label,angle in [('near-expminus17',0x3fee8000000000000001),('minimum-normal',0x00018000000000000000)]:
        for pc in [0,2,3]:
            for rc in range(4):
                add('SPC',f'F2XM1-control-{label}-pc{pc}-rc{rc}',['d9 f0'],[angle],cw=0xff|(pc<<8)|(rc<<10),
                    note='canonical normal input, raw F2XM1 PC/RC result and U/P; compare software unnormal/rounding observations, no assumed chip result')
    for label,angle in [('tiny-admitted',0x0343a65e2e69777944ab),('tiny-ambiguous',0x305f98f4642d8be87849)]:
        add('SPC','F2XM1-envelope-'+label,['d9 f0'],[angle],cw=0x3ff,
            note='full64 tiny normal, raw result; challenges software coefficient envelope and last-bit ambiguity, no expected chip word')
    for label,angle in [('tiny',0x3f7f8000000000000000),('negative-zero',0x80000000000000000000)]:
        for rc in range(4):
            add('EXC',f'F2XM1-P-unmasked-{label}-rc{rc}',['d9 f0'],[angle],cw=0x3df|(rc<<10),
                note='PC64 PM0 IEM1, raw result and P after bounded no-WAIT recovery; no assumed original-chip word or entry state')
    # Original-chip probes for the new software precision/cutoff hypothesis.
    for label,angle,pcs in [('maximum-expminus64',0x3fbfffffffffffffffff,[0,2,3]),
                            ('normalization-expminus64',0x3fbfb8aa3b295c17f0bb,[0,2])]:
        for pc in pcs:
            for rc in range(4):
                add('EXC',f'F2XM1-precision-{label}-pc{pc}-rc{rc}',['d9 f0'],[angle],cw=0xff|(pc<<8)|(rc<<10),
                    note='raw original-chip PC/RC contrast at the software tiny cutoff/normalization threshold; no expected hardware word or internal width')
    for label,angle in [('seed-known-minus17',0x3feeced8ce460ed703cf),
                        ('seed-fresh-minus57',0x3fc6ffffffffffffffff),
                        ('seed-fresh-opposite',0x3fe1de9de0a63a5d4980),
                        ('single-factor-boundary',0x3ffda4d3c25e68dc57f3),
                        ('mixed-factors',0x3ffcaf1b880d33a9dac1),
                        ('half-predecessor',0x3ffdffffffffffffffff)]:
        for pc in [0,2,3]:
            for rc in range(4):
                add('EXC',f'F2XM1-reconstruction-{label}-pc{pc}-rc{rc}',['d9 f0'],[angle],cw=0xff|(pc<<8)|(rc<<10),
                    note='raw original-chip seed/reconstruction/RC contrast; challenges rejected software hypothesis, no expected hardware word')
    for label,angle in [('quadratic-alias-a',0x3feee58afa0042f1fbd5),
                        ('quadratic-alias-b',0x3feeea01a0d2e77f02cb),
                        ('seed-coefficient-upper-witness',0x3fdc9b639455f68040ec)]:
        for pc in [0,2,3]:
            for rc in range(4):
                add('EXC',f'F2XM1-seed-{label}-pc{pc}-rc{rc}',['d9 f0'],[angle],cw=0xff|(pc<<8)|(rc<<10),
                    note='raw seed coordinate/borrow/quadratic alias test; no expected chip value or native precision rule')
    # All known discriminators of the rejected reciprocal reconstruction profile.
    # Raw observations only: no E8087 or mathematical answer becomes chip gold.
    reconstruction_witnesses = [
        0x3fef88460181456ff49d,
        0x3ff0b8a9828017257231,
        0x3ff180e4565bbba5d0f8,
        0x3ff1b8a8c9d8be9ae98f,
        0x3ff1b8a8c9d8be9ae998,
        0x3ff1d09f8ae8f6f13ca8,
        0x3ff288900d979a81d6da,
        0x3ff3b8a476150dfe446c,
        0x3ff5b89329ba1fa2a101,
        0x3ff5dbb958d84a513dc5,
        0x3ff6fe0fe6a61a805947,
        0x3ff7b84e236bd563ba53,
        0x3ff7b84e236bd563ba5c,
        0x3ff7f431e36127eb0c62,
        0x3ff8b7f285b778428bf8,
        0x3ff8e66de2ab376b5e1d,
        0x3ff9b73cb42e16914c4f,
        0x3ffa8579052ace614e5d,
        0x3ffcaf1b880d33a9dac1,
        0x3ffda4d3c25e68dc57f3,
        0x3ffdafb86a2d0c33d52c,
        0x3ffdb1509bd9d19860b6,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in reconstruction_witnesses:
        for pc in [0,2,3]:
            for rc in range(4):
                cw=0xff|(pc<<8)|(rc<<10)
                if (angle,cw) not in present:
                    add('EXC',f'F2XM1-reciprocal-reconstruction-{angle:020X}-pc{pc}-rc{rc}',
                        ['d9 f0'],[angle],cw=cw,
                        note='raw reciprocal N/D transfer/reconstruction discriminator; profile is rejected, no expected native word')
    # Frozen independent upper-seed challenge, not expected chip answers.
    quadratic_challenge = [
        0x3fef8000ce2b08f148ca,
        0x3fef80957811d2fbc171,
        0x3fef80c1906e7ff82f8a,
        0x3fef80cf4f84067ef61b,
        0x3fef80db9b213a65ed3d,
        0x3fef812c49eda3ae63d6,
        0x3fef8146d1b7d003699c,
        0x3fef81db6b98b05b4c33,
        0x3fef8264119cf54b9a93,
        0x3fef8310ef748ad9f622,
        0x3fef83673665dee66f8c,
        0x3fef84052c58d6496a79,
        0x3fef846099108fbe823d,
        0x3fef8468d9071a4844cd,
        0x3fef84782728ca1d202e,
        0x3fef8533e4e337e881eb,
        0x3fef855b72c17d754940,
        0x3fef85b0ec7922d592ff,
        0x3fef86196cbd180c9f7d,
        0x3fef8640a60f25f96d92,
        0x3fef86601e293a874283,
        0x3fef8669506c8fcf4247,
        0x3fef869566e8fef4e16f,
        0x3fef87323083274b2fbe,
        0x3fef87464cc017bc4ddc,
        0x3fef874c8de7ebda42a1,
        0x3fef8774de4a0576a74a,
        0x3fef879d490b8d3c4a47,
        0x3fef87c7e12e859ab817,
        0x3fef87d628fba45ce4fe,
        0x3fef87e0f010f08c2f3e,
        0x3fef87e703848d9a1949,
        0x3fef88440a1b7052a550,
        0x3fef8862c6aa74e1331f,
        0x3fef888783a122773444,
        0x3fef88e1fef77275c823,
        0x3fef8929599368d807e3,
        0x3fef894f9c38d4958e6e,
        0x3fef897bd292c96fb252,
        0x3fef8a2283f8c09ef091,
        0x3fef8a480f62611248e3,
        0x3fef8a63b3695393e228,
        0x3fef8ad3a084de2ccabe,
        0x3fef8af18e3a3e50aec6,
        0x3fef8af1d1f204208b9d,
        0x3fef8b7031a3ac805416,
        0x3fef8b70429820046e93,
        0x3fef8b7335e584832a4d,
        0x3fef8b9e51d4bd2368fc,
        0x3fef8bcc9ae5523f2053,
        0x3fef8bce2f8a340037b9,
        0x3fef8be48953dac0121f,
        0x3fef8c328d388d2dacd9,
        0x3fef8c46f0f4cdd66809,
        0x3fef8c743e0ef97521ab,
        0x3fef8ca4d848a799711e,
        0x3fef8cbe94f6cf2671d7,
        0x3fef8d2616a1eb19a560,
        0x3fef8de969d1ba940a60,
        0x3fef8e1b05bc00af1572,
        0x3fef8e289c7aa1c52d89,
        0x3fef8e2df5ad120ae63a,
        0x3fef8e3e0ac88dd40096,
        0x3fef8e5d271a10512b9f,
        0x3fef8ed5cd2d667f06a3,
        0x3fef8f715de0ef92f999,
        0x3fef8fb7005e12ce0726,
        0x3fef8ff04bb1bfeaa50b,
        0x3fef90635c6f095de42a,
        0x3fef90702e0082d6b4ce,
        0x3fef908ddd26724fcd0d,
        0x3fef908fe119d68f97b4,
        0x3fef90b5181af378cc65,
        0x3fef90bdb84092b60fa0,
        0x3fef9107a001ee88baca,
        0x3fef9108ea884d6ac1dd,
        0x3fef914c067f19f0ee31,
        0x3fef91663025a6f08996,
        0x3fef91889800bffe09be,
        0x3fef9209d659c47bae77,
        0x3fef926cca9e4a91e9c9,
        0x3fef9289ae28bdcf10d4,
        0x3fef92922d77e6518b72,
        0x3fef92ef75415945507b,
        0x3fef9388ed62a5ea68e5,
        0x3fef93af5aa880c185d3,
        0x3fef93c8736fa0f7f811,
        0x3fef93d304ef77491aca,
        0x3fef93dea9725d84c343,
        0x3fef9437e1e842e2bf1c,
        0x3fef94ce0672de51fcc6,
        0x3fef956a28e8d66e3ae3,
        0x3fef957ba38a2b0e3361,
        0x3fef95de3331e18523a4,
        0x3fef95ed070d397f08a4,
        0x3fef95fa449df6bd824d,
        0x3fef96ea3bf94174c70c,
        0x3fef9703b40eeb87f15b,
        0x3fef9713dc1b46f0135a,
        0x3fef97160e007766e77f,
        0x3fef972723bcb17211ff,
        0x3fef9740025d673b9657,
        0x3fef9757012dbf1feac1,
        0x3fef977faad897ea1a69,
        0x3fef97b56804b79cb769,
        0x3fef97e6df7c9fe99255,
        0x3fef985ceb6c2e0b2a17,
        0x3fef98625e67e00fb4d5,
        0x3fef987d9b15a5bc6fcd,
        0x3fef98df72c5fce84c91,
        0x3fef9906bd0af760e4c0,
        0x3fef9935ceff93ae4514,
        0x3fef997f3ee9cef007f6,
        0x3fef9985bc08dcd05e2e,
        0x3fef998c9d3770e08e35,
        0x3fef99db0822e67b2223,
        0x3fef9a0476ad6426063b,
        0x3fef9a6ecdab87b41b7a,
        0x3fef9aad165812de288c,
        0x3fef9ab62eedd2742af3,
        0x3fef9abb5a76b2fefe22,
        0x3fef9b187dd68c100760,
        0x3fef9b1c021e180c9134,
        0x3fef9b4789d4fdb30fd7,
        0x3fef9b8ec8444bcdd4ac,
        0x3fef9bb51b15518883ce,
        0x3fef9c15629bef38a90e,
        0x3fef9c54af6f9f9e4181,
        0x3fef9d1a85c0974848e6,
        0x3fef9d4645696ff9d3c3,
        0x3fef9d714420f5def97b,
        0x3fef9d915a5ac2f88d1f,
        0x3fef9da50dc292bb4477,
        0x3fef9dbc7bef8bb98042,
        0x3fef9dd834d056db9e13,
        0x3fef9def1437ba22ecf5,
        0x3fef9e535295c587b586,
        0x3fef9efc128a765486ba,
        0x3fef9f2a95778326f7c5,
        0x3fef9f33233bb24d8f8c,
        0x3fef9fa1decfacee9e0b,
        0x3fef9fac14a435222c6d,
        0x3fef9fd04f88ea2ea9e7,
        0x3fef9fd7af4f7ec0c157,
        0x3fef9fea405615bb597c,
        0x3fef9ffa6d7674cb828e,
        0x3fefa06a38f1b302b4e6,
        0x3fefa06da38eed0679a9,
        0x3fefa0a585c761ee86a4,
        0x3fefa0ea76625a2354df,
        0x3fefa0f69ab261a7c1b8,
        0x3fefa0fdd9f15adc8ed1,
        0x3fefa103a8070487058d,
        0x3fefa1081477046b0319,
        0x3fefa116a4f271b09f4b,
        0x3fefa130693a1f7d9006,
        0x3fefa1b40fc0a5631c01,
        0x3fefa1d03f3ac15f7d5c,
        0x3fefa1d31ac28d4ae036,
        0x3fefa1fa988bf52acc2b,
        0x3fefa210ba604403f30f,
        0x3fefa21711aada765de4,
        0x3fefa22ce823c81e0990,
        0x3fefa24231d321b5c98c,
        0x3fefa2a20ce19d90635f,
        0x3fefa2aaec95011b5c39,
        0x3fefa2d35969ccbbf471,
        0x3fefa2f5909d0bb1eaaa,
        0x3fefa311e2428189e085,
        0x3fefa3181c4179cf0c8e,
        0x3fefa387f9c9eae277dd,
        0x3fefa3936737c460bb9a,
        0x3fefa3de7ac82fd025cd,
        0x3fefa4104fb4e75e7cd0,
        0x3fefa483c5cfee286455,
        0x3fefa4b0b2dd5b25e984,
        0x3fefa4c57d810b82398e,
        0x3fefa4eb477a40c4e36b,
        0x3fefa5131efd7e072890,
        0x3fefa58c676168f4abd6,
        0x3fefa5a0cb29d7ab2c1b,
        0x3fefa5a60addddcd0a07,
        0x3fefa5b9d36e694c861c,
        0x3fefa6049e7e647d02f8,
        0x3fefa62bb0f5ca3eb8aa,
        0x3fefa664af8923ccf20a,
        0x3fefa69af799732b0175,
        0x3fefa6c4f44030246c7f,
        0x3fefa6f5c8ed93cd8b69,
        0x3fefa6fbc2de883bc169,
        0x3fefa7b5d2144cc90edf,
        0x3fefa7fcf52da2d4976e,
        0x3fefa843d1d5d3a75b55,
        0x3fefa860017c84f5affd,
        0x3fefa8e3c7152ce52b7e,
        0x3fefa90dd28c6f932f84,
        0x3fefa92e71c5687062b5,
        0x3fefa943f5fc2d9b07ad,
        0x3fefa9a251630e1370f8,
        0x3fefa9af686a1bbb3713,
        0x3fefa9e32e35d7832468,
        0x3fefaa0cea6f9b7e9758,
        0x3fefaa4268e8e452e484,
        0x3fefaa550b385e57c5da,
        0x3fefaa59ca72841ef8e9,
        0x3fefaa73fb78d4cce3b4,
        0x3fefaa88e7bc4fb93f4c,
        0x3fefab0196e2ad4c9f70,
        0x3fefab849eb98cffbb37,
        0x3fefabc4b7e06195202d,
        0x3fefac019868842c358c,
        0x3fefaccf34631087e264,
        0x3fefad468fc99250da33,
        0x3fefad78f11a5c6c6f9a,
        0x3fefadde344d5dd181a3,
        0x3fefae628d10ff1caadf,
        0x3fefae6f0cc022d9f7ce,
        0x3fefaef2bd3e59ed4431,
        0x3fefaef6101c83fec555,
        0x3fefaf04491b28c7d83b,
        0x3fefaf070e2edf4d57e3,
        0x3fefaf93a22195ab4895,
        0x3fefaf963121dde238e7,
        0x3fefafb6b6c639b447f0,
        0x3fefaff67d17e84ce95f,
        0x3fefb05a8ecb8a79c74a,
        0x3fefb075b46f20041b80,
        0x3fefb08eec744d0e22f7,
        0x3fefb093c77d892c73db,
        0x3fefb0b5437b72431b70,
        0x3fefb0dcae00e92fab20,
        0x3fefb1266e13930af3fa,
        0x3fefb14a548599778f7f,
        0x3fefb18d7438ca9ba503,
        0x3fefb246a762a8640387,
        0x3fefb31a39b274c27147,
        0x3fefb3217028dab6f0f9,
        0x3fefb329d768cbd7602a,
        0x3fefb3bbf03834246d61,
        0x3fefb4266aebcb1e22a7,
        0x3fefb42f7b752d5bebd4,
        0x3fefb430505a93366552,
        0x3fefb48108e37863448c,
        0x3fefb4a126c39608f661,
        0x3fefb4d7f4d37db1e8bd,
        0x3fefb556a28c0694df47,
        0x3fefb5e81bed6cac0461,
        0x3fefb6597f0c51d1ce68,
        0x3fefb66c0cc969311189,
        0x3fefb6c9776e3e4785dc,
        0x3fefb6df37d1c93babdf,
        0x3fefb6ef61a7fd99c776,
        0x3fefb76e1a8bd724f571,
        0x3fefb7e03c5486adf010,
        0x3fefb81f4f3bbaaca0ce,
        0x3fefb855a54a70ac8202,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for index,angle in enumerate(quadratic_challenge):
        modes=[(3,0)] if index%16 else [(pc,rc) for pc in [0,2,3] for rc in range(4)]
        for pc,rc in modes:
            cw=0xff|(pc<<8)|(rc<<10)
            if (angle,cw) not in present:
                add('EXC',f'F2XM1-quadratic-challenge-{angle:020X}-pc{pc}-rc{rc}',
                    ['d9 f0'],[angle],cw=cw,
                    note='raw upper-seed denominator/transfer discriminator; floor32 software hypothesis rejected, no expected native word')
    # Exact inverse-cell witnesses, raw original-chip observations only.
    preparation_cell_witnesses = [
        0x3fc58000000000000001,
        0x3fc6ffffffffffffffff,
        0x3fcca000000000000000,
        0x3fcf8000800000000001,
        0x3fd98000800000000001,
        0x3fdc9b639455f68040ec,
        0x3feeb3c21a21b8352967,
        0x3fef8640a60f25f96d92,
        0x3fef87464cc017bc4ddc,
        0x3fef8862c6aa74e1331f,
        0x3fef95fa449df6bd824d,
        0x3fef9fac14a435222c6d,
        0x3fefb76e1a8bd724f571,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in preparation_cell_witnesses:
        for pc in [0,2,3]:
            for rc in range(4):
                cw=0xff|(pc<<8)|(rc<<10)
                if (angle,cw) not in present:
                    add('EXC',f'F2XM1-preparation-cell-{angle:020X}-pc{pc}-rc{rc}',
                        ['d9 f0'],[angle],cw=cw,
                        note='raw N/D inverse-cell coefficient/numerator witness; no expected chip result or original transfer rule')
    # Independent short-product challenge; raw native observations only.
    short_product_challenge = [
        0x3fc086b8ee1bec0113be,
        0x3fc0cb5b99f7de4bd5f5,
        0x3fc1e4e6b99ef143a9a0,
        0x3fc284b29a6cb19ba2fc,
        0x3fc28d74ffdcf4fd5d2e,
        0x3fc2e12ee4a4fecbd2fe,
        0x3fc2fa8061663f84f2ec,
        0x3fc3880abba1a4139a32,
        0x3fc3d40a126c11cbe7de,
        0x3fc3f197e6fc01f5d5fd,
        0x3fc48c1f883680e1f447,
        0x3fc4c307f43fd361bf00,
        0x3fc4c36bde3a317afb19,
        0x3fc5b8cd11ab4428edad,
        0x3fc5c556940b4e45f4f1,
        0x3fc5db27db7e2d088bc2,
        0x3fc6cfc3b20e95accbb2,
        0x3fc78f25757e8fd5a99b,
        0x3fc8c7e29d6cf3d2dddc,
        0x3fc8cba3a37b93c21e63,
        0x3fc8de3676a86f6ff63a,
        0x3fc9b8936cedd8ea01cc,
        0x3fc9befd580deabadb75,
        0x3fc9decbd66394a4c23c,
        0x3fc9e271f1f75549cdfd,
        0x3fcb8a74f2bdec6e97e9,
        0x3fcc9a0df5ca638f6349,
        0x3fccb91ef6ed05de37cf,
        0x3fcd835cef278d4b4f2c,
        0x3fcd89bccca83d701c2a,
        0x3fcdb534ea2affcfa3fe,
        0x3fcddbd5a1356dfc54d2,
        0x3fcee554f3b81d92f8db,
        0x3fcf832f733d6d4fb0fb,
        0x3fcfb9abc96a7e551cd7,
        0x3fcff1628fda4962f0c7,
        0x3fd1873ee0bddf55cdde,
        0x3fd28f13425c3656e59d,
        0x3fd2a44fbd9d2f639287,
        0x3fd2d316d4c47332d7c8,
        0x3fd2de46ccf55a082dc4,
        0x3fd38085467fb7bd219c,
        0x3fd399316016b11c530b,
        0x3fd3b4e832780c7753c0,
        0x3fd3c0bb327bb2e2251f,
        0x3fd49ac4e3ecc1efee8c,
        0x3fd5a24de152c76c9302,
        0x3fd5b2bb20124ee45900,
        0x3fd5d0de0ca164170ec6,
        0x3fd5da3aab3530866842,
        0x3fd5e3c474a228ebb9a4,
        0x3fd6991077e5b3a41167,
        0x3fd6d8e30ccce98494e7,
        0x3fd6d9e9156ffe649103,
        0x3fd6f97ff72440dcc4c9,
        0x3fd7bc835a3f06fb23cf,
        0x3fd7cae9ac29c3d64929,
        0x3fd8f8152d74ae6d8af6,
        0x3fd9bcc7c00cae7b81b6,
        0x3fda999c008abb3f5959,
        0x3fdaa42b8b1daa10b584,
        0x3fdabc3fa917e0bbbbe1,
        0x3fdadb92537623c81a9c,
        0x3fdaf6541d54a586c51e,
        0x3fdb9e02b84f64d18612,
        0x3fdbaa1c6167a6e140f0,
        0x3fdbb62d4a687416f818,
        0x3fddc2d25631789d05a3,
        0x3fddfe47ff4bd216e20f,
        0x3fde8acd948ba3b93122,
        0x3fde8bfd4fd0eac68438,
        0x3fded552398b1ed70c05,
        0x3fdee722f82fe86b90e2,
        0x3fdfab9a92cad0676a77,
        0x3fdfd6100a52aee23bd5,
        0x3fe096e0aa5f244d9c97,
        0x3fe0b187b8f2446d725f,
        0x3fe0c24f418b5e97cbab,
        0x3fe0cf9e372096f9ad70,
        0x3fe1886edd1e237e7545,
        0x3fe1c8ffefcadd2dda3e,
        0x3fe1d52a6dd25c74c3ab,
        0x3fe1f3013437d2cd192c,
        0x3fe28e7e9bd0372ae9a7,
        0x3fe2c12c4b578ad02727,
        0x3fe2d00f98da173fc287,
        0x3fe49765ec150d3e15c0,
        0x3fe498ed7d3be789a6dc,
        0x3fe4cc6e71ed5411d180,
        0x3fe4e95f52cf57f6548f,
        0x3fe5abb8d39c29da5699,
        0x3fe5ce26e17f4eb39242,
        0x3fe6811aa3b2e311f521,
        0x3fe6939b658ddf6db10b,
        0x3fe6def7a13012524705,
        0x3fe6eb5b368131677513,
        0x3fe788f964a0e3372f0f,
        0x3fe7a473462f5268c180,
        0x3fe7ea48c5ed279fcc33,
        0x3fe8820bfab7dd1d0f71,
        0x3fe8bcfcbe2c50ef9568,
        0x3fe8d8155ddb8e31e633,
        0x3fe99f37b85f312a103c,
        0x3fe9ce121068f5a3d958,
        0x3fe9d628679356cdd83f,
        0x3fe9e565902a8b43094b,
        0x3fea990e75ec88fddd34,
        0x3feaa1bae58c74e770a0,
        0x3feaf3d7db4b82b26125,
        0x3feafc30172e145aac72,
        0x3febaf9633ca5c106db7,
        0x3febe7b8cf928a3411d3,
        0x3febfd8ce1603d54e278,
        0x3febffca8d83547d13b1,
        0x3fec90a0bae5c04a383d,
        0x3fecb84baf174940c661,
        0x3fecc2b0f3779d342b85,
        0x3fece29d86bebadff1fd,
        0x3fecfa5ab3b4fdba1d16,
        0x3fed8af8b792cb5a0ca6,
        0x3fed9d123deb01b5de65,
        0x3fedcb18a3f435118c41,
        0x3fedecb88e1014972a66,
        0x3fee9eed36e17dfbda6e,
        0x3feeaa7fcdcf8bd65b8c,
        0x3feeab92cc63c935b128,
        0x3feed5975a363a23f43b,
        0x3feeff41203aee69c455,
        0x3fef800b26af2f778129,
        0x3fef8010445c3cbc9a8a,
        0x3fef8030ae4045164c04,
        0x3fef8071df5447399685,
        0x3fef80965d45faa67df0,
        0x3fef80abc04cfc7fc786,
        0x3fef80ff3c3b54b80f65,
        0x3fef81235d2b94268dc8,
        0x3fef813b1cd56954580a,
        0x3fef8166cc45c5ad622e,
        0x3fef81a13243b832c6c7,
        0x3fef81c66a1ed70cc325,
        0x3fef8251b5f86fadd7d5,
        0x3fef8292d4bba65cbd62,
        0x3fef82a6218371e01256,
        0x3fef82fde61cbfffffff,
        0x3fef82fde61cc0000000,
        0x3fef82fde61cc0000001,
        0x3fef82fde61ce0000000,
        0x3fef82fe0b5bf45eb68b,
        0x3fef836d821bc6a676e3,
        0x3fef836ea6b7bb1eb014,
        0x3fef83740f3c0c77ca76,
        0x3fef83ad71fdcba4916e,
        0x3fef83df1adcad2e43fe,
        0x3fef83e090c02f5a253e,
        0x3fef841844ee7fffffff,
        0x3fef841844ee80000000,
        0x3fef841844ee80000001,
        0x3fef841844eea0000000,
        0x3fef843e51d9fe126679,
        0x3fef8469c2e86daebf36,
        0x3fef84c099fc7fffffff,
        0x3fef84c099fc80000000,
        0x3fef84c099fc80000001,
        0x3fef84c099fca0000000,
        0x3fef84c4dbf692f12129,
        0x3fef84e551dbf3210a93,
        0x3fef850a438bf9f36574,
        0x3fef8557c578bfffffff,
        0x3fef8557c578c0000000,
        0x3fef8557c578c0000001,
        0x3fef8557c578e0000000,
        0x3fef85686fd64bacffec,
        0x3fef8598626dffffffff,
        0x3fef8598626e00000000,
        0x3fef8598626e00000001,
        0x3fef8598626e20000000,
        0x3fef85e17d638ceda128,
        0x3fef8613bfa1783171ae,
        0x3fef8621605533e2c95a,
        0x3fef86255d9f45b3d565,
        0x3fef866baf48995a1d51,
        0x3fef8697e79c9cb0265b,
        0x3fef86c3db8534da999a,
        0x3fef86fb21307fffffff,
        0x3fef86fb213080000000,
        0x3fef86fb213080000001,
        0x3fef86fb2130a0000000,
        0x3fef86fcb3f9dab40fcb,
        0x3fef8786d26450175436,
        0x3fef87a18d274b0d1e28,
        0x3fef87e6ed56b99cb8a8,
        0x3fef88491189442cf424,
        0x3fef886d0ab1e664459b,
        0x3fef8879debe8b136b9e,
        0x3fef88ddadfc38e1a707,
        0x3fef89265fdb9196ec14,
        0x3fef895ac3cebfffffff,
        0x3fef895ac3cec0000000,
        0x3fef895ac3cec0000001,
        0x3fef895ac3cee0000000,
        0x3fef897627b4fa908cb8,
        0x3fef8997e151bb817ccf,
        0x3fef8a1a4980e61e5145,
        0x3fef8a2f1085fa17ea8a,
        0x3fef8a2f3bf0ffffffff,
        0x3fef8a2f3bf100000000,
        0x3fef8a2f3bf100000001,
        0x3fef8a2f3bf120000000,
        0x3fef8a72f64ebd091ac7,
        0x3fef8a74c0c7c9204a80,
        0x3fef8a9bbb75b4820669,
        0x3fef8aab0bd3c050a4c8,
        0x3fef8aacf2599f9aeaa1,
        0x3fef8b31ad01fc44e12b,
        0x3fef8b85422dd30a4614,
        0x3fef8b8c2cfeec038084,
        0x3fef8b8cf58cfeb8dd2d,
        0x3fef8bd304bbb8654695,
        0x3fef8be31691c7fba969,
        0x3fef8bf3e9a171857275,
        0x3fef8c1eb03e320ffcaa,
        0x3fef8c37a6e082f6d9ab,
        0x3fef8c6e3e52ffffffff,
        0x3fef8c6e3e5300000000,
        0x3fef8c6e3e5300000001,
        0x3fef8c6e3e5320000000,
        0x3fef8ca6813b3d4b21ae,
        0x3fef8cc0c713e7541646,
        0x3fef8d097f0b9ebda664,
        0x3fef8d0ca97d94a3d1d1,
        0x3fef8d6066a931c9a05c,
        0x3fef8d7d1c2b97bfe0cd,
        0x3fef8db807af30e11d1e,
        0x3fef8dfcd00b71d89106,
        0x3fef8e0225d76e73907b,
        0x3fef8ed6a4a2c4caa77d,
        0x3fef8eea22c1675d0402,
        0x3fef8ef3cd00ba2c4f37,
        0x3fef8eface79a1d4057f,
        0x3fef8efc16259e889933,
        0x3fef8f204cf26949854a,
        0x3fef8f317e2db4c4516a,
        0x3fef8f574ba233717486,
        0x3fef8fb7667508c9e9f9,
        0x3fef8fc8d5c111227174,
        0x3fef8fd1b5326b0b966d,
        0x3fef90238c4a0ba2f95c,
        0x3fef90792d206dbc07ec,
        0x3fef90c3d6a22cb87c27,
        0x3fef90d78ac89cfe0dce,
        0x3fef911f53f82fd9f150,
        0x3fef9128e575bfffffff,
        0x3fef9128e575c0000000,
        0x3fef9128e575c0000001,
        0x3fef9128e575e0000000,
        0x3fef91aad215bb8a0633,
        0x3fef9230ecd59a28572b,
        0x3fef92386a5bffffffff,
        0x3fef92386a5c00000000,
        0x3fef92386a5c00000001,
        0x3fef92386a5c20000000,
        0x3fef923dcfd86e01dea9,
        0x3fef92493ef04b120363,
        0x3fef930636a820d95902,
        0x3fef9352060db1cb4243,
        0x3fef936540ba3bc8c006,
        0x3fef93676539f32041c6,
        0x3fef9369ba9ea5f800d8,
        0x3fef93833d7ab922824a,
        0x3fef93a9ca275350d9f4,
        0x3fef93b999db668e7c0c,
        0x3fef93e6d73891b6828c,
        0x3fef93facf257bc739a4,
        0x3fef9465af813396d04c,
        0x3fef94ab6bf9d3cb12c4,
        0x3fef94b21804c2eccea9,
        0x3fef94e573265c8d7e68,
        0x3fef94f4d540a3b626a3,
        0x3fef95c169a37fffffff,
        0x3fef95c169a380000000,
        0x3fef95c169a380000001,
        0x3fef95c169a3a0000000,
        0x3fef95e28551e6cab45d,
        0x3fef95ea11f6ce95864a,
        0x3fef960cfb1ca39dac7f,
        0x3fef96368f0add1f2223,
        0x3fef96435fc78b092dab,
        0x3fef964cba4effffffff,
        0x3fef964cba4f00000000,
        0x3fef964cba4f00000001,
        0x3fef964cba4f20000000,
        0x3fef96819d6fafccd35f,
        0x3fef969ea5173fffffff,
        0x3fef969ea51740000000,
        0x3fef969ea51740000001,
        0x3fef969ea51760000000,
        0x3fef96c6fabfe6377caf,
        0x3fef96e86366bfffffff,
        0x3fef96e86366c0000000,
        0x3fef96e86366c0000001,
        0x3fef96e86366e0000000,
        0x3fef97518c70dcde16f4,
        0x3fef978ed743fe48289f,
        0x3fef97c929b7ad329577,
        0x3fef97ead4692bd1db19,
        0x3fef97fb20e7fd167e69,
        0x3fef98008f723dae77ea,
        0x3fef9833820aadd210c7,
        0x3fef985f2ed51ae62173,
        0x3fef98604316bdb61277,
        0x3fef9878edc57b8056cd,
        0x3fef988dd41a6eeae1c4,
        0x3fef9940a20b330bf639,
        0x3fef997059373316ae94,
        0x3fef9978daa060d5d06b,
        0x3fef9a7f18203b2aa889,
        0x3fef9ae509f3b341947b,
        0x3fef9b5beb457d05e918,
        0x3fef9ba12f8f8c842017,
        0x3fef9bced4607b26fcd7,
        0x3fef9bf246d3da0a04eb,
        0x3fef9c313257dd5fee2c,
        0x3fef9c7d74c14be72234,
        0x3fef9d4c1fca6d01103a,
        0x3fef9d6b91f499ccab4c,
        0x3fef9dc4f8753fffffff,
        0x3fef9dc4f87540000000,
        0x3fef9dc4f87540000001,
        0x3fef9dc4f87560000000,
        0x3fef9dd86029f3411f4d,
        0x3fef9e00114fb26d65dd,
        0x3fef9e11bcb6575dfc51,
        0x3fef9e3501d4fa6356dc,
        0x3fef9e808930bfffffff,
        0x3fef9e808930c0000000,
        0x3fef9e808930c0000001,
        0x3fef9e808930e0000000,
        0x3fef9ec68c4092285343,
        0x3fef9ee17f6eaee25938,
        0x3fef9ee380943fffffff,
        0x3fef9ee3809440000000,
        0x3fef9ee3809440000001,
        0x3fef9ee3809460000000,
        0x3fef9ee5c5d3bfffffff,
        0x3fef9ee5c5d3c0000000,
        0x3fef9ee5c5d3c0000001,
        0x3fef9ee5c5d3e0000000,
        0x3fef9eeab06bf7c7d27e,
        0x3fef9ef635ccb2998ff7,
        0x3fef9efe933ed0ee1ad2,
        0x3fef9f26048f71abecc7,
        0x3fef9f4c746acdac26e8,
        0x3fef9f4e09af3fffffff,
        0x3fef9f4e09af40000000,
        0x3fef9f4e09af40000001,
        0x3fef9f4e09af60000000,
        0x3fef9f50017f4f58050a,
        0x3fef9f818f78df9e3605,
        0x3fef9fa4f4cd320fd4ad,
        0x3fef9fd9f20cb9d0dab8,
        0x3fefa022bd843dd6dfbd,
        0x3fefa03a7cbeffffffff,
        0x3fefa03a7cbf00000000,
        0x3fefa03a7cbf00000001,
        0x3fefa03a7cbf20000000,
        0x3fefa08c8f4cfd9d7b8e,
        0x3fefa08cf9a46d2838e9,
        0x3fefa08dcb5a3fffffff,
        0x3fefa08dcb5a40000000,
        0x3fefa08dcb5a40000001,
        0x3fefa08dcb5a60000000,
        0x3fefa0adcb5dc1caecea,
        0x3fefa1648d143fffffff,
        0x3fefa1648d1440000000,
        0x3fefa1648d1440000001,
        0x3fefa1648d1460000000,
        0x3fefa18625fa2df24ee0,
        0x3fefa1af2c42e55fe0e3,
        0x3fefa1bcceca150e2c1c,
        0x3fefa248ba963fffffff,
        0x3fefa248ba9640000000,
        0x3fefa248ba9640000001,
        0x3fefa248ba9660000000,
        0x3fefa26267a52bf4cff4,
        0x3fefa2e6a4fbba1da328,
        0x3fefa2f046979fadc25c,
        0x3fefa324353f7fffffff,
        0x3fefa324353f80000000,
        0x3fefa324353f80000001,
        0x3fefa324353fa0000000,
        0x3fefa3bafca2869ad437,
        0x3fefa3c6b5e6796ba5d4,
        0x3fefa3d2cf31ffffffff,
        0x3fefa3d2cf3200000000,
        0x3fefa3d2cf3200000001,
        0x3fefa3d2cf3220000000,
        0x3fefa406bb9cf66e566b,
        0x3fefa432f806d838cc17,
        0x3fefa48c5862ea1600b4,
        0x3fefa4aa00ae76c0ec56,
        0x3fefa4eac8c0feeed240,
        0x3fefa4ebd270a91ef3f7,
        0x3fefa53511ee10488533,
        0x3fefa5fc5d51f709230f,
        0x3fefa663280bd0ba76fd,
        0x3fefa671bb316948619c,
        0x3fefa671edebe70592b9,
        0x3fefa69c34f2f1c4006b,
        0x3fefa6a6ff011b94bc60,
        0x3fefa6c3ca795e0e746b,
        0x3fefa6de53ce76b22b02,
        0x3fefa6f9fcedffffffff,
        0x3fefa6f9fcee00000000,
        0x3fefa6f9fcee00000001,
        0x3fefa6f9fcee20000000,
        0x3fefa71296444d2da760,
        0x3fefa7147257792dcf96,
        0x3fefa71a58085c2310cc,
        0x3fefa7649082f7a7266c,
        0x3fefa7af4ad4da52f7ac,
        0x3fefa7dfbca946aa3bd5,
        0x3fefa80b50a7b43f6f5f,
        0x3fefa8128249c605cbdd,
        0x3fefa821af13363eb019,
        0x3fefa861a5cb9552122f,
        0x3fefa8b8f7c160e9de27,
        0x3fefa8db5450ae7e62a6,
        0x3fefa901a2467d3128ed,
        0x3fefa95c3e311f060f4d,
        0x3fefa974af5a0cff1423,
        0x3fefa9e8bf227fffffff,
        0x3fefa9e8bf2280000000,
        0x3fefa9e8bf2280000001,
        0x3fefa9e8bf22a0000000,
        0x3fefaa0ecc6708c1559e,
        0x3fefaa18d1cfc0296a49,
        0x3fefaa6ea2dfffffffff,
        0x3fefaa6ea2e000000000,
        0x3fefaa6ea2e000000001,
        0x3fefaa6ea2e020000000,
        0x3fefaac5a2f5ce6db60d,
        0x3fefab3ce4e335277da9,
        0x3fefab3e2de2d40a66a9,
        0x3fefab62f066ffffffff,
        0x3fefab62f06700000000,
        0x3fefab62f06700000001,
        0x3fefab62f06720000000,
        0x3fefab7f5924b1184e70,
        0x3fefabc77c847eb3352a,
        0x3fefabcc76179f23dca7,
        0x3fefabf518507d63554e,
        0x3fefac10539b38e0e161,
        0x3fefad19ddfa70bc3cc8,
        0x3fefad242abbcbfb9044,
        0x3fefad2b2118a76b8e55,
        0x3fefad5642e9431b20f8,
        0x3fefad60438158c7229d,
        0x3fefad6321000e0255bc,
        0x3fefad8a78e0bdfb4a39,
        0x3fefae31cf60fbaea160,
        0x3fefae32e879db9e544f,
        0x3fefaea81bdcd4425d8c,
        0x3fefaf1ad2d5ceb38a10,
        0x3fefaf40311d89a2f9e5,
        0x3fefaf82b473e8959712,
        0x3fefafb00f155e23fd13,
        0x3fefb00ff6a3e7c6f7ce,
        0x3fefb01efd804178f018,
        0x3fefb08f82cb6f3c8959,
        0x3fefb0a494f5d0da8aad,
        0x3fefb0fd418e4e6218a2,
        0x3fefb0fe3b414783c757,
        0x3fefb1378e0cad173217,
        0x3fefb13958d9faaf35c1,
        0x3fefb1c8f23813a1c557,
        0x3fefb1ce7e05d90f8dbb,
        0x3fefb231e70c54dc684c,
        0x3fefb27eca2736ffff0f,
        0x3fefb2b1cfe9e2da33db,
        0x3fefb2c7e64c6c145aba,
        0x3fefb2da66fc342b8ad3,
        0x3fefb2e55a857ac60a2f,
        0x3fefb330c1623e1f99d2,
        0x3fefb34e570042e350f1,
        0x3fefb35b23b33aa445b9,
        0x3fefb37be062dfd0de08,
        0x3fefb38791e4f597e464,
        0x3fefb397cd48261118ca,
        0x3fefb3a724bb0143afc8,
        0x3fefb3f6a85b72380ea9,
        0x3fefb4164a4cada41765,
        0x3fefb44b00b0195b771f,
        0x3fefb45ed2050b7084d5,
        0x3fefb470a93a03b748b5,
        0x3fefb4b3af137fffffff,
        0x3fefb4b3af1380000000,
        0x3fefb4b3af1380000001,
        0x3fefb4b3af13a0000000,
        0x3fefb4c889bd6722cc1d,
        0x3fefb52abf1db597a8dd,
        0x3fefb634484d7f35fbbf,
        0x3fefb66747318f2dae53,
        0x3fefb68c58671136f407,
        0x3fefb7176d01f4f2dd1b,
        0x3fefb7890426ee22393a,
        0x3fefb7c5ebe1df39cb22,
        0x3fefb8333a07b290dd70,
        0x3fefb844de55bfffffff,
        0x3fefb844de55c0000000,
        0x3fefb844de55c0000001,
        0x3fefb844de55e0000000,
        0x3fefb892ac133768fb5c,
    ]
    short_full_controls = {
        0x3fc086b8ee1bec0113be,
        0x3fd399316016b11c530b,
        0x3fe2d00f98da173fc287,
        0x3feeff41203aee69c455,
        0x3fef800b26af2f778129,
        0x3fef8030ae4045164c04,
        0x3fef82fde61cbfffffff,
        0x3fef8fb7667508c9e9f9,
        0x3fef9230ecd59a28572b,
        0x3fef92386a5c00000001,
        0x3fefa08dcb5a40000000,
        0x3fefa406bb9cf66e566b,
        0x3fefa6a6ff011b94bc60,
        0x3fefb7890426ee22393a,
        0x3fefb844de55e0000000,
        0x3fefb892ac133768fb5c,
    }
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in short_product_challenge:
        modes=[(pc,rc) for pc in [0,2,3] for rc in range(4)] if angle in short_full_controls else [(3,0)]
        for pc,rc in modes:
            cw=0xff|(pc<<8)|(rc<<10)
            if (angle,cw) not in present:
                add('EXC',f'F2XM1-short-product-{angle:020X}-pc{pc}-rc{rc}',
                    ['d9 f0'],[angle],cw=cw,
                    note='raw independent uniform-short-product discriminator; software agreement does not identify native precision or transfer rules')
    # Remaining21 reconstruction witnesses plus isolated-factor exclusion cores.
    reconstruction_witnesses = [
        0x3feffffffffffffffffe,
        0x3ff0b8a9828017257231,
        0x3ff0b8a9828017257234,
        0x3ff180e4565bbba5d0f8,
        0x3ff1b8a8c9d8be9ae98f,
        0x3ff1b8a8c9d8be9ae998,
        0x3ff1d09f8ae8f6f13ca8,
        0x3ff288900d979a81d6da,
        0x3ff3b8a476150dfe446c,
        0x3ff5b89329ba1fa2a101,
        0x3ff5dbb958d84a513dc5,
        0x3ff6fe0fe6a61a805947,
        0x3ff7b84e236bd563ba53,
        0x3ff7b84e236bd563ba57,
        0x3ff7b84e236bd563ba5c,
        0x3ff7f431e36127eb0c62,
        0x3ff8b7f285b778428bf8,
        0x3ff8e66de2ab376b5e1d,
        0x3ff9b73cb42e16914c4f,
        0x3ffa8579052ace614e5d,
        0x3ffcaf1b880d33a9dac1,
        0x3ffda4d3c25e68dc57f3,
        0x3ffdafb86a2d0c33d52c,
        0x3ffdb1509bd9d19860b6,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in reconstruction_witnesses:
        for pc in [0,2,3]:
            for rc in range(4):
                cw=0xff|(pc<<8)|(rc<<10)
                if (angle,cw) not in present:
                    add('EXC',f'F2XM1-factor-transfer-{angle:020X}-pc{pc}-rc{rc}',
                        ['d9 f0'],[angle],cw=cw,
                        note='raw remaining reconstruction/isolated-factor witness; neither mathematical RNE nor software output is a native gold')
                    present.add((angle,cw))
    # Complete prior software study corpus for one-session physical observation.
    grs_corpus_missing = [
        0x3fc08000000000000000,
        0x3fc08000000000000001,
        0x3fc08000000000000002,
        0x3fc08000000000000003,
        0x3fc0800000000001ffff,
        0x3fc08000000000020000,
        0x3fc08000000000020001,
        0x3fc0800000007fffffff,
        0x3fc08000000080000000,
        0x3fc08000000080000001,
        0x3fc080007fffffffffff,
        0x3fc08000800000000000,
        0x3fc08000800000000001,
        0x3fc096b1482ee77919b8,
        0x3fc09fffffffffffffff,
        0x3fc0a000000000000000,
        0x3fc0a000000000000001,
        0x3fc0d0d1d0634fb7d065,
        0x3fc0d802b9c6722f8b60,
        0x3fc0e07d825814959371,
        0x3fc0fffffffffffffffe,
        0x3fc0ffffffffffffffff,
        0x3fc18000000000000000,
        0x3fc18000000000000001,
        0x3fc18000000000000002,
        0x3fc18000000000000003,
        0x3fc1800000000001ffff,
        0x3fc18000000000020000,
        0x3fc18000000000020001,
        0x3fc1800000007fffffff,
        0x3fc18000000080000000,
        0x3fc18000000080000001,
        0x3fc180007fffffffffff,
        0x3fc18000800000000000,
        0x3fc18000800000000001,
        0x3fc1960f931a905775b0,
        0x3fc19d0397a6f9da5e31,
        0x3fc19fffffffffffffff,
        0x3fc1a000000000000000,
        0x3fc1a000000000000001,
        0x3fc1c984c4e1367a378d,
        0x3fc1d480818389dc1826,
        0x3fc1dbf3719fc0539080,
        0x3fc1e461b37da2236c92,
        0x3fc1f7063a3b6d8afd05,
        0x3fc1fffffffffffffffe,
        0x3fc1ffffffffffffffff,
        0x3fc28000000000000000,
        0x3fc28000000000000001,
        0x3fc28000000000000002,
        0x3fc28000000000000003,
        0x3fc2800000000001ffff,
        0x3fc28000000000020000,
        0x3fc28000000000020001,
        0x3fc2800000007fffffff,
        0x3fc28000000080000000,
        0x3fc28000000080000001,
        0x3fc280007fffffffffff,
        0x3fc28000800000000000,
        0x3fc28000800000000001,
        0x3fc28f951b04760b95ab,
        0x3fc29d3e806bf7063fd7,
        0x3fc29fffffffffffffff,
        0x3fc2a000000000000000,
        0x3fc2a000000000000001,
        0x3fc2d3e25a0f51f418bf,
        0x3fc2e1a2f493bc37965d,
        0x3fc2e49c7a115d6b0eeb,
        0x3fc2ecc344bc2785191a,
        0x3fc2fffffffffffffffe,
        0x3fc2ffffffffffffffff,
        0x3fc38000000000000000,
        0x3fc38000000000000001,
        0x3fc38000000000000002,
        0x3fc38000000000000003,
        0x3fc3800000000001ffff,
        0x3fc38000000000020000,
        0x3fc38000000000020001,
        0x3fc3800000007fffffff,
        0x3fc38000000080000000,
        0x3fc38000000080000001,
        0x3fc380007fffffffffff,
        0x3fc38000800000000000,
        0x3fc38000800000000001,
        0x3fc39b0be9d5ca48ee64,
        0x3fc39fffffffffffffff,
        0x3fc3a000000000000000,
        0x3fc3a000000000000001,
        0x3fc3ac5a5b8883a612a5,
        0x3fc3f191913a11bf6eac,
        0x3fc3f2b114bdb88e85da,
        0x3fc3fffffffffffffffe,
        0x3fc3ffffffffffffffff,
        0x3fc48000000000000000,
        0x3fc48000000000000001,
        0x3fc48000000000000002,
        0x3fc48000000000000003,
        0x3fc4800000000001ffff,
        0x3fc48000000000020000,
        0x3fc48000000000020001,
        0x3fc4800000007fffffff,
        0x3fc48000000080000000,
        0x3fc48000000080000001,
        0x3fc480007fffffffffff,
        0x3fc48000800000000000,
        0x3fc48000800000000001,
        0x3fc49fffffffffffffff,
        0x3fc4a000000000000000,
        0x3fc4a000000000000001,
        0x3fc4a2fe8ddbbae12db3,
        0x3fc4bd84e7404812976b,
        0x3fc4bef7c7e9f915dbc1,
        0x3fc4dec9901cd4e3bd95,
        0x3fc4f1356e98e19a7e8d,
        0x3fc4fffffffffffffffe,
        0x3fc4ffffffffffffffff,
        0x3fc58000000000000000,
        0x3fc58000000000000002,
        0x3fc58000000000000003,
        0x3fc5800000000001ffff,
        0x3fc58000000000020000,
        0x3fc58000000000020001,
        0x3fc5800000007fffffff,
        0x3fc58000000080000000,
        0x3fc58000000080000001,
        0x3fc580007fffffffffff,
        0x3fc58000800000000000,
        0x3fc58000800000000001,
        0x3fc59d24617fa0047545,
        0x3fc59fffffffffffffff,
        0x3fc5a000000000000000,
        0x3fc5a000000000000001,
        0x3fc5bad2cfc8175667b5,
        0x3fc5ccef8c41c0a73b5b,
        0x3fc5d2b7bb047eda339f,
        0x3fc5ec1764b6b4760e77,
        0x3fc5ee50627c111beacd,
        0x3fc5fffffffffffffffe,
        0x3fc5ffffffffffffffff,
        0x3fc68000000000000000,
        0x3fc68000000000000001,
        0x3fc68000000000000002,
        0x3fc68000000000000003,
        0x3fc6800000000001ffff,
        0x3fc68000000000020000,
        0x3fc68000000000020001,
        0x3fc6800000007fffffff,
        0x3fc68000000080000000,
        0x3fc68000000080000001,
        0x3fc680007fffffffffff,
        0x3fc68000800000000000,
        0x3fc68000800000000001,
        0x3fc6966d75ec83f0ed7f,
        0x3fc69fffffffffffffff,
        0x3fc6a000000000000000,
        0x3fc6a000000000000001,
        0x3fc6a05f72a94023605b,
        0x3fc6a27af1bb6799772d,
        0x3fc6c26cb7be5a2a555c,
        0x3fc6c42a9c280f3eb741,
        0x3fc6eaac5ea601010e19,
        0x3fc6fffffffffffffffe,
        0x3fc78000000000000000,
        0x3fc78000000000000001,
        0x3fc78000000000000002,
        0x3fc78000000000000003,
        0x3fc7800000000001ffff,
        0x3fc78000000000020000,
        0x3fc78000000000020001,
        0x3fc7800000007fffffff,
        0x3fc78000000080000000,
        0x3fc78000000080000001,
        0x3fc780007fffffffffff,
        0x3fc78000800000000000,
        0x3fc78000800000000001,
        0x3fc78284b749f4d8e056,
        0x3fc789a2277c26137947,
        0x3fc79fffffffffffffff,
        0x3fc7a000000000000000,
        0x3fc7a000000000000001,
        0x3fc7a5b5f1453f9d7dc6,
        0x3fc7d320d7859962704d,
        0x3fc7f2cc6474adbb1c28,
        0x3fc7fffffffffffffffe,
        0x3fc7ffffffffffffffff,
        0x3fc88000000000000000,
        0x3fc88000000000000001,
        0x3fc88000000000000002,
        0x3fc88000000000000003,
        0x3fc8800000000001ffff,
        0x3fc88000000000020000,
        0x3fc88000000000020001,
        0x3fc8800000007fffffff,
        0x3fc88000000080000000,
        0x3fc88000000080000001,
        0x3fc880007fffffffffff,
        0x3fc88000800000000000,
        0x3fc88000800000000001,
        0x3fc88ed5366283ab34a6,
        0x3fc8940ec0c71b424079,
        0x3fc89fffffffffffffff,
        0x3fc8a000000000000000,
        0x3fc8a000000000000001,
        0x3fc8d613856ab26ea0ea,
        0x3fc8e23adffe6298dd99,
        0x3fc8e6457c3f94fd7390,
        0x3fc8fffffffffffffffe,
        0x3fc8ffffffffffffffff,
        0x3fc98000000000000000,
        0x3fc98000000000000001,
        0x3fc98000000000000002,
        0x3fc98000000000000003,
        0x3fc9800000000001ffff,
        0x3fc98000000000020000,
        0x3fc98000000000020001,
        0x3fc9800000007fffffff,
        0x3fc98000000080000000,
        0x3fc98000000080000001,
        0x3fc980007fffffffffff,
        0x3fc98000800000000000,
        0x3fc98000800000000001,
        0x3fc99fffffffffffffff,
        0x3fc9a000000000000000,
        0x3fc9a000000000000001,
        0x3fc9a14fbd4d845724e2,
        0x3fc9a2b65a0e6440b5c2,
        0x3fc9a85133f5205ec275,
        0x3fc9be1ae3bec67b6e94,
        0x3fc9d60630e1fa9d91f2,
        0x3fc9fffffffffffffffe,
        0x3fc9ffffffffffffffff,
        0x3fca8000000000000000,
        0x3fca8000000000000001,
        0x3fca8000000000000002,
        0x3fca8000000000000003,
        0x3fca800000000001ffff,
        0x3fca8000000000020000,
        0x3fca8000000000020001,
        0x3fca800000007fffffff,
        0x3fca8000000080000000,
        0x3fca8000000080000001,
        0x3fca80007fffffffffff,
        0x3fca8000800000000000,
        0x3fca8000800000000001,
        0x3fca893ecbaef03424dc,
        0x3fca8fe6bd3ee46a153f,
        0x3fca96eac491c609c081,
        0x3fca9fffffffffffffff,
        0x3fcaa000000000000000,
        0x3fcaa000000000000001,
        0x3fcaabeb45fe2e8ddb5f,
        0x3fcae1a97a4586483e8e,
        0x3fcaf807ac269e8255f8,
        0x3fcafffffffffffffffe,
        0x3fcaffffffffffffffff,
        0x3fcb8000000000000000,
        0x3fcb8000000000000001,
        0x3fcb8000000000000002,
        0x3fcb8000000000000003,
        0x3fcb800000000001ffff,
        0x3fcb8000000000020000,
        0x3fcb8000000000020001,
        0x3fcb800000007fffffff,
        0x3fcb8000000080000000,
        0x3fcb8000000080000001,
        0x3fcb80007fffffffffff,
        0x3fcb8000800000000000,
        0x3fcb8000800000000001,
        0x3fcb894f0b43b7027b27,
        0x3fcb9fffffffffffffff,
        0x3fcba000000000000000,
        0x3fcba000000000000001,
        0x3fcbc7b9f2e31d5ddd8f,
        0x3fcbd6e8b0dcac852953,
        0x3fcbe027124475d0eeac,
        0x3fcbe35c87af9391b53f,
        0x3fcbfffffffffffffffe,
        0x3fcbffffffffffffffff,
        0x3fcc8000000000000000,
        0x3fcc8000000000000001,
        0x3fcc8000000000000002,
        0x3fcc8000000000000003,
        0x3fcc800000000001ffff,
        0x3fcc8000000000020000,
        0x3fcc8000000000020001,
        0x3fcc800000007fffffff,
        0x3fcc8000000080000000,
        0x3fcc8000000080000001,
        0x3fcc80007fffffffffff,
        0x3fcc8000800000000000,
        0x3fcc8000800000000001,
        0x3fcc99454a899cc73970,
        0x3fcc9fffffffffffffff,
        0x3fcca000000000000001,
        0x3fccc31f2dd0dde6a22a,
        0x3fccc88bc74411f9da67,
        0x3fccdb7ed8bd1d3e0a31,
        0x3fccfedea9df706213e8,
        0x3fccfffffffffffffffe,
        0x3fccffffffffffffffff,
        0x3fcd8000000000000000,
        0x3fcd8000000000000001,
        0x3fcd8000000000000002,
        0x3fcd8000000000000003,
        0x3fcd800000000001ffff,
        0x3fcd8000000000020000,
        0x3fcd8000000000020001,
        0x3fcd800000007fffffff,
        0x3fcd8000000080000000,
        0x3fcd8000000080000001,
        0x3fcd80007fffffffffff,
        0x3fcd8000800000000000,
        0x3fcd8000800000000001,
        0x3fcd8370666453d6b72e,
        0x3fcd8498507d3e437d0f,
        0x3fcd9fffffffffffffff,
        0x3fcda000000000000000,
        0x3fcda000000000000001,
        0x3fcda0da0da2a3a86b8a,
        0x3fcdaa6d428ca67c894e,
        0x3fcdb472d547691fbfa0,
        0x3fcdda4accaa92da1486,
        0x3fcde57e555abff18db4,
        0x3fcdf2a5c06bbfff9515,
        0x3fcdfffffffffffffffe,
        0x3fcdffffffffffffffff,
        0x3fce8000000000000000,
        0x3fce8000000000000001,
        0x3fce8000000000000002,
        0x3fce8000000000000003,
        0x3fce800000000001ffff,
        0x3fce8000000000020000,
        0x3fce8000000000020001,
        0x3fce800000007fffffff,
        0x3fce8000000080000000,
        0x3fce8000000080000001,
        0x3fce80007fffffffffff,
        0x3fce8000800000000000,
        0x3fce8000800000000001,
        0x3fce99854ab70637f0cf,
        0x3fce9fffffffffffffff,
        0x3fcea000000000000000,
        0x3fcea000000000000001,
        0x3fcea38d85a56bdad1fd,
        0x3fceb19dd5869bc4426c,
        0x3fceb543554231cc6734,
        0x3fcee408df3e5a648556,
        0x3fcef3660e4ed95e4e41,
        0x3fcefa6f668a2dcab3c7,
        0x3fcefffffffffffffffe,
        0x3fceffffffffffffffff,
        0x3fcf8000000000000000,
        0x3fcf8000000000000001,
        0x3fcf8000000000000002,
        0x3fcf8000000000000003,
        0x3fcf800000000001ffff,
        0x3fcf8000000000020000,
        0x3fcf8000000000020001,
        0x3fcf800000007fffffff,
        0x3fcf8000000080000000,
        0x3fcf8000000080000001,
        0x3fcf80007fffffffffff,
        0x3fcf8000800000000000,
        0x3fcf9fffffffffffffff,
        0x3fcfa000000000000000,
        0x3fcfa000000000000001,
        0x3fcfa5c7508ae1e907bc,
        0x3fcfafb2093b36d5200f,
        0x3fcfe6ebb8d229e04e56,
        0x3fcff1f1c7cd429d08e0,
        0x3fcffffffffffffffffe,
        0x3fcfffffffffffffffff,
        0x3fd08000000000000000,
        0x3fd08000000000000001,
        0x3fd08000000000000002,
        0x3fd08000000000000003,
        0x3fd0800000000001ffff,
        0x3fd08000000000020000,
        0x3fd08000000000020001,
        0x3fd0800000007fffffff,
        0x3fd08000000080000000,
        0x3fd08000000080000001,
        0x3fd080007fffffffffff,
        0x3fd08000800000000000,
        0x3fd08000800000000001,
        0x3fd08bf1361911500a24,
        0x3fd09fffffffffffffff,
        0x3fd0a000000000000000,
        0x3fd0a000000000000001,
        0x3fd0b1c08831daabe8f9,
        0x3fd0c64c66d7bbf5cf5f,
        0x3fd0e02c481223deffcf,
        0x3fd0e7b02d83985f9565,
        0x3fd0ec8ff9fc43ad4646,
        0x3fd0f7df9b4582300bf5,
        0x3fd0fffffffffffffffe,
        0x3fd0ffffffffffffffff,
        0x3fd18000000000000000,
        0x3fd18000000000000001,
        0x3fd18000000000000002,
        0x3fd18000000000000003,
        0x3fd1800000000001ffff,
        0x3fd18000000000020000,
        0x3fd18000000000020001,
        0x3fd1800000007fffffff,
        0x3fd18000000080000000,
        0x3fd18000000080000001,
        0x3fd180007fffffffffff,
        0x3fd18000800000000000,
        0x3fd18000800000000001,
        0x3fd181b8a21607caf953,
        0x3fd19fffffffffffffff,
        0x3fd1a000000000000000,
        0x3fd1a000000000000001,
        0x3fd1a3d1e9fb00093b72,
        0x3fd1cf0dc0a2ca927d24,
        0x3fd1d54476b0f23f6fdd,
        0x3fd1fffffffffffffffe,
        0x3fd1ffffffffffffffff,
        0x3fd28000000000000000,
        0x3fd28000000000000001,
        0x3fd28000000000000002,
        0x3fd28000000000000003,
        0x3fd2800000000001ffff,
        0x3fd28000000000020000,
        0x3fd28000000000020001,
        0x3fd2800000007fffffff,
        0x3fd28000000080000000,
        0x3fd28000000080000001,
        0x3fd280007fffffffffff,
        0x3fd28000800000000000,
        0x3fd28000800000000001,
        0x3fd281682dd5448b53a2,
        0x3fd28d0f7418f0422f1c,
        0x3fd29fffffffffffffff,
        0x3fd2a000000000000000,
        0x3fd2a000000000000001,
        0x3fd2a8135cede30f8feb,
        0x3fd2bf23043f3d878e5f,
        0x3fd2e7d06343fc3920dd,
        0x3fd2fffffffffffffffe,
        0x3fd2ffffffffffffffff,
        0x3fd38000000000000000,
        0x3fd38000000000000001,
        0x3fd38000000000000002,
        0x3fd38000000000000003,
        0x3fd3800000000001ffff,
        0x3fd38000000000020000,
        0x3fd38000000000020001,
        0x3fd3800000007fffffff,
        0x3fd38000000080000000,
        0x3fd38000000080000001,
        0x3fd380007fffffffffff,
        0x3fd38000800000000000,
        0x3fd38000800000000001,
        0x3fd386f45c6fcea5579b,
        0x3fd389ffca3b929058c6,
        0x3fd39a61480761eb6f7a,
        0x3fd39fffffffffffffff,
        0x3fd3a000000000000000,
        0x3fd3a000000000000001,
        0x3fd3c7cc6924abc51e42,
        0x3fd3f60cd8e4d20e0434,
        0x3fd3ff042496b1b92be1,
        0x3fd3fffffffffffffffe,
        0x3fd3ffffffffffffffff,
        0x3fd48000000000000000,
        0x3fd48000000000000001,
        0x3fd48000000000000002,
        0x3fd48000000000000003,
        0x3fd4800000000001ffff,
        0x3fd48000000000020000,
        0x3fd48000000000020001,
        0x3fd4800000007fffffff,
        0x3fd48000000080000000,
        0x3fd48000000080000001,
        0x3fd480007fffffffffff,
        0x3fd48000800000000000,
        0x3fd48000800000000001,
        0x3fd48d3f9a5ededf883f,
        0x3fd49fffffffffffffff,
        0x3fd4a000000000000000,
        0x3fd4a000000000000001,
        0x3fd4b5c4cafd56655cdc,
        0x3fd4ce1e73c292cad2b5,
        0x3fd4fe2a2d2b94c89491,
        0x3fd4fffffffffffffffe,
        0x3fd4ffffffffffffffff,
        0x3fd58000000000000000,
        0x3fd58000000000000001,
        0x3fd58000000000000002,
        0x3fd58000000000000003,
        0x3fd5800000000001ffff,
        0x3fd58000000000020000,
        0x3fd58000000000020001,
        0x3fd5800000007fffffff,
        0x3fd58000000080000000,
        0x3fd58000000080000001,
        0x3fd580007fffffffffff,
        0x3fd58000800000000000,
        0x3fd58000800000000001,
        0x3fd5838833cb97973053,
        0x3fd59fffffffffffffff,
        0x3fd5a000000000000000,
        0x3fd5a000000000000001,
        0x3fd5ab73655ea6f6817e,
        0x3fd5ce15a667c165ec13,
        0x3fd5d24ac30f38cb1c9c,
        0x3fd5d4d39c697b4b81dc,
        0x3fd5e0ec89d951e52da6,
        0x3fd5fffffffffffffffe,
        0x3fd5ffffffffffffffff,
        0x3fd68000000000000000,
        0x3fd68000000000000001,
        0x3fd68000000000000002,
        0x3fd68000000000000003,
        0x3fd6800000000001ffff,
        0x3fd68000000000020000,
        0x3fd68000000000020001,
        0x3fd6800000007fffffff,
        0x3fd68000000080000000,
        0x3fd68000000080000001,
        0x3fd680007fffffffffff,
        0x3fd68000800000000000,
        0x3fd68000800000000001,
        0x3fd690f23f25f2c661da,
        0x3fd69fffffffffffffff,
        0x3fd6a000000000000000,
        0x3fd6a000000000000001,
        0x3fd6a92bc54dc847789e,
        0x3fd6acf3c920ad070160,
        0x3fd6d8afc9ace81c9e06,
        0x3fd6edb13a48e8f44405,
        0x3fd6fffffffffffffffe,
        0x3fd6ffffffffffffffff,
        0x3fd78000000000000000,
        0x3fd78000000000000001,
        0x3fd78000000000000002,
        0x3fd78000000000000003,
        0x3fd7800000000001ffff,
        0x3fd78000000000020000,
        0x3fd78000000000020001,
        0x3fd7800000007fffffff,
        0x3fd78000000080000000,
        0x3fd78000000080000001,
        0x3fd780007fffffffffff,
        0x3fd78000800000000000,
        0x3fd78000800000000001,
        0x3fd79307d7665bf2812c,
        0x3fd79bb40c79b25eadb4,
        0x3fd79fffffffffffffff,
        0x3fd7a000000000000000,
        0x3fd7a000000000000001,
        0x3fd7c8d05a0b666f4a3e,
        0x3fd7cdf4763936edc96e,
        0x3fd7d12d554d2fd44439,
        0x3fd7fffffffffffffffe,
        0x3fd7ffffffffffffffff,
        0x3fd88000000000000000,
        0x3fd88000000000000001,
        0x3fd88000000000000002,
        0x3fd88000000000000003,
        0x3fd8800000000001ffff,
        0x3fd88000000000020000,
        0x3fd88000000000020001,
        0x3fd8800000007fffffff,
        0x3fd88000000080000000,
        0x3fd88000000080000001,
        0x3fd880007fffffffffff,
        0x3fd88000800000000000,
        0x3fd88000800000000001,
        0x3fd8851960746f907390,
        0x3fd89fffffffffffffff,
        0x3fd8a000000000000000,
        0x3fd8a000000000000001,
        0x3fd8b6874ce740842cd2,
        0x3fd8c059ef5c00510016,
        0x3fd8ed1eaa774d09ea0a,
        0x3fd8fffffffffffffffe,
        0x3fd8ffffffffffffffff,
        0x3fd98000000000000000,
        0x3fd98000000000000001,
        0x3fd98000000000000002,
        0x3fd98000000000000003,
        0x3fd9800000000001ffff,
        0x3fd98000000000020000,
        0x3fd98000000000020001,
        0x3fd9800000007fffffff,
        0x3fd98000000080000000,
        0x3fd98000000080000001,
        0x3fd980007fffffffffff,
        0x3fd98000800000000000,
        0x3fd99b03e5dbff2ded4c,
        0x3fd99fecfabc8814a418,
        0x3fd99fffffffffffffff,
        0x3fd9a000000000000000,
        0x3fd9a000000000000001,
        0x3fd9b05bc8d566323978,
        0x3fd9d6555b0f9219fcae,
        0x3fd9ead62f5e34c4de47,
        0x3fd9fffffffffffffffe,
        0x3fd9ffffffffffffffff,
        0x3fda8000000000000000,
        0x3fda8000000000000001,
        0x3fda8000000000000002,
        0x3fda8000000000000003,
        0x3fda800000000001ffff,
        0x3fda8000000000020000,
        0x3fda8000000000020001,
        0x3fda800000007fffffff,
        0x3fda8000000080000000,
        0x3fda8000000080000001,
        0x3fda80007fffffffffff,
        0x3fda8000800000000000,
        0x3fda8000800000000001,
        0x3fda9fffffffffffffff,
        0x3fdaa000000000000000,
        0x3fdaa000000000000001,
        0x3fdaa271a1bd5b9ec360,
        0x3fdab95a6f27b8403d1f,
        0x3fdac8246a27ab12cfee,
        0x3fdad7517c5a797b5c03,
        0x3fdaea87a97d4a9fed51,
        0x3fdaee370ccb25ac65ab,
        0x3fdafffffffffffffffe,
        0x3fdaffffffffffffffff,
        0x3fdb8000000000000000,
        0x3fdb8000000000000001,
        0x3fdb8000000000000002,
        0x3fdb8000000000000003,
        0x3fdb800000000001ffff,
        0x3fdb8000000000020000,
        0x3fdb8000000000020001,
        0x3fdb800000007fffffff,
        0x3fdb8000000080000000,
        0x3fdb8000000080000001,
        0x3fdb80007fffffffffff,
        0x3fdb8000800000000000,
        0x3fdb8000800000000001,
        0x3fdb9fffffffffffffff,
        0x3fdba000000000000000,
        0x3fdba000000000000001,
        0x3fdbae0968183de35c1c,
        0x3fdbcaad3b7ac5814532,
        0x3fdbd91392e1179fee72,
        0x3fdbe24e287d3ccd56b2,
        0x3fdbe8cfa1f9eb04fc0c,
        0x3fdbfffffffffffffffe,
        0x3fdbffffffffffffffff,
        0x3fdc8000000000000000,
        0x3fdc8000000000000001,
        0x3fdc8000000000000002,
        0x3fdc8000000000000003,
        0x3fdc800000000001ffff,
        0x3fdc8000000000020000,
        0x3fdc8000000000020001,
        0x3fdc800000007fffffff,
        0x3fdc8000000080000000,
        0x3fdc8000000080000001,
        0x3fdc80007fffffffffff,
        0x3fdc8000800000000000,
        0x3fdc8000800000000001,
        0x3fdc9fffffffffffffff,
        0x3fdca000000000000000,
        0x3fdca000000000000001,
        0x3fdca9340c6801efefcb,
        0x3fdce8d3ad1a116ea771,
        0x3fdceccbf2beebc3443c,
        0x3fdced622f4805cd94c6,
        0x3fdcf26152d192b74602,
        0x3fdcfffffffffffffffe,
        0x3fdcffffffffffffffff,
        0x3fdd8000000000000000,
        0x3fdd8000000000000001,
        0x3fdd8000000000000002,
        0x3fdd8000000000000003,
        0x3fdd800000000001ffff,
        0x3fdd8000000000020000,
        0x3fdd8000000000020001,
        0x3fdd800000007fffffff,
        0x3fdd8000000080000000,
        0x3fdd8000000080000001,
        0x3fdd80007fffffffffff,
        0x3fdd8000800000000000,
        0x3fdd8000800000000001,
        0x3fdd88489a0c6210bfdf,
        0x3fdd97455c88347a435d,
        0x3fdd9818ccd86e0e1704,
        0x3fdd9fffffffffffffff,
        0x3fdda000000000000000,
        0x3fdda000000000000001,
        0x3fdda200000000000000,
        0x3fddc642bb33eb30e418,
        0x3fddd21c90ed93906876,
        0x3fddf7fccecbb750bcc2,
        0x3fddfffffffffffffffe,
        0x3fddffffffffffffffff,
        0x3fde8000000000000000,
        0x3fde8000000000000001,
        0x3fde8000000000000002,
        0x3fde8000000000000003,
        0x3fde800000000001ffff,
        0x3fde8000000000020000,
        0x3fde8000000000020001,
        0x3fde800000007fffffff,
        0x3fde8000000080000000,
        0x3fde8000000080000001,
        0x3fde80007fffffffffff,
        0x3fde8000800000000000,
        0x3fde8000800000000001,
        0x3fde88b60f8cbed8c3f8,
        0x3fde9fffffffffffffff,
        0x3fdea000000000000000,
        0x3fdea000000000000001,
        0x3fdea923dd343ac121d3,
        0x3fded7258ee81b84b329,
        0x3fded7ee6f6752626576,
        0x3fdee31165c7df75e4bd,
        0x3fdefffffffffffffffe,
        0x3fdeffffffffffffffff,
        0x3fdf8000000000000000,
        0x3fdf8000000000000001,
        0x3fdf8000000000000002,
        0x3fdf8000000000000003,
        0x3fdf800000000001ffff,
        0x3fdf8000000000020000,
        0x3fdf8000000000020001,
        0x3fdf800000007fffffff,
        0x3fdf8000000080000000,
        0x3fdf8000000080000001,
        0x3fdf80007fffffffffff,
        0x3fdf8000800000000000,
        0x3fdf8000800000000001,
        0x3fdf9fffffffffffffff,
        0x3fdfa000000000000000,
        0x3fdfa000000000000001,
        0x3fdfaefa11219045590c,
        0x3fdfc9c36aa56411a888,
        0x3fdfe4e3f2c3d49b69bf,
        0x3fdff4ade4ecf93f88c3,
        0x3fdffffffffffffffffe,
        0x3fdfffffffffffffffff,
        0x3fe08000000000000000,
        0x3fe08000000000000001,
        0x3fe08000000000000002,
        0x3fe08000000000000003,
        0x3fe0800000000001ffff,
        0x3fe08000000000020000,
        0x3fe08000000000020001,
        0x3fe0800000007fffffff,
        0x3fe08000000080000000,
        0x3fe08000000080000001,
        0x3fe080007fffffffffff,
        0x3fe08000800000000000,
        0x3fe08000800000000001,
        0x3fe0817b1a6effdcc5ad,
        0x3fe098843f28e439d14a,
        0x3fe09fffffffffffffff,
        0x3fe0a000000000000000,
        0x3fe0a000000000000001,
        0x3fe0a347fa6bab1e782c,
        0x3fe0b82e5b15a9ddfca7,
        0x3fe0fffffffffffffffe,
        0x3fe0ffffffffffffffff,
        0x3fe18000000000000001,
        0x3fe18000000000000002,
        0x3fe18000000000000003,
        0x3fe1800000000001ffff,
        0x3fe18000000000020000,
        0x3fe18000000000020001,
        0x3fe1800000007fffffff,
        0x3fe18000000080000000,
        0x3fe18000000080000001,
        0x3fe180007fffffffffff,
        0x3fe18000800000000000,
        0x3fe18000800000000001,
        0x3fe18b0d91eb3dccf332,
        0x3fe1938afed29c4bd8ad,
        0x3fe19fffffffffffffff,
        0x3fe1a000000000000000,
        0x3fe1a000000000000001,
        0x3fe1bf19c04c44718b27,
        0x3fe1d9f46e41caeaca85,
        0x3fe1f151373caa4c6752,
        0x3fe1fffffffffffffffe,
        0x3fe1ffffffffffffffff,
        0x3fe28000000000000000,
        0x3fe28000000000000001,
        0x3fe28000000000000002,
        0x3fe28000000000000003,
        0x3fe2800000000001ffff,
        0x3fe28000000000020000,
        0x3fe28000000000020001,
        0x3fe2800000007fffffff,
        0x3fe28000000080000000,
        0x3fe28000000080000001,
        0x3fe280007fffffffffff,
        0x3fe28000800000000000,
        0x3fe28000800000000001,
        0x3fe28a93c8dd366806ab,
        0x3fe28c7de1ecc4c4c834,
        0x3fe29fffffffffffffff,
        0x3fe2a000000000000000,
        0x3fe2a000000000000001,
        0x3fe2ad66fdb344f77ba2,
        0x3fe2c2fafe436b8efa58,
        0x3fe2d53e29a3d86701f4,
        0x3fe2e329423a7cd8e8d3,
        0x3fe2e72d860ed35ddb62,
        0x3fe2fcaa1388c82e70b4,
        0x3fe2fffffffffffffffe,
        0x3fe2ffffffffffffffff,
        0x3fe38000000000000000,
        0x3fe38000000000000001,
        0x3fe38000000000000002,
        0x3fe38000000000000003,
        0x3fe3800000000001ffff,
        0x3fe38000000000020000,
        0x3fe38000000000020001,
        0x3fe3800000007fffffff,
        0x3fe38000000080000000,
        0x3fe38000000080000001,
        0x3fe380007fffffffffff,
        0x3fe38000800000000000,
        0x3fe38000800000000001,
        0x3fe38536a1bd011dc7fc,
        0x3fe38c17894bc1d16f17,
        0x3fe39fffffffffffffff,
        0x3fe3a000000000000000,
        0x3fe3a000000000000001,
        0x3fe3b81c09347b4b48de,
        0x3fe3d23edb2d3eb1eb0d,
        0x3fe3dd1999995f0c2a6f,
        0x3fe3e8e5f8e2325d198e,
        0x3fe3fffffffffffffffe,
        0x3fe3ffffffffffffffff,
        0x3fe48000000000000000,
        0x3fe48000000000000001,
        0x3fe48000000000000002,
        0x3fe48000000000000003,
        0x3fe4800000000001ffff,
        0x3fe48000000000020000,
        0x3fe48000000000020001,
        0x3fe4800000007fffffff,
        0x3fe48000000080000000,
        0x3fe48000000080000001,
        0x3fe480007fffffffffff,
        0x3fe48000800000000000,
        0x3fe48000800000000001,
        0x3fe481d320039a24c696,
        0x3fe487980b2f5f42087f,
        0x3fe490b14b6635bfb50a,
        0x3fe49fffffffffffffff,
        0x3fe4a000000000000000,
        0x3fe4a000000000000001,
        0x3fe4a46c959c5cd399cb,
        0x3fe4d8dd5fc1598758f8,
        0x3fe4db347c0f6eb55b09,
        0x3fe4fffffffffffffffe,
        0x3fe4ffffffffffffffff,
        0x3fe58000000000000000,
        0x3fe58000000000000001,
        0x3fe58000000000000002,
        0x3fe58000000000000003,
        0x3fe5800000000001ffff,
        0x3fe58000000000020000,
        0x3fe58000000000020001,
        0x3fe5800000007fffffff,
        0x3fe58000000080000000,
        0x3fe58000000080000001,
        0x3fe580007fffffffffff,
        0x3fe58000800000000000,
        0x3fe58000800000000001,
        0x3fe59f5393fa47b2435a,
        0x3fe59fffffffffffffff,
        0x3fe5a000000000000000,
        0x3fe5a000000000000001,
        0x3fe5baa3097e04716d67,
        0x3fe5d42edd3916a5de96,
        0x3fe5e02eccc36d7fd234,
        0x3fe5ea2d731784ce9aac,
        0x3fe5fffffffffffffffe,
        0x3fe5ffffffffffffffff,
        0x3fe68000000000000000,
        0x3fe68000000000000001,
        0x3fe68000000000000002,
        0x3fe68000000000000003,
        0x3fe6800000000001ffff,
        0x3fe68000000000020000,
        0x3fe68000000000020001,
        0x3fe6800000007fffffff,
        0x3fe68000000080000000,
        0x3fe68000000080000001,
        0x3fe680007fffffffffff,
        0x3fe68000800000000000,
        0x3fe68000800000000001,
        0x3fe69b503bbcc94c4fcc,
        0x3fe69d79360eb5fc1394,
        0x3fe69fffffffffffffff,
        0x3fe6a000000000000000,
        0x3fe6a000000000000001,
        0x3fe6ac771b1d9ff9814d,
        0x3fe6da3e63147c1f642d,
        0x3fe6f3be5442f593b44d,
        0x3fe6f4532080f557723c,
        0x3fe6fffffffffffffffe,
        0x3fe6ffffffffffffffff,
        0x3fe78000000000000000,
        0x3fe78000000000000001,
        0x3fe78000000000000002,
        0x3fe78000000000000003,
        0x3fe7800000000001ffff,
        0x3fe78000000000020000,
        0x3fe78000000000020001,
        0x3fe7800000007fffffff,
        0x3fe78000000080000000,
        0x3fe78000000080000001,
        0x3fe780007fffffffffff,
        0x3fe78000800000000000,
        0x3fe78000800000000001,
        0x3fe7800859c4b5cf8d7b,
        0x3fe78881a0b72a960aeb,
        0x3fe79fffffffffffffff,
        0x3fe7a000000000000000,
        0x3fe7a000000000000001,
        0x3fe7a0415937d458e0db,
        0x3fe7ab718d71114b50b0,
        0x3fe7c18bef05dea05b0b,
        0x3fe7fb05c6380ac97147,
        0x3fe7fffffffffffffffe,
        0x3fe7ffffffffffffffff,
        0x3fe88000000000000000,
        0x3fe88000000000000001,
        0x3fe88000000000000002,
        0x3fe88000000000000003,
        0x3fe8800000000001ffff,
        0x3fe88000000000020000,
        0x3fe88000000000020001,
        0x3fe8800000007fffffff,
        0x3fe88000000080000000,
        0x3fe88000000080000001,
        0x3fe880007fffffffffff,
        0x3fe88000800000000000,
        0x3fe88000800000000001,
        0x3fe89fffffffffffffff,
        0x3fe8a000000000000000,
        0x3fe8a000000000000001,
        0x3fe8a63e560e73b0d07a,
        0x3fe8c503d45cc4e9959b,
        0x3fe8c56babea4c1c9d52,
        0x3fe8dd8ad2a320965b49,
        0x3fe8defd7a6043ebe318,
        0x3fe8fffffffffffffffe,
        0x3fe8ffffffffffffffff,
        0x3fe98000000000000000,
        0x3fe98000000000000001,
        0x3fe98000000000000002,
        0x3fe98000000000000003,
        0x3fe9800000000001ffff,
        0x3fe98000000000020000,
        0x3fe98000000000020001,
        0x3fe9800000007fffffff,
        0x3fe98000000080000000,
        0x3fe98000000080000001,
        0x3fe980007fffffffffff,
        0x3fe98000800000000000,
        0x3fe98000800000000001,
        0x3fe987dbde1df7347565,
        0x3fe98ef2227d9b9526c7,
        0x3fe99fffffffffffffff,
        0x3fe9a000000000000000,
        0x3fe9a000000000000001,
        0x3fe9a2a0f98c33ce83cb,
        0x3fe9c3ec22d503e9aa32,
        0x3fe9fffffffffffffffe,
        0x3fe9ffffffffffffffff,
        0x3fea8000000000000000,
        0x3fea8000000000000001,
        0x3fea8000000000000002,
        0x3fea8000000000000003,
        0x3fea800000000001ffff,
        0x3fea8000000000020000,
        0x3fea8000000000020001,
        0x3fea800000007fffffff,
        0x3fea8000000080000000,
        0x3fea8000000080000001,
        0x3fea80007fffffffffff,
        0x3fea8000800000000000,
        0x3fea8000800000000001,
        0x3fea8eeeee9e712511ef,
        0x3fea9fffffffffffffff,
        0x3feaa000000000000000,
        0x3feaa000000000000001,
        0x3feadaca7d5067c21ffe,
        0x3feaddc817e71e0fe41d,
        0x3feaf0a917ab8ea221b4,
        0x3feaffa1087ebbf9aa32,
        0x3feafffffffffffffffe,
        0x3feaffffffffffffffff,
        0x3feb8000000000000000,
        0x3feb8000000000000001,
        0x3feb8000000000000002,
        0x3feb8000000000000003,
        0x3feb800000000001ffff,
        0x3feb8000000000020000,
        0x3feb8000000000020001,
        0x3feb800000007fffffff,
        0x3feb8000000080000000,
        0x3feb8000000080000001,
        0x3feb80007fffffffffff,
        0x3feb8000800000000000,
        0x3feb8000800000000001,
        0x3feb8ce714391efc67f1,
        0x3feb9b81c4a86694c2e6,
        0x3feb9fffffffffffffff,
        0x3feba000000000000000,
        0x3feba000000000000001,
        0x3febb8d204334a3c7c8a,
        0x3febbefd6da089254920,
        0x3febd5266e6a69aa224c,
        0x3febdb3ab42ce050952d,
        0x3febfffffffffffffffe,
        0x3febffffffffffffffff,
        0x3fec8000000000000000,
        0x3fec8000000000000001,
        0x3fec8000000000000002,
        0x3fec8000000000000003,
        0x3fec800000000001ffff,
        0x3fec8000000000020000,
        0x3fec8000000000020001,
        0x3fec800000007fffffff,
        0x3fec8000000080000000,
        0x3fec8000000080000001,
        0x3fec80007fffffffffff,
        0x3fec8000800000000000,
        0x3fec8000800000000001,
        0x3fec91def8e2f38a1c74,
        0x3fec9fffffffffffffff,
        0x3feca000000000000000,
        0x3feca000000000000001,
        0x3feca24d9a6106b2c740,
        0x3fecda2cfad70b5afce9,
        0x3feceb4309ceb4918b44,
        0x3fecfffffffffffffffe,
        0x3fecffffffffffffffff,
        0x3fed8000000000000000,
        0x3fed8000000000000001,
        0x3fed8000000000000002,
        0x3fed8000000000000003,
        0x3fed800000000001ffff,
        0x3fed8000000000020000,
        0x3fed8000000000020001,
        0x3fed800000007fffffff,
        0x3fed8000000080000000,
        0x3fed8000000080000001,
        0x3fed80007fffffffffff,
        0x3fed8000800000000000,
        0x3fed8000800000000001,
        0x3fed80eb770f5f4ec22b,
        0x3fed9fffffffffffffff,
        0x3feda000000000000000,
        0x3feda000000000000001,
        0x3fedac5b5f5cda132189,
        0x3fedd33fbf94bbe933d6,
        0x3fedd922087874785837,
        0x3fede15aadde087e3294,
        0x3fedfa42ba3bef36861f,
        0x3fedfffffffffffffffe,
        0x3fedffffffffffffffff,
        0x3fee8000000000000000,
        0x3fee8000000000000002,
        0x3fee8000000000000003,
        0x3fee800000000001ffff,
        0x3fee8000000000020000,
        0x3fee8000000000020001,
        0x3fee800000007fffffff,
        0x3fee8000000080000000,
        0x3fee8000000080000001,
        0x3fee80007fffffffffff,
        0x3fee8000800000000000,
        0x3fee8000800000000001,
        0x3fee9fffffffffffffff,
        0x3feea000000000000000,
        0x3feea000000000000001,
        0x3feead445e740e2eab27,
        0x3feeb69ea4d791a921a9,
        0x3feecc1be9f6e697b7c9,
        0x3feefc0d730379d352ca,
        0x3feefffffffffffffffe,
        0x3feeffffffffffffffff,
        0x3fef8000000000000000,
        0x3fef8000000000000001,
        0x3fef9300a8bbb50d560d,
        0x3fef9d64477ac5d3f062,
        0x3fefb8a9ded47c112838,
        0x3fefb8a9ded47c112839,
        0x3fefb8a9ded47c11283a,
        0x3fefb8a9ded47c11283b,
        0x3fefb8a9ded47c11283c,
        0x3fefb8a9ded47c11283d,
        0x3fefb8a9ded47c11283e,
        0x3fefb8a9ded47c11283f,
        0x3fefb8a9ded47c112840,
        0x3fefb8a9ded47c112841,
        0x3fefb8a9ded47c112842,
        0x3fefb8a9ded47c112843,
        0x3fefb8a9ded47c112844,
        0x3fefb8a9e2547c11283e,
        0x3fefcd3a310f27d0022c,
        0x3fefcda9a075eb7c0ff1,
        0x3fefe649e64fba778155,
        0x3feffd236b4f10b65901,
        0x3fefff2d0e88ed42177f,
        0x3fefffffffffffffffff,
        0x3ff08000000000000000,
        0x3ff08000000000000001,
        0x3ff08a16a15e31c6d2b2,
        0x3ff09ec51245cfbee60a,
        0x3ff0b8a982801725722e,
        0x3ff0b8a982801725722f,
        0x3ff0b8a9828017257230,
        0x3ff0b8a9828017257232,
        0x3ff0b8a9828017257233,
        0x3ff0b8a9828017257235,
        0x3ff0b8a9828017257236,
        0x3ff0b8a9828017257237,
        0x3ff0b8a9828017257238,
        0x3ff0b8a9828017257239,
        0x3ff0b8a982801725723a,
        0x3ff0de42c7784cee9fa5,
        0x3ff0f7b8ce6d2147e58e,
        0x3ff0feaf0892a7b83e1c,
        0x3ff0fff7ba613aed88df,
        0x3ff0fffffffffffffffe,
        0x3ff0ffffffffffffffff,
        0x3ff18000000000000000,
        0x3ff18000000000000001,
        0x3ff180b957f7dd2166fc,
        0x3ff194defcbb319b20bd,
        0x3ff1962e4237e6dda29f,
        0x3ff1b8a8c9d8be9ae98e,
        0x3ff1b8a8c9d8be9ae990,
        0x3ff1b8a8c9d8be9ae991,
        0x3ff1b8a8c9d8be9ae992,
        0x3ff1b8a8c9d8be9ae993,
        0x3ff1b8a8c9d8be9ae994,
        0x3ff1b8a8c9d8be9ae995,
        0x3ff1b8a8c9d8be9ae996,
        0x3ff1b8a8c9d8be9ae997,
        0x3ff1b8a8c9d8be9ae999,
        0x3ff1b8a8c9d8be9ae99a,
        0x3ff1bc1ef1a58c871e27,
        0x3ff1eb92be5f4a5140bf,
        0x3ff1f3693f07c1eac5e5,
        0x3ff1f63bcbe01e521523,
        0x3ff1ffc64ef4ed72f315,
        0x3ff1fffffffffffffffe,
        0x3ff1ffffffffffffffff,
        0x3ff28000000000000000,
        0x3ff28000000000000001,
        0x3ff280229588a6e38836,
        0x3ff28256f96b74dc0b65,
        0x3ff28ef5a6e87be22b8d,
        0x3ff2905dc6124fd0af9e,
        0x3ff29084b77848ec0a0a,
        0x3ff2afa5b3a41804841a,
        0x3ff2b8a7588fd29b1ba4,
        0x3ff2b8a7588fd29b1ba5,
        0x3ff2b8a7588fd29b1ba6,
        0x3ff2b8a7588fd29b1ba7,
        0x3ff2b8a7588fd29b1ba8,
        0x3ff2b8a7588fd29b1ba9,
        0x3ff2b8a7588fd29b1baa,
        0x3ff2b8a7588fd29b1bab,
        0x3ff2b8a7588fd29b1bac,
        0x3ff2b8a7588fd29b1bad,
        0x3ff2b8a7588fd29b1bae,
        0x3ff2b8a7588fd29b1baf,
        0x3ff2b8a7588fd29b1bb0,
        0x3ff2beddd5f1a8c14f87,
        0x3ff2c56b451e08c5145a,
        0x3ff2dbc0b0b8346df51e,
        0x3ff2e6d1c05fd8647837,
        0x3ff2f26164d350fdbe48,
        0x3ff2f418d87ccd7939d5,
        0x3ff2f6dce78f25aec976,
        0x3ff2fffffffffffffffe,
        0x3ff2ffffffffffffffff,
        0x3ff38000000000000000,
        0x3ff38000000000000001,
        0x3ff38d02f1b81b35d5f5,
        0x3ff39d403d974c910441,
        0x3ff3b748b1ae30cfda10,
        0x3ff3b8a476150dfe446b,
        0x3ff3b8a476150dfe446d,
        0x3ff3b8a476150dfe446e,
        0x3ff3b8a476150dfe446f,
        0x3ff3b8a476150dfe4470,
        0x3ff3b8a476150dfe4471,
        0x3ff3b8a476150dfe4472,
        0x3ff3b8a476150dfe4473,
        0x3ff3b8a476150dfe4474,
        0x3ff3b8a476150dfe4475,
        0x3ff3b8a476150dfe4476,
        0x3ff3b8a476150dfe4477,
        0x3ff3b97924fed08f17aa,
        0x3ff3c42f15ca55bf56f4,
        0x3ff3d27c8f7abb4c5497,
        0x3ff3da9a1e1b1a2530a4,
        0x3ff3e636d26a8caeca2e,
        0x3ff3e6cea9033da4fed6,
        0x3ff3fffffffffffffffe,
        0x3ff3ffffffffffffffff,
        0x3ff48000000000000000,
        0x3ff48000000000000001,
        0x3ff4864bf213399aa687,
        0x3ff4930869d5f03a7f00,
        0x3ff49a8d6d7285178369,
        0x3ff4a7233dd64381864d,
        0x3ff4a9e0b041ff165e65,
        0x3ff4b89eb17bcabe1852,
        0x3ff4b89eb17bcabe1853,
        0x3ff4b89eb17bcabe1854,
        0x3ff4b89eb17bcabe1855,
        0x3ff4b89eb17bcabe1856,
        0x3ff4b89eb17bcabe1857,
        0x3ff4b89eb17bcabe1858,
        0x3ff4b89eb17bcabe1859,
        0x3ff4b89eb17bcabe185a,
        0x3ff4b89eb17bcabe185b,
        0x3ff4b89eb17bcabe185c,
        0x3ff4b89eb17bcabe185d,
        0x3ff4b89eb17bcabe185e,
        0x3ff4b8da1ed6f50316f5,
        0x3ff4da458cf23b9f168c,
        0x3ff4f253209bc0d73666,
        0x3ff4ff8da28794627e59,
        0x3ff4fffffffffffffffe,
        0x3ff4ffffffffffffffff,
        0x3ff58000000000000000,
        0x3ff58000000000000001,
        0x3ff58c181973269e71fd,
        0x3ff59b7b4731e814f8ce,
        0x3ff5aa1a619177db52c4,
        0x3ff5b89329ba1fa2a0f7,
        0x3ff5b89329ba1fa2a0f8,
        0x3ff5b89329ba1fa2a0f9,
        0x3ff5b89329ba1fa2a0fa,
        0x3ff5b89329ba1fa2a0fb,
        0x3ff5b89329ba1fa2a0fc,
        0x3ff5b89329ba1fa2a0fd,
        0x3ff5b89329ba1fa2a0fe,
        0x3ff5b89329ba1fa2a0ff,
        0x3ff5b89329ba1fa2a100,
        0x3ff5b89329ba1fa2a102,
        0x3ff5b89329ba1fa2a103,
        0x3ff5c013db2a1d78121c,
        0x3ff5cede5807a679d086,
        0x3ff5e3e47083780f0f18,
        0x3ff5e4de0333d8a6f7b9,
        0x3ff5e9efea6d438bd34d,
        0x3ff5fffffffffffffffe,
        0x3ff5ffffffffffffffff,
        0x3ff68000000000000000,
        0x3ff68000000000000001,
        0x3ff68709eac7819d8725,
        0x3ff694bee19bf619ab6f,
        0x3ff6b87c1ff853ab262c,
        0x3ff6b87c1ff853ab262d,
        0x3ff6b87c1ff853ab262e,
        0x3ff6b87c1ff853ab262f,
        0x3ff6b87c1ff853ab2630,
        0x3ff6b87c1ff853ab2631,
        0x3ff6b87c1ff853ab2632,
        0x3ff6b87c1ff853ab2633,
        0x3ff6b87c1ff853ab2634,
        0x3ff6b87c1ff853ab2635,
        0x3ff6b87c1ff853ab2636,
        0x3ff6b87c1ff853ab2637,
        0x3ff6b87c1ff853ab2638,
        0x3ff6b87c204453ab2632,
        0x3ff6bef4c9c39f600863,
        0x3ff6c04088756f4369a8,
        0x3ff6c1240cae19fc9347,
        0x3ff6c259a9c71cd07c28,
        0x3ff6c5d23c5e040701c3,
        0x3ff6cb5996e75d8c3e41,
        0x3ff6ff097ee3745a4ebc,
        0x3ff6fffffffffffffffe,
        0x3ff6ffffffffffffffff,
        0x3ff78000000000000000,
        0x3ff78000000000000001,
        0x3ff781bed0ec5707a611,
        0x3ff783e9afba94693c08,
        0x3ff7864bdbb7178cbb5a,
        0x3ff7a2ac910aef055c57,
        0x3ff7aa1a7977487e2813,
        0x3ff7b08bf7eb62f575f6,
        0x3ff7b84e236bd563ba51,
        0x3ff7b84e236bd563ba52,
        0x3ff7b84e236bd563ba54,
        0x3ff7b84e236bd563ba55,
        0x3ff7b84e236bd563ba56,
        0x3ff7b84e236bd563ba58,
        0x3ff7b84e236bd563ba59,
        0x3ff7b84e236bd563ba5a,
        0x3ff7b84e236bd563ba5b,
        0x3ff7b84e236bd563ba5d,
        0x3ff7bf84b14f5426de19,
        0x3ff7ca373e8d54d8513d,
        0x3ff7fffffffffffffffe,
        0x3ff7ffffffffffffffff,
        0x3ff88000000000000000,
        0x3ff88000000000000001,
        0x3ff88246974b60404d53,
        0x3ff8842378ca922023af,
        0x3ff88a4619cf7f9ca6b8,
        0x3ff895d004e4bc48883d,
        0x3ff897631485a2c9a94d,
        0x3ff89fff3c88842f1ef5,
        0x3ff8afa7498012c3108b,
        0x3ff8b7f285b778428bf6,
        0x3ff8b7f285b778428bf7,
        0x3ff8b7f285b778428bf9,
        0x3ff8b7f285b778428bfa,
        0x3ff8b7f285b778428bfb,
        0x3ff8b7f285b778428bfc,
        0x3ff8b7f285b778428bfd,
        0x3ff8b7f285b778428bfe,
        0x3ff8b7f285b778428bff,
        0x3ff8b7f285b778428c00,
        0x3ff8b7f285b778428c01,
        0x3ff8b7f285b778428c02,
        0x3ff8b83833360744b023,
        0x3ff8b8ab2f483859b16f,
        0x3ff8bc4674bf290a2e3e,
        0x3ff8d582b83864bdf7b2,
        0x3ff8e8f42b1a0c77c1f8,
        0x3ff8ebeb72bb998540e3,
        0x3ff8fffffffffffffffe,
        0x3ff8ffffffffffffffff,
        0x3ff98000000000000000,
        0x3ff98000000000000001,
        0x3ff980fb5c7fb386a292,
        0x3ff9848519873c05c9e1,
        0x3ff98a10335abdeffda8,
        0x3ff98b10a03d64a56432,
        0x3ff9a2f4bfdfbba4e6fe,
        0x3ff9b3dbc69c9be4ea64,
        0x3ff9b73cb42e16914c4e,
        0x3ff9b73cb42e16914c50,
        0x3ff9b73cb42e16914c51,
        0x3ff9b73cb42e16914c52,
        0x3ff9b73cb42e16914c53,
        0x3ff9b73cb42e16914c54,
        0x3ff9b73cb42e16914c55,
        0x3ff9b73cb42e16914c56,
        0x3ff9b73cb42e16914c57,
        0x3ff9b73cb42e16914c58,
        0x3ff9b73cb42e16914c59,
        0x3ff9b73cb42e16914c5a,
        0x3ff9b7f55cfd0f4fe73d,
        0x3ff9bbece97dca7a0e56,
        0x3ff9bd29559b5055506c,
        0x3ff9bdba528bcda5d800,
        0x3ff9ce25986b557aa3e4,
        0x3ff9d15cf4864a5dae76,
        0x3ff9d7fd7c003eea5c00,
        0x3ff9df903788e6f4960b,
        0x3ff9eea6e2e0d84aea58,
        0x3ff9fffffffffffffffe,
        0x3ff9ffffffffffffffff,
        0x3ffa8000000000000000,
        0x3ffa8000000000000001,
        0x3ffa86bd3ad2d10b7ccd,
        0x3ffa89035fc1c761ccc3,
        0x3ffa8b2359b07e04c7d7,
        0x3ffa8d27ce1adc712c6f,
        0x3ffa901d83a12f7b6d3d,
        0x3ffa9db153b54320cfbc,
        0x3ffab5d69bac77ec3984,
        0x3ffab5d69bac77ec3985,
        0x3ffab5d69bac77ec3986,
        0x3ffab5d69bac77ec3987,
        0x3ffab5d69bac77ec3988,
        0x3ffab5d69bac77ec3989,
        0x3ffab5d69bac77ec398a,
        0x3ffab5d69bac77ec398b,
        0x3ffab5d69bac77ec398c,
        0x3ffab5d69bac77ec398d,
        0x3ffab5d69bac77ec398e,
        0x3ffab5d69bac77ec398f,
        0x3ffab5d69bac77ec3990,
        0x3ffab68f4305e7bed4a5,
        0x3ffaba86b3c99d927be9,
        0x3ffabbf7896575489c06,
        0x3ffac49d2cdd58b131c3,
        0x3fface51a909dcb4ad5d,
        0x3ffad177627d75c1c7f6,
        0x3ffada2e3fb56acb5ef9,
        0x3ffaefcbbefe06417249,
        0x3ffafb22412b6b3e9f55,
        0x3ffafc7c74d7facb19b9,
        0x3ffafffffffffffffffe,
        0x3ffaffffffffffffffff,
        0x3ffb8000000000000000,
        0x3ffb8000000000000001,
        0x3ffb88c6058236e230ec,
        0x3ffb9721a9c08f6f3603,
        0x3ffb9f80364649175d52,
        0x3ffbaae6335782856c05,
        0x3ffbac50c9c5d032e58e,
        0x3ffbb06b330c323ea972,
        0x3ffbb31fb7d64898b3e0,
        0x3ffbb31fb7d64898b3e1,
        0x3ffbb31fb7d64898b3e2,
        0x3ffbb31fb7d64898b3e3,
        0x3ffbb31fb7d64898b3e4,
        0x3ffbb31fb7d64898b3e5,
        0x3ffbb31fb7d64898b3e6,
        0x3ffbb31fb7d64898b3e7,
        0x3ffbb31fb7d64898b3e8,
        0x3ffbb31fb7d64898b3e9,
        0x3ffbb31fb7d64898b3ea,
        0x3ffbb31fb7d64898b3eb,
        0x3ffbb31fb7d64898b3ec,
        0x3ffbc3264e4d1c329cfb,
        0x3ffbc47405acb5d409d0,
        0x3ffbca6347f115d390cf,
        0x3ffbcb8f45f2af368197,
        0x3ffbce4a6c02741d59dc,
        0x3ffbd1bb053e0f04e969,
        0x3ffbd48cb6edb08c80dd,
        0x3ffbddff4dbf18e49d89,
        0x3ffbe28e4c77b40229e6,
        0x3ffbe4e7b1a091b39b13,
        0x3ffbebbb986921d7a84c,
        0x3ffbefa14e5ebeee5563,
        0x3ffbf36dbb2235be3d09,
        0x3ffbf7af94b1040e9c59,
        0x3ffbfffffffffffffffe,
        0x3ffbffffffffffffffff,
        0x3ffc8000000000000001,
        0x3ffc8cdf090c380a5986,
        0x3ffc906c52cadf7654ba,
        0x3ffca3c2071960457ecd,
        0x3ffca526761b76a7d57e,
        0x3ffcae00d1cfdeb43cf7,
        0x3ffcae00d1cfdeb43cf8,
        0x3ffcae00d1cfdeb43cf9,
        0x3ffcae00d1cfdeb43cfa,
        0x3ffcae00d1cfdeb43cfb,
        0x3ffcae00d1cfdeb43cfc,
        0x3ffcae00d1cfdeb43cfd,
        0x3ffcae00d1cfdeb43cfe,
        0x3ffcae00d1cfdeb43cff,
        0x3ffcae00d1cfdeb43d00,
        0x3ffcae00d1cfdeb43d01,
        0x3ffcae00d1cfdeb43d02,
        0x3ffcae00d1cfdeb43d03,
        0x3ffcb041abee81d613b5,
        0x3ffcb0bcb38f0943d19b,
        0x3ffcb14a9f248a8b5b0f,
        0x3ffcb30c8755b80cecf0,
        0x3ffcb3f16cc2b5540197,
        0x3ffcb9b9ae9a962e7edb,
        0x3ffcbb41ea084185977a,
        0x3ffcc54a7fe08ab14633,
        0x3ffcdc462c86f791dcd5,
        0x3ffce13de304a5adf622,
        0x3ffcf50733df405af756,
        0x3ffcf682e1129c53e49c,
        0x3ffcfe0fbf5013514df1,
        0x3ffcfffffffffffffffe,
        0x3ffcffffffffffffffff,
        0x3ffd8000000000000001,
        0x3ffd862d9d6f4d659a6f,
        0x3ffd9813125ddd9d0db9,
        0x3ffda4bbcb114ea636c9,
        0x3ffda4d3c25e68dc57ec,
        0x3ffda4d3c25e68dc57ed,
        0x3ffda4d3c25e68dc57ee,
        0x3ffda4d3c25e68dc57ef,
        0x3ffda4d3c25e68dc57f0,
        0x3ffda4d3c25e68dc57f1,
        0x3ffda4d3c25e68dc57f2,
        0x3ffda4d3c25e68dc57f4,
        0x3ffda4d3c25e68dc57f5,
        0x3ffda4d3c25e68dc57f6,
        0x3ffda4d3c25e68dc57f7,
        0x3ffda4d3c25e68dc57f8,
        0x3ffda53011b816c1b6ff,
        0x3ffda7b7dd948983d720,
        0x3ffdad748f1ac3f3fb3c,
        0x3ffdae8c5444274aed2d,
        0x3ffdb053182e73d15666,
        0x3ffdb91b0c4e43064b12,
        0x3ffdbb945b2071da984f,
        0x3ffdbd222d8bde077282,
        0x3ffdbe02f0fdad9a03ea,
        0x3ffdc1208dcce17cebb1,
        0x3ffdc14e2a01f19bf383,
        0x3ffdc2bf2241e84349d0,
        0x3ffdc54ced0644492d8a,
        0x3ffdd621cf8ba643a2de,
        0x3ffdd8fd4886fe015f6e,
        0x3ffddc69f534e0b456b5,
        0x3ffde0d81bc1899bfd03,
        0x3ffde890377428cf755d,
        0x3ffdf270e967c49131dd,
        0x3ffdff906e6036c230e4,
        0x3ffdfffffffffffffffe,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in grs_corpus_missing:
        if (angle,0x03ff) not in present:
            add('EXC',f'F2XM1-GRS-corpus-{angle:020X}', ['d9 f0'],[angle],cw=0x03ff,
                note='raw PC3/RC0 complete numerical-study corpus; no software or mathematical answer embedded')
            present.add((angle,0x03ff))
    # Standalone residuals paired with the existing440 original inputs.
    paired_residuals = [
        0x3fad8000000000000000,
        0x3fb08000000000000000,
        0x3fb09000000000000000,
        0x3fb18800000000000000,
        0x3fb1a000000000000000,
        0x3fb1c000000000000000,
        0x3fb1c800000000000000,
        0x3fb28400000000000000,
        0x3fb2a000000000000000,
        0x3fb2a400000000000000,
        0x3fb2c000000000000000,
        0x3fb2c400000000000000,
        0x3fb2d000000000000000,
        0x3fb2e000000000000000,
        0x3fb38000000000000000,
        0x3fb39000000000000000,
        0x3fb3a800000000000000,
        0x3fb3b000000000000000,
        0x3fb3d000000000000000,
        0x3fb3e800000000000000,
        0x3fb48000000000000000,
        0x3fb49400000000000000,
        0x3fb4a800000000000000,
        0x3fb4b000000000000000,
        0x3fb4b400000000000000,
        0x3fb4e800000000000000,
        0x3fb58000000000000000,
        0x3fb59400000000000000,
        0x3fb59800000000000000,
        0x3fb5a000000000000000,
        0x3fb5b400000000000000,
        0x3fb5d800000000000000,
        0x3fb68c00000000000000,
        0x3fb69000000000000000,
        0x3fb6ac00000000000000,
        0x3fb6cc00000000000000,
        0x3fb6d000000000000000,
        0x3fb78800000000000000,
        0x3fb79000000000000000,
        0x3fb7a800000000000000,
        0x3fb7c800000000000000,
        0x3fb7e800000000000000,
        0x3fb88000000000000000,
        0x3fb88800000000000000,
        0x3fb89000000000000000,
        0x3fb89400000000000000,
        0x3fb8b400000000000000,
        0x3fb8c800000000000000,
        0x3fb98000000000000000,
        0x3fb98400000000000000,
        0x3fb98800000000000000,
        0x3fb9a400000000000000,
        0x3fb9c000000000000000,
        0x3fb9c400000000000000,
        0x3fb9c800000000000000,
        0x3fba8400000000000000,
        0x3fbaa000000000000000,
        0x3fbaa400000000000000,
        0x3fbac000000000000000,
        0x3fbac400000000000000,
        0x3fbae000000000000000,
        0x3fbb8000000000000000,
        0x3fbb9000000000000000,
        0x3fbba000000000000000,
        0x3fbbb000000000000000,
        0x3fbbe000000000000000,
        0x3fbc9000000000000000,
        0x3fbcb000000000000000,
        0x3fbcc000000000000000,
        0x3fbcd000000000000000,
        0x3fbce000000000000000,
        0x3fbd8800000000000000,
        0x3fbda000000000000000,
        0x3fbda800000000000000,
        0x3fbdc800000000000000,
        0x3fbde000000000000000,
        0x3fbdf000000000000000,
        0x3fbe9000000000000000,
        0x3fbeb000000000000000,
        0x3fbeb800000000000000,
        0x3fbed000000000000000,
        0x3fbef800000000000000,
        0x3fbf9c00000000000000,
        0x3fbfa800000000000000,
        0x3fbfbc00000000000000,
        0x3fbfe800000000000000,
        0x3fc09400000000000000,
        0x3fc0b400000000000000,
        0x3fd9e000000000080000,
        0x3fda9000000017a00000,
        0x3fdadfffffff95a00000,
        0x3fdaefffffff16d00000,
        0x3fdaf000000000900000,
        0x3fdbc7fffffffd220000,
        0x3fdbf0000000b5e80000,
        0x3fdbf7fffffe10000000,
        0x3fdc8800000040800000,
        0x3fdc8bffffffeb5c0000,
        0x3fdc8c000000223c0000,
        0x3fdc93ffffffee400000,
        0x3fdca000000009e00000,
        0x3fdca3fffffffd740000,
        0x3fdcabfffffff6410000,
        0x3fdcbfffffff2c910000,
        0x3fdccbffffffacc80000,
        0x3fdcd000000003300000,
        0x3fdcd400000000700000,
        0x3fdcd7fffffff5780000,
        0x3fdce3ffffff25f80000,
        0x3fdce3ffffffffc10000,
        0x3fdce400000004c80000,
        0x3fdce40000000dc10000,
        0x3fdce7fffffff5c10000,
        0x3fdcefffffffe0b00000,
        0x3fdcf40000000a300000,
        0x3fdcf800000025240000,
        0x3fdcffffffffff910000,
        0x3fdd8000000002da0000,
        0x3fdd83ffffffe3000000,
        0x3fdd8bffffffceba0000,
        0x3fdd8dfffffffd6e0000,
        0x3fdd9200000007208000,
        0x3fdd9800000000400000,
        0x3fdda000000010200000,
        0x3fdda1ffffffef088000,
        0x3fdda1fffffff2da0000,
        0x3fddaa0000001f340000,
        0x3fddae000000333a0000,
        0x3fddb400000000dc0000,
        0x3fddb9ffffffff5e0000,
        0x3fddc400000006b20000,
        0x3fddc7fffffff15a0000,
        0x3fddc7fffffffce00000,
        0x3fddcbffffffde7c0000,
        0x3fddcfffffffff1a0000,
        0x3fddd3fffffff6288000,
        0x3fddd3fffffffe088000,
        0x3fddd9ffffffccac8000,
        0x3fdddc00000000c00000,
        0x3fdddffffffffef20000,
        0x3fdde3fffffff5ec8000,
        0x3fdde3fffffffe340000,
        0x3fdde5fffffffff80000,
        0x3fddec00000007008000,
        0x3fddf000000001fa0000,
        0x3fddf000000060800000,
        0x3fddf000000074200000,
        0x3fddf5ffffffa3888000,
        0x3fddf7ffffffee720000,
        0x3fddfa000000161c8000,
        0x3fe7e22268b739ea17a0,
        0x3fe99db8a7f85ebd97a8,
        0x3feaedb56ca913fa7500,
        0x3febab141a5146978192,
        0x3febd4aee9c290d33960,
        0x3febd9e9031d72450200,
        0x3febdb5a465e74763ed8,
        0x3febdd89f3337b0d24a8,
        0x3febe33accee5365bada,
        0x3febece25f34b6e205ca,
        0x3fec8249691cff799b18,
        0x3fec8642bd660658afc1,
        0x3fec8642bd660658b001,
        0x3fec8642bd660658b041,
        0x3fec8642bd660658b0c1,
        0x3fec97ef9a2d9641a365,
        0x3fec9eb95086d5f75c18,
        0x3feca08ab795398a66a4,
        0x3feca08ab795398a86a4,
        0x3feca08ab795398aa6a4,
        0x3feca08ab795398ae6a4,
        0x3feca1f7651cf2b92501,
        0x3feca48291d55df6cf71,
        0x3feca7fe0d0b7b573d99,
        0x3fecb02e00593ab5d239,
        0x3fecc3fabf005ee0b258,
        0x3fecd18126113d15d1cd,
        0x3fed86b76ea4718ab90e,
        0x3fed8709c92fdd94b876,
        0x3fed8709c92fdd94b8b6,
        0x3fed8709c92fdd94b8f6,
        0x3fed8709c92fdd94b976,
        0x3fed8edc2b82d96b46be,
        0x3fed965d6eedbe1ce1ec,
        0x3fed99f00d8bcb86e5a4,
        0x3fed99f00d8bcb8725a4,
        0x3fed99f00d8bcb8765a4,
        0x3fed99f00d8bcb87e5a4,
        0x3feda144be8090636eae,
        0x3feda3d638837a54d3a0,
        0x3feda3d638837a54f3a0,
        0x3feda3d638837a5513a0,
        0x3feda3d638837a5533a0,
        0x3feda3d638837a5553a0,
        0x3feda3d638837a5573a0,
        0x3feda5fc3c607041d93c,
        0x3feda60aab1f3fc9b418,
        0x3feda8eebcaa4e7e1154,
        0x3fedab55be77b23652f8,
        0x3fedaccb7a00484b35d8,
        0x3fedaf171864cbc8e238,
        0x3fedb0ba456a9a5877fc,
        0x3fedb128b17578129226,
        0x3fedb4a63e14740f0bfc,
        0x3fedb6801decf999645c,
        0x3fedbaf0942bc469f75c,
        0x3fedbbe010bd573bc8de,
        0x3fedc0be3d7c7aa7165e,
        0x3fedc6cfac3ac4c67b94,
        0x3fedc95fd79e44b92412,
        0x3fedca5b577abaa35b7e,
        0x3fedd800d65e9520f20e,
        0x3fede4818292f174b550,
        0x3fededad0ab305689454,
        0x3fedf688a5240b2e17f2,
        0x3fedf7f3a2e2bb3b4d14,
        0x3fedffc3e4f74b6a8300,
        0x3fedffc3e4f74b6b0300,
        0x3fedffc3e4f74b6b8300,
        0x3fedffc3e4f74b6c0300,
        0x3fedffc3e4f74b6c8300,
        0x3fedffc3e4f74b6d0300,
        0x3fedffc3e4f74b6d8300,
        0x3fee81b71d700eea3d3d,
        0x3fee850a2a40a2a6df34,
        0x3fee86f898d40facf1cd,
        0x3fee8897c94a31f0e247,
        0x3fee8897c94a31f0e287,
        0x3fee8897c94a31f0e2c7,
        0x3fee8897c94a31f0e347,
        0x3fee88f318f5294a6186,
        0x3fee8a08b4eb97c295ab,
        0x3fee8c3ce9cf851ee623,
        0x3fee8d065f68e261de82,
        0x3fee8dce70acab49d901,
        0x3fee8eac425707ddaf80,
        0x3fee8eac425707ddaf82,
        0x3fee8eac425707ddaf84,
        0x3fee8eac425707ddaf88,
        0x3fee966513e0d724b5c6,
        0x3fee9e7e24a962fca056,
        0x3fee9e7e24a962fca256,
        0x3fee9e7e24a962fca456,
        0x3fee9e7e24a962fca856,
        0x3feea28db871ef23b367,
        0x3feeacd1dbc89e99a29b,
        0x3feeb1c26c342d0326ca,
        0x3feeb3637c85c00ae47d,
        0x3feeb706c7cfcef8fa4c,
        0x3feeb8faba378994610c,
        0x3feebf6790953f9ab21f,
        0x3feebfb60881c2b2989d,
        0x3feec041c4dd250b46be,
        0x3feec7986b387e9dfb89,
        0x3feec965f391130662d1,
        0x3feec965f391130662d9,
        0x3feec965f391130662e1,
        0x3feec965f391130662f1,
        0x3feecb8f4c1b813ee641,
        0x3feecc3ec8e3629f8afa,
        0x3feecf2ac457f9e2b193,
        0x3feecfd197fedfea5a7c,
        0x3feed3164689e59db5b0,
        0x3feed471f4cf514c19dc,
        0x3feed651286eed68d7a0,
        0x3feed651286eed68d8a0,
        0x3feed651286eed68d9a0,
        0x3feed651286eed68dba0,
        0x3feed83b03ef6f46cf3a,
        0x3feeddb2adfe8e22c682,
        0x3feede8f301adaeca9f3,
        0x3feee11b23d236b8dbb3,
        0x3feee59ff395601ceebe,
        0x3feee59ff395601d6ebe,
        0x3feee59ff395601deebe,
        0x3feee6f81d7d7b75305b,
        0x3feee80a292a6c835321,
        0x3feeeab79263f5c2c077,
        0x3feeeed58a4860c71931,
        0x3feef6a14146686e2cd9,
        0x3feef6a14146686e2ed9,
        0x3feef6a14146686e30d9,
        0x3feef6a14146686e32d9,
        0x3feef6a14146686e34d9,
        0x3feef6a14146686e36d9,
        0x3feef95134e46b3b6d02,
        0x3feef97e2d7adbd70595,
        0x3feef97e2d7adbd70995,
        0x3feef97e2d7adbd70d95,
        0x3feef97e2d7adbd71195,
        0x3feef97e2d7adbd71595,
        0x3feef97e2d7adbd71995,
        0x3feef97e2d7adbd71d95,
        0x3feefa3ddddacf4151d3,
        0x3feefa6d23dee6999704,
        0x3feefc3d2fb42889cd6a,
        0x3fef805972fa6a5289f6,
        0x3fef814b1d58d06ae6fa,
        0x3fef81df7f93bb326e5c,
        0x3fef82ad0b585a761677,
        0x3fef84e045b7236ca3d6,
        0x3fef862b882a11042f32,
        0x3fef881c1899a3587c1c,
        0x3fef881c1899a358801c,
        0x3fef881c1899a358841c,
        0x3fef881c1899a358881c,
        0x3fef881c1899a3588c1c,
        0x3fef881c1899a358901c,
        0x3fef8885e996cb8aff3f,
        0x3fef8b5afd1e04484d00,
        0x3fef8ba4b575e087787f,
        0x3fef8bb36ba8a29a9bcb,
        0x3fef8bb36ba8a29a9c0b,
        0x3fef8bb36ba8a29a9c4b,
        0x3fef8bb36ba8a29a9ccb,
        0x3fef8bbbb70ae13009ad,
        0x3fef8c0b0c25212597d1,
        0x3fef8d461d95f45d6aaf,
        0x3fef8e9c6fc247902d57,
        0x3fef8eacfaffd1b51b95,
        0x3fef8eacfaffd1b51b97,
        0x3fef8eacfaffd1b51b99,
        0x3fef8eacfaffd1b51b9d,
        0x3fef8eb63dd364507d45,
        0x3fef8f10cf88b566ae65,
        0x3fef8f2f979f8c8a2797,
        0x3fef8f2f979f8c8a6797,
        0x3fef8f2f979f8c8aa797,
        0x3fef8f2f979f8c8ae797,
        0x3fef8f2f979f8c8b2797,
        0x3fef8f2f979f8c8b6797,
        0x3fef8f2f979f8c8ba797,
        0x3fef90c9b864c62e9892,
        0x3fef90c9b864c62eb892,
        0x3fef90c9b864c62ed892,
        0x3fef90c9b864c62f1892,
        0x3fef90d88380ffe8645c,
        0x3fef91925adf463ab789,
        0x3fef923e546ec04c5f79,
        0x3fef927cea92a0ba5c79,
        0x3fef998e6896a5a2f7f9,
        0x3fef9998fbafffd9c1c3,
        0x3fef9a136640c367a3ce,
        0x3fef9acebb0169f47058,
        0x3fef9ad7f99b19dcfa20,
        0x3fef9eaf856db84d5708,
        0x3fef9f25c94a719df720,
        0x3fef9ff943868bdb37d4,
        0x3fefa05b73a9370b616c,
        0x3fefa28fb574574bbbc2,
        0x3fefa2b04b2cd35d10b7,
        0x3fefa35bf9f554af41be,
        0x3fefa418c7f20c2cbe5f,
        0x3fefa544a9a8b53e29a6,
        0x3fefa5673578571a12ef,
        0x3fefa6fc9a6bde9254c4,
        0x3fefa85cc8840527a564,
        0x3fefa891e4c61fecf30e,
        0x3fefa8a2864ee2c6d4b7,
        0x3fefa93366855d91e841,
        0x3fefa94d2d217ba2f45d,
        0x3fefa94d2d217ba2f4dd,
        0x3fefa94d2d217ba2f55d,
        0x3fefa94d2d217ba2f5dd,
        0x3fefa94d2d217ba2f65d,
        0x3fefa94d2d217ba2f6dd,
        0x3fefab7a1b2617e4f7c2,
        0x3fefab7a1b2617e4f9c2,
        0x3fefab7a1b2617e4fbc2,
        0x3fefab7a1b2617e4ffc2,
        0x3fefabc3fe1a5a27f51d,
        0x3fefac6ec5e9e08591a2,
        0x3fefae077b609423decf,
        0x3fefaea0f4f2630543d0,
        0x3fefaf28e18340ac4f31,
        0x3fefb16ca36e9bf42218,
        0x3fefb1ed0a14fc099d44,
        0x3fefb2426d960107fef2,
        0x3fefb49134ca28f4c5c8,
        0x3fefb49b6c31e8e122cb,
        0x3fefb49b6c31e8e12acb,
        0x3fefb49b6c31e8e132cb,
        0x3fefb49b6c31e8e142cb,
        0x3fefb4d20e0777605b75,
        0x3fefb4d20e0777605bb5,
        0x3fefb4d20e0777605bf5,
        0x3fefb4d20e0777605c35,
        0x3fefb4d20e0777605c75,
        0x3fefb4d20e0777605cb5,
        0x3fefb4d20e0777605cf5,
        0x3fefb58951251088882c,
        0x3fefb58951251088982c,
        0x3fefb58951251088a82c,
        0x3fefb58951251088b82c,
        0x3fefb58951251088c82c,
        0x3fefb58951251088d82c,
        0x3fefb58951251088e82c,
        0x3fefb6d5b2b45cbfa4c9,
        0x3fefb7b3fe723e3e32ed,
        0x3fefb7b3fe723e3e330d,
        0x3fefb7b3fe723e3e332d,
        0x3fefb7b3fe723e3e334d,
        0x3fefb7b3fe723e3e336d,
        0x3fefb7b3fe723e3e338d,
        0x3fefb86c919aa643b667,
        0x3fefb86c919aa643b677,
        0x3fefb86c919aa643b687,
        0x3fefb86c919aa643b697,
        0x3fefb86c919aa643b6a7,
        0x3fefb86c919aa643b6b7,
        0x3fefb89ab946f0112a2a,
        0x3fefb89ab946f0112a32,
        0x3fefb89ab946f0112a3a,
        0x3fefb89ab946f0112a42,
        0x3fefb89ab946f0112a4a,
        0x3fefb89ab946f0112a52,
        0x3fefb89ab946f0112a5a,
        0x3fefb8a6438e500f9993,
        0x3fefb8a6438e500f9997,
        0x3fefb8a6438e500f999b,
        0x3fefb8a6438e500f999f,
        0x3fefb8a6438e500f99a3,
        0x3fefb8a6438e500f99a7,
        0x3fefb8a6438e500f99ab,
        0x3fefb8a9262bb239bc1e,
        0x3fefb8a9262bb239bc20,
        0x3fefb8a9262bb239bc22,
        0x3fefb8a9262bb239bc24,
        0x3fefb8a9262bb239bc26,
        0x3fefb8a9262bb239bc28,
    ]
    present={(c.stack[0],c.cw) for c in out if c.code==['d9 f0'] and len(c.stack)==1}
    for angle in paired_residuals:
        for pc in [0,2,3]:
            for rc in range(4):
                cw=0xff|(pc<<8)|(rc<<10)
                if (angle,cw) not in present:
                    add('EXC',f'F2XM1-paired-residual-{angle:020X}-pc{pc}-rc{rc}', ['d9 f0'],[angle],cw=cw,
                        note='raw standalone model residual paired with general input; internal seed equivalence and native controls not assumed')
                    present.add((angle,cw))
    # New group appended after all prior groups: retain previous case IDs.
    # Original bounded control observations; no BUSY-pin or abort-edge oracle.
    # IEM never clears while any exception is unmasked. BX retains guard_delay
    # across snapshots; four guarded calls keep the body within 32 bytes.
    def control_snapshots(instruction, action):
        return ([instruction, 'bb', '@guard_delay', 'ff d3'] +
                memop(0xdd, 7, 'mem_out', 0) + memop(0xd9, 7, 'mem_out', 2) +
                ['ff d3', action, 'ff d3'] +
                memop(0xdd, 7, 'mem_out', 4) + memop(0xd9, 7, 'mem_out', 6) + ['ff d3'])
    for fault, flag, stack in [('zero-divide', 2, [ONE, ZERO]), ('invalid', 0, [ZERO, ZERO])]:
        for state, cw in [('pending-IEM1', 0x3ff ^ (1 << flag)),
                          ('masked-IEM1', 0x3ff), ('masked-IEM0', 0x37f)]:
            for action, opcode in [('FNDISI', 'db e1'), ('NOP', '90 90'),
                                   ('FNCLEX', 'db e2'), ('FNINIT', 'db e3')]:
                add('IEM', f'{fault}-{state}-{action}', control_snapshots('d8 f1', opcode), stack,
                    capture=10, cw=cw,
                    note='SW/CW before at0/2, after at4/6, guard at8; no WAIT; raw B/IR do not establish physical BUSY or FNINIT abort edge')
    for iem, cw in [(0, 0x37f), (1, 0x3ff)]:
        for action, opcode in [('FNDISI', 'db e1'), ('FNENI', 'db e0'), ('NOP', '90 90')]:
            add('IEM', f'quiet-IEM{iem}-{action}', control_snapshots('90 90', opcode), capture=10, cw=cw,
                note='fully masked idle control; SW/CW before at0/2, after at4/6, guard at8; no pin/timing oracle')
    # Observe a full save after remasking a pending environment. Keep this new
    # group last so all preceding module/global IDs remain stable.
    for flag in range(6):
        env=((0x3ff^(1<<flag)).to_bytes(2,'little')+
             ((flag<<11)|(1<<flag)).to_bytes(2,'little')+b'\xff\xff'+bytes(8))
        code=(memop(0xd9,4)+['bb','@guard_delay','ff d3']+
              memop(0xd9,5,'mem_in',14)+['ff d3']+
              memop(0xdd,6,'mem_out')+['ff d3'])
        add('RMS',f'FNSAVE-remasked-pending-flag{flag}',code,
            memory=env+b'\xff\x03',capture=96,
            note='FLDENV flags/unmasked IEM1 then FLDCW masks all then FNSAVE; raw94-byte image plus guard; no WAIT or native IR/BUSY assumption')
    # Fully masked context completion through CPU WAIT, with the same raw PIT
    # collector used by TIM. New final group preserves every preceding ID.
    # No predicted cycles, BUSY edge or physical clock is embedded.
    context_env=(0x3ff).to_bytes(2,'little')+bytes(2)+bytes(2)+bytes(8)
    context_full=context_env+b''.join(raw(v) for v in ANCHORS)
    for sample in range(16):
        for name,esc,group,mem,stack,capture in [
            ('FLDENV',0xd9,4,context_env,[],0),
            ('FRSTOR',0xdd,4,context_full,[],0),
            ('FNSTENV',0xd9,6,b'',[ONE,TWO],16),
            ('FNSAVE',0xdd,6,b'',[ONE,TWO],96)]:
            add('CWT',f'{name}-quiet-WAIT-sample{sample}',memop(esc,group,'mem_in' if group==4 else 'mem_out'),
                stack,memory=mem,capture=capture,timing=True,
                note='fully masked context then collector CPU WAIT; raw PIT latch pair only, no native cycles/frequency/BUSY edge assumed')
    # CU word completion measurements use only masked, quiet inputs. The
    # collector supplies WAIT and records raw PIT samples, not target clocks.
    for sample in range(16):
        add('UWT',f'FLDCW-quiet-WAIT-sample{sample}',memop(0xd9,5),
            memory=b'\xff\x0f',timing=True,
            note='fully masked CW input then collector WAIT; raw PIT pair and later environment, no minimum BUSY pulse or native cycles assumed')
        for name,esc in [('FNSTCW',0xd9),('FNSTSW',0xdd)]:
            add('UWT',f'{name}-quiet-WAIT-sample{sample}',memop(esc,7,'mem_out'),[ONE,TWO],
                capture=4,timing=True,
                note='quiet masked CU word store then collector WAIT; raw2-byte value plus guard/PIT, no native B/reserved-bit or timing answer embedded')
    # Raw FNSTENV/IR observations: no WAIT or FNENI in a pending window.
    # Keep all three delays bounded; their length is not completion evidence.
    for flag in range(6):
        for state,loaded_cw in [('masked-IEM0',0x37f),('masked-IEM1',0x3ff),
                                ('pending-IEM1',0x3ff^(1<<flag))]:
            env=(loaded_cw.to_bytes(2,'little')+((flag<<11)|(1<<flag)).to_bytes(2,'little')+
                 b'\xff\xff'+bytes.fromhex('4523451378560040'))
            code=(memop(0xd9,4)+['bb','@guard_delay','ff d3']+
                  memop(0xdd,7,'mem_out',0)+memop(0xd9,6,'mem_out',2)+['ff d3']+
                  memop(0xdd,7,'mem_out',16)+memop(0xd9,7,'mem_out',18)+['ff d3'])
            add('EIR',f'FNSTENV-{state}-flag{flag}',code,memory=env,capture=22,
                note='raw SW before0, environment2..15, SW/CW after16/18, guard20; no WAIT, no pending FNENI; bounded delay is not native completion, IR/B/IRQ/latency answer unspecified')
    # Restore observations preserve all previous IDs. Incoming headers have
    # B/IR clear; original reaction to their flags/masks is recorded raw.
    # Pending cases keep IEM=1 and contain neither WAIT nor FNENI.
    for full in [False,True]:
        for flag_index,flags in enumerate([1,2,4,8,16,32,63]):
            for state,loaded_cw in [('masked-IEM0',0x37f),('masked-IEM1',0x3ff),
                                    ('pending-IEM1',0x3ff^flags)]:
                env=(loaded_cw.to_bytes(2,'little')+(((flag_index&7)<<11)|0x0200|flags).to_bytes(2,'little')+
                     b'\x1b\x1b'+bytes.fromhex('4523451378560040'))
                code=(memop(0xdd if full else 0xd9,4)+['bb','@guard_delay','ff d3']+
                      memop(0xdd,7,'mem_out',0)+memop(0xd9,7,'mem_out',2)+['ff d3'])
                add('RST',f'{"FRSTOR" if full else "FLDENV"}-{state}-flags{flags:02X}',code,
                    memory=env+(b''.join(raw(v) for v in ANCHORS) if full else b''),capture=6,
                    note='raw SW/CW after restore0/2 and guard4;19-byte bounded body, no WAIT/FNENI, all pending headers IEM1; no native IR/B/pin or latency answer embedded')
    # Exact PC64 unnormal/true-zero add/sub observations; retain prior IDs.
    for leading in [1,32,63]:
        for exponent in [leading+1,16383]:
            for sign in range(2):
                for zero_sign in range(2):
                    x=(sign<<79)|(exponent<<64)|(((1<<64)-1)>>leading)
                    z=zero_sign<<79
                    for reverse in range(2):
                        for label,code in [('FADD','d8 c1'),('FSUB','d8 e1')]:
                            for rc in range(4):
                                add('UZR',f'unnormal-zero-lz{leading}-exp{exponent}-s{sign}-z{zero_sign}-rev{reverse}-{label}-rc{rc}',
                                    [code],[z,x] if reverse else [x,z],cw=0x3ff|(rc<<10),
                                    note='S-70/S-71 PC64 exact unnormal/true-zero observation; value within normal mathematical range, raw encoding/flags retained; no native timing or expected chip answer')
    # Bounded S-26/S-27 nonzero unnormal with infinity/true-zero observations.
    for leading in [1,32,63]:
        for exponent in [1,16383]:
            for signs in range(4):
                x=((signs&1)<<79)|(exponent<<64)|(((1<<64)-1)>>leading)
                for reverse in range(2):
                    for infinity in range(2):
                        y=((signs>>1)<<79)|(VALUES['infinity'] if infinity else 0)
                        for op,code in enumerate(['d8 c1','d8 e1','d8 c9','d8 f1']):
                            for affine in range(2):
                                for masks in [63,58]:
                                    pc=[0,2,3][(leading+op+reverse+affine)%3]
                                    rc=(leading+signs+op+affine)%4
                                    add('UZS',f'unnormal-special-lz{leading}-exp{exponent}-s{signs}-rev{reverse}-inf{infinity}-op{op}-ic{affine}-m{masks}',
                                        [code],[y,x] if reverse else [x,y],cw=0xc0|masks|(pc<<8)|(rc<<10)|(affine<<12),
                                        note='nonzero unnormal with infinity or true zero; masked or I/Z unmasked with IEM1, bounded no-WAIT capture/recovery; raw result/flags, no expected chip answer or original timing')
    # D/Z accumulation remains unqualified: observe the real memory-source
    # combination, not a stand-alone FLD followed by a register divide.
    for esc,bits in [(0xd8,32),(0xdc,64)]:
        for source_sign in range(2):
            for zero_sign in range(2):
                for masks in [63,61,59,57]:
                    source=(source_sign<<(bits-1))|1
                    add('UZD',f'memory-D-Z-b{bits}-s{source_sign}-z{zero_sign}-m{masks}',memop(esc,7),
                        [zero_sign<<79],memory=source.to_bytes(bits//8,'little'),cw=0x1380|masks,
                        note='memory denormal dividend / true-zero ST0 via FDIVR; D/Z flags unqualified, IEM1 bounded no-WAIT capture/recovery, raw original observation only')
    # Exact reduced-PC copies plus one-low-bit neighbours. New final group
    # preserves all previous IDs and collects raw original answers only.
    for leading in [1,23,24,52,53,63]:
        for exponent in [leading+1,16383]:
            for pc in [0,2]:
                quantum=1<<(64-{0:24,2:53}[pc])
                coarse=((((1<<(64-leading))-1)//quantum)*quantum or (1<<(63-leading)))
                for neighbor in range(2):
                    for sign in range(2):
                        x=(sign<<79)|(exponent<<64)|(coarse+neighbor)
                        for reverse in range(2):
                            for label,opcode in [('FADD','d8 c1'),('FSUB','d8 e1')]:
                                for rc in range(4):
                                    z=(rc>>1)<<79
                                    add('UZP',f'exact-PC-lz{leading}-exp{exponent}-pc{pc}-n{neighbor}-s{sign}-rev{reverse}-{label}-rc{rc}',
                                        [opcode],[z,x] if reverse else [x,z],cw=0xff|(pc<<8)|(rc<<10),
                                        note='PC24/53 unnormal plus/minus true zero, coarse fraction and one-low-bit neighbour; fully masked raw payload/flags capture. Inexact and too-few-significance rows observational only; no native numerical/timing answer')
    # Bounded EMPTY FSCALE and excluded priority boundaries, raw answers only.
    for pair,(ta,tb) in enumerate([(3,0),(0,3),(3,3),(3,2),(2,3),(3,1),(1,3)]):
        for top in range(8):
            for pc in [0,2,3]:
                for rc in range(4):
                    for masks in [63,62]:
                        cw=0xc0|masks|(pc<<8)|(rc<<10)
                        tags=0
                        for slot in range(8):tags|=(ta if slot==top else tb if slot==(top+1)%8 else 0)<<(slot*2)
                        env=(cw.to_bytes(2,'little')+((top<<11)|0x4500).to_bytes(2,'little')+tags.to_bytes(2,'little')+bytes.fromhex('4523451378560040'))
                        payload=bytearray(b''.join(raw(v) for v in ANCHORS))
                        if ta==2 or tb==2:
                            special={0:1,2:(0x7fff<<64)|(3<<62)|0x123,3:(0x7fff<<64)|(1<<63)}[pc]
                            offset=0 if ta==2 else 10;payload[offset:offset+10]=raw(special)
                        add('SKE',f'FSCALE-empty-pair{pair}-top{top}-pc{pc}-rc{rc}-m{masks}',memop(0xdd,4)+['9b','d9 fd'],
                            memory=env+bytes(payload),cw=cw,
                            note='FRSTOR known raw payloads then FSCALE, IEM1 WAIT after quiet FRSTOR only, no WAIT after FSCALE; ZERO priority and SPECIAL/EMPTY D/I boundaries retained raw. No original numerical, flag, BUSY or timing answer embedded')
    # Raw context input reuse, every expected numerical field discarded.
    from nan_c2_observations import observations
    for group,name,context,opcode in observations():
        add(group,name,memop(0xdd,4)+['9b',opcode],memory=context,cw=int.from_bytes(context[:2],'little'),
            note='original raw observation only: known FRSTOR context then FSCALE or FPREM, IEM1 WAIT after quiet FRSTOR only, no WAIT after numeric op, bounded recovery. No numerical, C2, flags, BUSY or timing answer embedded; includes excluded ties/D boundaries')
    from scale_infinity_reference import observations as infinity_observations
    for name,context in infinity_observations():
        add('IFX',name,memop(0xdd,4)+['9b','d9 fd'],memory=context,cw=int.from_bytes(context[:2],'little'),
            note='raw original FSCALE infinity/NaN/zero/excluded-D/pseudo observation; IEM1, full known FRSTOR input, WAIT after quiet FRSTOR only, no WAIT after FSCALE, bounded recovery. No expected result, flags or native clocks embedded')
    from remainder_partial_observations import observations as partial_observations
    for name,context,steps in partial_observations():
        # LOOP branches back to WAIT before each FPREM; all six exceptions masked.
        add('RMP',name,memop(0xdd,4)+['b9'+steps.to_bytes(2,'little').hex(),'9b','d9 f8','e2 fb'],
            memory=context,cw=int.from_bytes(context[:2],'little'),
            note='raw original FPREM observation only: known quiet FRSTOR then bounded CX iterations, WAIT before every numeric issue, all masks and IEM set. No result, C2, flags or native clocks embedded; includes tiny PC/RC questions')
    from remainder_denormal_observations import observations as denormal_observations
    for name,context in denormal_observations():
        add('RDN',name,memop(0xdd,4)+['9b','d9 f8'],memory=context,cw=int.from_bytes(context[:2],'little'),
            note='raw paired canonical denormal and equivalent unnormal FPREM observation; quiet full FRSTOR, IEM1, WAIT before issue only, bounded recovery. D/U masks, PC/RC and original payload/flags are questions, no expected numerical or native timing answer embedded')
    from unnormal_dominant_observations import observations as dominant_observations
    for group,name,context,opcode in dominant_observations():
        add(group,name,memop(0xdd,4)+['9b',opcode],memory=context,cw=int.from_bytes(context[:2],'little'),
            note='raw original observation: dominant unnormal add/sub exact and excluded neighbours, or unnormal product normalization/pseudo-zero questions. Quiet full FRSTOR and setup WAIT; no expected payload/flags/CC or native timing answer embedded')
    # Preserve the preceding IDs. This final group adds only questions
    # prompted by the measured software, with no expected values in DOS.
    existing={(tuple(c.code),tuple(c.stack),c.cw) for c in out if not c.timing}
    pc_modes=[(pc,rc,0xff|(pc<<8)|(rc<<10)) for pc in (0,2,3) for rc in range(4)]
    centers=(0x3FBF8000000000000000,0x3FC08000000000000000,
             0x3FF0B8A9828017257234,0x3FF1B8A8C9D8BE9AE994,
             0x3FF5B89329BA1FA2A0FE,0x3FF7B84E236BD563BA57,
             0x3FFDA4D3C25E68DC57F2)
    for index,center in enumerate(centers):
        for delta in range(-2,3):
            angle=center+delta
            if not angle&(1<<63):
                continue
            for pc,rc,cw in pc_modes:
                key=(('d9 f0',),(angle,),cw)
                if key not in existing:
                    add('F2C',f'F2XM1-center{index}-delta{delta}-pc{pc}-rc{rc}',
                        list(key[0]),key[1],cw=cw,
                        note='Raw original F2XM1 reduction/quotient at PC and RC boundaries; no expected encoding or flags')
    for k in (-16382,-128,-65,-64,-63,-62,-33,-17,-16):
        for pair,(x,y) in enumerate(((ONE,ext(Fraction(2)**k)),
                                     (ONE+1,ext(Fraction(3,2)*Fraction(2)**k)),
                                     (ext(Fraction(3,2)),ext(Fraction(2)**k)+1))):
            for pc,rc,cw in pc_modes:
                add('TBI',f'FPATAN-exp{k}-pair{pair}-pc{pc}-rc{rc}', ['d9 f3'],[x,y],cw=cw,
                    note='Raw original partial arctangent around divide/polynomial boundary; normal positive inputs; no expected payload or flags')
            if k in (-65,-64,-63):
                add('TBI',f'FPATAN-exp{k}-pair{pair}-P-unmasked',['d9 f3'],[x,y],cw=0x03df,
                    note='Precision unmasked and IEM set. Observe raw flags and pop with bounded no-WAIT capture')
    for e in (-30,-1,0,1,12):
        x=ext(Fraction(2)**e)
        for y in (0,1<<79,ext(Fraction(3,2)),ext(Fraction(-3,2))):
            for pc,rc,cw in pc_modes:
                add('TBI',f'FYL2X-x2exp{e}-y{y:020X}-pc{pc}-rc{rc}', ['d9 f1'],[x,y],cw=cw,
                    note='Raw original FYL2X at exact logarithm, signed zero or signed normal multiplier')
    bcd=(0x3FFFC0001061923DA61B,0x4000A00001E0A4A77F09,0x4000E0000280DB89FEB7,
         0x4002A80001B896EEDF1E,0x4002B80001E0A4A77F09,0x403ADE0B6B3A763FFFF7)
    for index,low in enumerate(bcd):
        for sign in (0,1):
            for delta in range(-1,3):
                for rc in range(4):
                    add('BCF',f'FBSTP-boundary{index}-sign{sign}-delta{delta}-rc{rc}',memop(0xdf,6,'mem_out'),
                        [(low+delta)|(sign<<79)],capture=10,cw=0x03ff|(rc<<10),
                        note='Raw original packed-BCD rounding threshold and potential invalid response; all masks, no expected bytes')
    # Additional native questions preserve every previous case ID.
    # These are only operand words measured during the modular sweep.
    bcd_halfwords=(
        0x4033CD530608F411DC00,
        0x40348EF340F60AD25A00,
        0x403580F8DFA7AE0CFD00,
        0x4036823995D0134B2280,
        0x403781AED11B543918C0,
        0x4038804EEE343E8D7820,
        0x4039816F027C906C0F10,
        0x403A80CC5B6459CE3818,
    )
    for index,center in enumerate(bcd_halfwords):
        for sign in (0,1):
            for delta in (-1,0,1):
                for rc in (0,2):
                    add('BCH',f'FBSTP-modular-midpoint{index}-sign{sign}-delta{delta}-rc{rc}',
                        memop(0xdf,6,'mem_out'),[(center+delta)|(sign<<79)],capture=10,
                        cw=0x03ff|(rc<<10),
                        note='Raw packed BCD near a large halfword, both signs, no embedded result')
    f2_minimum=0x0001b8aa3b295c17f0bc
    f2_samples=(VALUES['tiny-normal'],f2_minimum-2,f2_minimum-1,f2_minimum,
                f2_minimum+1,f2_minimum+2,(2<<64)-1)
    for index,x in enumerate(f2_samples):
        for pc,rc,cw in pc_modes:
            for clear in (0,0x10,0x20,0x30):
                add('F2U',f'F2XM1-minimum{index}-pc{pc}-rc{rc}-clear{clear:02x}',
                    ['d9 f0'],[x],cw=cw&~clear,
                    note='Raw minimum-exponent F2XM1; IEM set, bounded no-WAIT recovery, result and exception flags unpredicted')
    xp1_limit=(16381<<64)|((1<<65)-isqrt(1<<129)-1)
    for operation,opcode,arguments in (
        ('FYL2X','d9 f1',(VALUES['tiny-normal'],ONE-1,ONE,ONE+1,TWO,TWO+1)),
        ('FYL2XP1','d9 f9',(VALUES['tiny-normal'],ext(Fraction(-1,8)),ext(Fraction(1,8)),
                           xp1_limit-1,xp1_limit,xp1_limit|(1<<79))),
    ):
        for index,x in enumerate(arguments):
            for zero_sign in (0,1):
                for pc,rc,cw in pc_modes:
                    add('LGZ',f'{operation}-zero-multiplier{index}-sign{zero_sign}-pc{pc}-rc{rc}',
                        [opcode],[x,zero_sign<<79],cw=cw,
                        note='Raw logarithm with signed zero multiplier; all arithmetic masks, no embedded result')
    atan_cases=(
        (ONE,VALUES['tiny-normal']),
        (ONE+1,VALUES['tiny-normal']),
        (TWO,VALUES['tiny-normal']),
        (ext(Fraction(3,2)),VALUES['tiny-normal']+1),
        (((16383+65)<<64)|(1<<63),VALUES['tiny-normal']),
        (VALUES['maximum'],VALUES['tiny-normal']),
        (0x0DB29370597E3758B475,0x0D91EF03A055C68DBBD1),
        (0x0DB29A7CBCE8E1F46DC3,0x0D91F18027994268BD78),
        (ext(Fraction(3,2)),ext(Fraction(2)**(-33))),
    )
    for index,(x,y) in enumerate(atan_cases):
        for pc,rc,cw in pc_modes:
            for clear in ((0,0x10,0x20,0x30) if index<6 else (0,)):
                add('ATU',f'FPATAN-underflow-or-ratio{index}-pc{pc}-rc{rc}-clear{clear:02x}',
                    ['d9 f3'],[x,y],cw=cw&~clear,
                    note='Raw quotient split and FPATAN underflow observation; IEM set, bounded no-WAIT recovery, no result or flag oracle')
    below_one=ext(1-Fraction(1,1<<64))
    below_two=ext(2-Fraction(1,1<<63))
    log_inputs=(
        ('FYL2X','d9 f1',(below_one,ONE+1,ext(Fraction(3,4)),ext(Fraction(5,4)),ext(Fraction(3,2)),below_two)),
        ('FYL2XP1','d9 f9',tuple(ext(sign*value) for sign in (-1,1) for value in
                                (Fraction(2)**(-128),Fraction(2)**(-32),Fraction(1,16),Fraction(1,4)))),
    )
    multiplier=(ONE,ext(Fraction(-3,2)),ONE+1)
    for operation,opcode,arguments in log_inputs:
        for index,x in enumerate(arguments):
            for yindex,y in enumerate(multiplier):
                for pc,rc,cw in pc_modes:
                    add('LGN',f'{operation}-normal-multiplier{index}-{yindex}-pc{pc}-rc{rc}',
                        [opcode],[x,y],cw=cw,
                        note='Raw general logarithm and nonzero multiplier; all masks, no expected payload or flags')
    # Reduced-nearest F2XM1 witnesses are inputs only. Keep these groups at
    # the end so every earlier compiled case retains its ID.
    nearest_edges = (
        (0, (0x00018082E91B854E6CE8,0x00018082E91B854E6CEA,0x000180931A07ED4FF1A3,
             0x00018B40C9EC697F925A,0x00018EA75584C190D4C2,0x0001B8AA3A70B1DCC760)),
        (2, (0x0001805ADD65EA458CE5,0x00018241F5D77D240593,0x0001805ADD65EA458CE7,
             0x00019A6844559FCE012B,0x0001AC2B98FD6E98EF4D,0x0001B8AA3B295C17EAF7)),
    )
    for pc,centres in nearest_edges:
        for index,centre in enumerate(centres):
            for delta in (-1,0,1):
                for rc in (0,3):
                    for clear in (0,0x10,0x20):
                        cw=(0xff | (pc<<8) | (rc<<10)) & ~clear
                        add('F2N',f'F2XM1-reduced-nearest-pc{pc}-edge{index}-delta{delta}-rc{rc}-clear{clear:02x}',
                            ['d9 f0'],[centre+delta],cw=cw,
                            note='Raw midpoint, precision-cut or format-boundary input with masked IRQ and no result oracle')
    for pc,centres in nearest_edges:
        cw=0xff|(pc<<8)
        for index,centre in enumerate(centres):
            for delta in (-1,0,1):
                for incoming_c1 in (0,1):
                    saved_before=(cw.to_bytes(2,'little')+(0x3000|(incoming_c1<<9)).to_bytes(2,'little')
                                  +bytes.fromhex('FF0F')+bytes(8))
                    code=(memop(0xd9,4)+['9b','d9 f0','9b']+memop(0xdd,7,'mem_out',0)
                          +['9b','d9 e5','9b']+memop(0xdd,7,'mem_out',2)
                          +['9b','d8 d1','9b']+memop(0xdd,7,'mem_out',4)+['9b'])
                    add('F2P',f'F2XM1-followup-pc{pc}-edge{index}-delta{delta}-C1{incoming_c1}',
                        code,[centre+delta,VALUES['tiny-normal']],memory=saved_before,capture=6,cw=cw,
                        note='Snapshots after F2XM1, FXAM, and FCOM to the minimum normal, with seeded incoming C1')
    out.extend(f2xm1_boundary_cases())
    out.extend(f2xm1_timing_cases())
    signed_zero_y = (0, VALUES['one'], VALUES['tiny-normal'], VALUES['maximum'])
    zero_modes = [(pc,rc,pm,0xdf | pc<<8 | rc<<10 | pm<<5)
                  for pc in (0,2,3) for rc in range(4) for pm in (0,1)]
    for sx in (0,1):
        for sy in (0,1):
            for magnitude in signed_zero_y:
                x, y = sx << 79, sy << 79 | magnitude
                for pc,rc,pm,cw in zero_modes:
                    add('LGX',f'FYL2XP1-zero-x{sx}-y{y:020X}-pc{pc}-rc{rc}-pm{pm}',
                        ['d9 f9'],[x,y],cw=cw,
                        note='Signed-zero argument with finite normal or zero multiplier; raw result, P and pop')
    out.extend(f2xm1_condition_cases())

    # Append observations to retain all existing global record IDs.
    integer_bit = 1 << 63
    smallest = VALUES['tiny-normal']
    limit_pairs = (
        (ext(1)+1,smallest), (ext(2),smallest+1),
        (ext(2),smallest+integer_bit-1),
        (ext(2**64),smallest), (ext(2**64)+1,smallest),
        (ext(2**64),smallest+1),
    )
    for index,(x,y) in enumerate(limit_pairs):
        for rc in range(4):
            for um in range(2):
                cw=0x3ef | rc<<10 | um<<4
                add('ATG',f'FPATAN-gradual-{index}-rc{rc}-um{um}',['d9 f3'],[x,y],cw=cw,
                    note='Observe zero, exact midpoint, gradual endpoint and wrapped response before cleanup')
    max_y = VALUES['maximum']
    overflow_pairs = (
        (ext(8),max_y), (ext(8)+1,max_y), (ext(Fraction(1,16))+1,max_y),
        (ext(8),((16382+16383)<<64)|0xaaaaaaaaaaaaaaaa),
        (ext(8),((16382+16383)<<64)|0xaaaaaaaaaaaaaaab),
    )
    for index,(x,y_magnitude) in enumerate(overflow_pairs):
        for pc,rc,cw in pc_modes:
            for sy in range(2):
                for om in range(2):
                    y=y_magnitude | sy<<79
                    add('LOR',f'FYL2X-overflow-{index}-pc{pc}-rc{rc}-sy{sy}-om{om}',
                        ['d9 f1'],[x,y],cw=(cw&~8)|(om<<3),
                        note='Raw result and flags at overflow, including X off a power of two')
    tiny_log_pairs = ((ext(Fraction(1,1<<66)),smallest),
                      (ext(Fraction(1,1<<67)),smallest),
                      (ext(Fraction(1,1<<67))+integer_bit-1,smallest+integer_bit-1),
                      (smallest,smallest))
    for index,(xm,ym) in enumerate(tiny_log_pairs):
        for pc,rc,cw in pc_modes:
            for sx in range(2):
                for sy in range(2):
                    x,y=xm | sx<<79,ym | sy<<79
                    add('LTU',f'FYL2XP1-tiny-{index}-pc{pc}-rc{rc}-sx{sx}-sy{sy}',
                        ['d9 f9'],[x,y],cw=cw,
                        note='Measure masked tiny logarithm with nonzero operands on both sides of the exponent guard')


    atan_pc_pairs=[]
    for gap in (30,31,32,40,63,64):
        tiny=ext(Fraction(1,1 << gap))
        atan_pc_pairs.extend(((ONE+1,tiny),(ONE,tiny+1),(ONE+4097,tiny+2048)))
    # A quotient-cell neighbor at gap 30 separates the software profiles.
    atan_pc_pairs.append((0x001f97b9998bee411e6d,0x0001df40c8f2af8d2a22))
    for index,(x,y) in enumerate(atan_pc_pairs):
        for pc,rc,cw in pc_modes:
            for pm in range(2):
                add('APC',f'FPATAN-precision-{index}-pc{pc}-rc{rc}-pm{pm}',
                    ['d9 f3'],[x,y],cw=(cw&~32)|(pm<<5),
                    note='Observe scale and raw tags around the fixed PC53 window')
    tiny_log_limits={0:-16409,2:-16438,3:-16449}
    for pc,rc,cw in pc_modes:
        limit=tiny_log_limits[pc]+int(rc!=0)
        for delta in (0,1):
            mx=ext(Fraction(2)**(limit+16382+delta))+integer_bit-1
            my=smallest+integer_bit-1
            for sx in range(2):
                for sy in range(2):
                    add('LPC',f'FYL2XP1-pc{pc}-rc{rc}-delta{delta}-sx{sx}-sy{sy}',
                        ['d9 f9'],[mx | sx<<79,my | sy<<79],cw=cw,
                        note='Raw masked underflow on either side of each precision-specific bound')
    for power in (-1024,-32,32,1024):
        for upper in range(2):
            x=ext(Fraction(2)**power) + (-integer_bit-1 if upper else 1)
            for rc in range(4):
                for tail in (0,65,512,1024,1089,1983):
                    for sy in range(2):
                        y=(ONE+(3<<49)+tail) | sy<<79
                        add('LNP',f'FYL2X-near-{power}-side{upper}-rc{rc}-tail{tail}-sy{sy}',
                            ['d9 f1'],[x,y],cw=0x2ff|rc<<10,
                            note='Logarithm near a power of two at and away from PC53 rounding boundaries')
    assert len({(c.group,c.name) for c in out})==len(out)
    return out
