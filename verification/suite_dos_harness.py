# SPDX-License-Identifier: GPL-3.0-or-later
"""Execute integer DOS runner paths with Unicorn; intercept EVERY FPU instruction.

The deliberately non-numerical FPU stub is not an 8087 emulator or test oracle.
Synthetic output must never be represented as physical observations.
"""
import re
from pathlib import Path
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16,UC_HOOK_CODE,UC_HOOK_INTR,UC_HOOK_INSN
from unicorn.x86_const import *


BASE=0x10000
REGS=[UC_X86_REG_BX,UC_X86_REG_BP,UC_X86_REG_SI,UC_X86_REG_DI]


def listing_points(path):
    points=[];symbols={};pending=None
    for line in path.read_text().splitlines():
        label=re.search(r'\s(guard_delay|poll_delay):\s*$',line)
        if label:pending=label.group(1)
        match=re.match(r'\s*\d+\s+([0-9A-F]{8})\s+\S+\s+(.*)',line)
        if not match:continue
        address=int(match[1],16)+0x100;source=match[2].strip()
        if pending:symbols[pending]=address;pending=None
        if re.match(r'f[a-z]+\b',source):points.append(address)
        if re.search(r'\bop_buffer times',source):symbols['op_buffer']=address
        if source.startswith('case_id dw'):symbols['case_id']=address
    return points,symbols


class DOSHarness:
    def __init__(self,binary,listing,absent=False,timeout_case=None,write_error=False):
        self.uc=Uc(UC_ARCH_X86,UC_MODE_16);u=self.uc
        u.mem_map(0,0x110000);u.mem_write(BASE+0x100,binary)
        for reg in [UC_X86_REG_CS,UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_SS]:u.reg_write(reg,0x1000)
        u.reg_write(UC_X86_REG_SP,0xfffe);u.reg_write(UC_X86_REG_EFLAGS,0x202)
        # Native x87 state is a canary: the harness must never execute it.
        u.reg_write(UC_X86_REG_FPCW,0x027f);u.reg_write(UC_X86_REG_FPSW,0x4500)
        self.output=bytearray();self.exit=None;self.absent=absent;self.timeout_case=timeout_case
        self.write_error=write_error;self.forced=False;self.slow=False;self.cw=0x3ff;self.sw=0
        self.fpu_instructions=0;self.waits=0;self.pending_observed=0;self.port_reads=0
        self.stack=[];self.pit=0x8765;self.pit_high=False
        points,self.symbols=listing_points(listing)
        assert points
        if 'suite_config.inc' in listing.read_text():assert 'op_buffer' in self.symbols and 'case_id' in self.symbols
        for address in points:u.hook_add(UC_HOOK_CODE,self.code,begin=BASE+address,end=BASE+address)
        if 'op_buffer' in self.symbols:
            address=BASE+self.symbols['op_buffer'];u.hook_add(UC_HOOK_CODE,self.code,begin=address,end=address+32)
        for name in ['guard_delay','poll_delay']:
            if name in self.symbols:
                address=BASE+self.symbols[name];u.hook_add(UC_HOOK_CODE,self.delay,begin=address,end=address)
        u.hook_add(UC_HOOK_INTR,self.interrupt)
        u.hook_add(UC_HOOK_INSN,self.port_in,None,1,0,UC_X86_INS_IN)
        u.hook_add(UC_HOOK_INSN,self.port_out,None,1,0,UC_X86_INS_OUT)

    def read(self,address,n):return bytes(self.uc.mem_read(address,n))
    def word(self,address):return int.from_bytes(self.read(address,2),'little')
    def store(self,address,value,n):self.uc.mem_write(address,int(value).to_bytes(n,'little'))
    def advance(self,n):self.uc.reg_write(UC_X86_REG_IP,(self.uc.reg_read(UC_X86_REG_IP)+n)&65535)
    def delay(self,u,address,size,data):
        # Integer LOOP delay is irrelevant to synthetic timing. Preserve all flags/registers.
        sp=u.reg_read(UC_X86_REG_SP);ip=self.word(BASE+sp)
        u.reg_write(UC_X86_REG_SP,(sp+2)&65535);u.reg_write(UC_X86_REG_IP,ip)

    def operand(self,address):
        data=self.read(address,6);modrm=data[1];mod=modrm>>6;rm=modrm&7
        if mod==3:return None,2
        bx,bp,si,di=[self.uc.reg_read(r) for r in REGS]
        offsets=[bx+si,bx+di,bp+si,bp+di,si,di,bp,bx]
        offset=offsets[rm];length=2
        if mod==0 and rm==6:offset=int.from_bytes(data[2:4],'little');length=4
        elif mod==1:offset+=int.from_bytes(data[2:3],'little',signed=True);length=3
        elif mod==2:offset+=int.from_bytes(data[2:4],'little',signed=True);length=4
        return BASE+(offset&65535),length

    def environment(self):
        return self.cw.to_bytes(2,'little')+self.sw.to_bytes(2,'little')+b'\xff\xff'+bytes.fromhex('123456789ABCDE00')

    def code(self,u,address,size,data):
        first=self.read(address,1)[0]
        if first==0x9b:
            assert not self.absent, 'WAIT executed without compatible FPU'
            assert not self.sw&0x8080 and not self.slow, 'WAIT executed with synthetic pending/busy state'
            self.waits+=1;self.advance(1);return
        if not 0xd8<=first<=0xdf:return
        self.fpu_instructions+=1
        target,length=self.operand(address);second=self.read(address+1,1)[0];group=(second>>3)&7
        self.advance(length)
        if self.absent:return
        if first==0xdb and second==0xe3:
            self.cw=0x3ff;self.sw=0;self.stack=[];self.slow=False;return
        if first==0xdb and second==0xe2:self.sw=0;return
        if first==0xdb and second in [0xe0,0xe1]:
            self.cw=(self.cw&~128) if second==0xe0 else (self.cw|128);return
        if first==0xd9 and target is not None and group==7:self.store(target,self.cw,2);return
        if first==0xd9 and target is not None and group==5:self.cw=self.word(target);return
        if first==0xdd and target is not None and group==7:
            value=self.sw|(0x8000 if self.slow else 0)
            if value&128:self.pending_observed+=1
            self.store(target,value,2);return
        if first in [0xd9,0xdd] and target is not None and group==6:
            env=self.environment()
            if first==0xdd:
                values=(self.stack+[0]*8)[:8]
                env+=b''.join(v.to_bytes(10,'little') for v in values)
            u.mem_write(target,env)
            if first==0xdd:self.cw=0x3ff;self.sw=0;self.stack=[]
            return
        if first in [0xd9,0xdd] and target is not None and group==4:
            self.cw=self.word(target);self.sw=self.word(target+2)
            if first==0xdd:self.stack=[int.from_bytes(self.read(target+14+i*10,10),'little') for i in range(8)]
            return
        if first==0xdb and target is not None and group==5:
            self.stack.insert(0,int.from_bytes(self.read(target,10),'little'));self.stack=self.stack[:8]
        # Any arithmetic in an unmasked case deliberately raises one enabled flag.
        op=self.symbols.get('op_buffer',-100)
        in_body=BASE+op<=address<BASE+op+33
        if in_body and self.cw&63!=63:
            assert self.cw&128, 'unmasked test can assert physical INT'
            assert not u.reg_read(UC_X86_REG_EFLAGS)&0x200, 'unmasked window permits CPU interrupts'
            flag=next(1<<bit for bit in range(6) if not self.cw&(1<<bit));self.sw|=0x8080|flag
        if in_body and self.timeout_case is not None and not self.forced:
            if self.word(BASE+self.symbols['case_id'])==self.timeout_case:self.slow=True;self.forced=True
        # Deliberately synthetic store values, never native host x87 results.
        widths={(0xdf,2):2,(0xdf,3):2,(0xdb,2):4,(0xdb,3):4,(0xdf,7):8,
                (0xd9,2):4,(0xd9,3):4,(0xdd,2):8,(0xdd,3):8,(0xdb,7):10,(0xdf,6):10}
        if target is not None and (first,group) in widths:
            width=widths[first,group]
            u.mem_write(target,bytes([0x11])*width)

    def interrupt(self,u,number,data):
        assert u.reg_read(UC_X86_REG_EFLAGS)&0x200, 'DOS/BIOS entered with IF disabled'
        ax=u.reg_read(UC_X86_REG_AX);ah=ax>>8
        if number==0x11:u.reg_write(UC_X86_REG_AX,0x0022);return
        assert number==0x21,(number,hex(ax))
        if ah==0x30:u.reg_write(UC_X86_REG_AX,0x0003)
        elif ah==0x4c:self.exit=ax&255;u.emu_stop()
        elif ah==0x40:
            assert u.reg_read(UC_X86_REG_BX)==1
            n=u.reg_read(UC_X86_REG_CX)
            if self.write_error:
                u.reg_write(UC_X86_REG_EFLAGS,u.reg_read(UC_X86_REG_EFLAGS)|1);u.reg_write(UC_X86_REG_AX,5)
            else:
                self.output.extend(self.read(BASE+u.reg_read(UC_X86_REG_DX),n));u.reg_write(UC_X86_REG_AX,n)
                u.reg_write(UC_X86_REG_EFLAGS,u.reg_read(UC_X86_REG_EFLAGS)&~1)
        elif ah==2:self.output.append(u.reg_read(UC_X86_REG_DX)&255)
        elif ah==9:
            address=BASE+u.reg_read(UC_X86_REG_DX)
            while self.read(address,1)!=b'$':self.output.extend(self.read(address,1));address+=1
        else:raise AssertionError(('unexpected DOS call',hex(ax)))

    def port_out(self,u,port,size,value,data):
        assert (port,size,value)==(0x43,1,0), 'only counter-0 latch is allowed'
        self.pit=(self.pit-37)&65535;self.pit_high=False

    def port_in(self,u,port,size,data):
        assert (port,size)==(0x40,1)
        value=self.pit>>(8 if self.pit_high else 0)&255;self.pit_high=not self.pit_high
        self.port_reads+=1;return value

    def run(self):
        self.uc.emu_start(BASE+0x100,BASE+0xffff,timeout=30_000_000,count=100_000_000)
        assert self.exit is not None,'runner did not exit within bound'
        assert self.uc.reg_read(UC_X86_REG_SP)==0xfffe,'unbalanced DOS stack'
        assert self.uc.reg_read(UC_X86_REG_EFLAGS)&0x200,'CPU IF not restored'
        assert self.uc.reg_read(UC_X86_REG_FPCW)==0x027f and self.uc.reg_read(UC_X86_REG_FPSW)==0x4500,'native x87 was executed'
        return self.output.decode('ascii')
