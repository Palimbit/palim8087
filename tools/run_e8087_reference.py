# SPDX-License-Identifier: GPL-3.0-or-later
"""Execute pinned, scanned E8087 software in a bounded integer-only 16-bit VM.

This is software-reference evidence, never a physical-8087 capture or cycle model.
No vendor object/code bytes are emitted. See docs/e8087-reference-runner.md.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'build/suite-test-deps'))
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16,UC_HOOK_INTR,UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_CS,UC_X86_REG_IP,UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_SS,UC_X86_REG_SP,UC_X86_REG_EFLAGS,UC_X86_REG_CX
from audit_e8087_objects import OBJECTS
from link_omf16 import modules,link


def word(n):return n.to_bytes(2,'little')
def fp(escape,modrm,address=None):
    return bytes([0xCD,0x18+escape-0xD8,modrm])+(word(address) if address is not None else b'')
def real80(text):return bytes.fromhex(text)[::-1]
def display80(data):return bytes(data)[::-1].hex().upper()


def load_reference(version='1.3',start=0x40000,segment_gap=0):
    if version!='1.3':raise ValueError('Only the matching 1.3 runtime/interface pair is currently enabled')
    intake=json.loads((ROOT/'private/e8087/intake.json').read_text())
    originals={entry['id']:entry for entry in intake['objects']}
    pins={label:(size,digest) for label,_,size,digest in OBJECTS}
    def original(label):
        entry=originals[label]
        if entry['security']!='clean' or intake['security_scan']['exit_code']!=0:
            raise ValueError('Object lacks a clean security-scan receipt')
        if entry['path']!=label+'.obj':raise ValueError('unexpected original path')
        size,digest=pins[label];data=(ROOT/'private/e8087/originals'/entry['path']).read_bytes()
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Object bytes differ from audited/scanned source')
        return data
    runtime=modules(original('e8087-'+version),'runtime-'+version)
    interface=modules(original('e8087-interface-1.3'),'interface-1.3')
    selected=runtime+[m for m in interface if m['header_name'] in ['EPUB','ENIT']]
    image,report=link(selected,start,segment_gap)
    report.update(runtime_version=version,interface_version='1.3',
        derived_image_sha256=hashlib.sha256(image).hexdigest(),
        source_objects=['e8087-'+version,'e8087-interface-1.3'])
    stack=next(s for s in runtime[0]['segments'] if s['name']=='STACK')
    base=next(s['address'] for s in report['segment_bases'] if s['module']==runtime[0]['uid'] and s['index']==stack['index'])
    return bytes(image),report,(base//16,stack['length'])


class Machine:
    def __init__(self,reference,budget=2000000):
        image,self.report,(ss,sp)=reference
        self.uc=uc=Uc(UC_ARCH_X86,UC_MODE_16);uc.mem_map(0,0x100000);uc.mem_write(0,image)
        for reg,value in [(UC_X86_REG_CS,0x1000),(UC_X86_REG_DS,0x2000),(UC_X86_REG_ES,0x2000),
                          (UC_X86_REG_SS,ss),(UC_X86_REG_SP,sp),(UC_X86_REG_EFLAGS,0x202)]:uc.reg_write(reg,value)
        self.initial_sp=sp;self.initial_ss=ss;self.minimum_sp=sp
        self.instructions=0;self.interrupts={};self.complete=False;self.budget=budget
        uc.hook_add(UC_HOOK_INTR,self.interrupt)
        uc.hook_add(UC_HOOK_CODE,self.instruction)
    def instruction(self,uc,address,size,_):
        self.instructions+=1
        if self.instructions>self.budget:raise RuntimeError('instruction watchdog')
        sp=uc.reg_read(UC_X86_REG_SP)
        if uc.reg_read(UC_X86_REG_SS)!=self.initial_ss or sp>self.initial_sp:
            raise RuntimeError('guest stack outside allocated STACK segment')
        self.minimum_sp=min(self.minimum_sp,sp)
        data=bytes(uc.mem_read(address,size));index=0
        while data[index] in [0x26,0x2E,0x36,0x3E,0xF0,0xF2,0xF3]:index+=1
        opcode=data[index]
        if 0xD8<=opcode<=0xDF or opcode==0x9B:raise RuntimeError('native x87/WAIT execution forbidden')
        if opcode in [0x0F,0xC0,0xC1,0xC8,0xC9,0xF4] or 0x60<=opcode<=0x6F:
            raise RuntimeError('outside bounded 8086 instruction profile')
        if opcode in [0xE4,0xE5,0xE6,0xE7,0xEC,0xED,0xEE,0xEF]:raise RuntimeError('guest IO forbidden')
        if opcode in [0xD2,0xD3] and uc.reg_read(UC_X86_REG_CX)&255>=32:
            raise RuntimeError('unqualified 8086 wide-count shift')
        if opcode==0x54:raise RuntimeError('unqualified 8086 PUSH SP')
    def interrupt(self,uc,number,_):
        self.interrupts[number]=self.interrupts.get(number,0)+1
        if number==0xF1:self.complete=True;uc.emu_stop();return
        if not 20<=number<=31:raise RuntimeError(f'unexpected guest interrupt {number}')
        vector=bytes(uc.mem_read(4*number,4));ip,cs=int.from_bytes(vector[:2],'little'),int.from_bytes(vector[2:],'little')
        if not cs:raise RuntimeError('uninitialized emulation vector')
        flags=uc.reg_read(UC_X86_REG_EFLAGS)&65535;sp=uc.reg_read(UC_X86_REG_SP);ss=uc.reg_read(UC_X86_REG_SS)
        frame=word(uc.reg_read(UC_X86_REG_IP))+word(uc.reg_read(UC_X86_REG_CS))+word(flags)
        sp=(sp-6)&65535;uc.mem_write(16*ss+sp,frame);uc.reg_write(UC_X86_REG_SP,sp)
        uc.reg_write(UC_X86_REG_EFLAGS,flags&~0x300);uc.reg_write(UC_X86_REG_CS,cs);uc.reg_write(UC_X86_REG_IP,ip)
    def run(self,body):
        entry=self.report['symbols']['INIT87'];prefix=b'\x9A'+word(entry['address']-entry['frame'])+word(entry['frame']//16)
        code=prefix+body+b'\xCD\xF1';self.uc.mem_write(0x10000,code)
        self.uc.emu_start(0x10000,0x10000+len(code),count=self.budget+1)
        if not self.complete:raise RuntimeError('guest failed to complete')
        if self.uc.reg_read(UC_X86_REG_SP)!=self.initial_sp:raise RuntimeError('stack imbalance')
        for number in range(20,32):
            v=bytes(self.uc.mem_read(number*4,4));target=int.from_bytes(v[:2],'little')+16*int.from_bytes(v[2:],'little')
            if target!=self.report['symbols'][f'INT{number}']['address']:raise RuntimeError('INIT87 vector mismatch')
        return dict(instructions=self.instructions,maximum_stack_bytes=self.initial_sp-self.minimum_sp,
                    interrupt_counts={str(k):v for k,v in sorted(self.interrupts.items())})
    def put(self,address,data):self.uc.mem_write(0x20000+address,data)
    def get(self,address,size):return bytes(self.uc.mem_read(0x20000+address,size))


def evaluate(reference,angle,cw=0x03FF,operation='fptan',operand=None):
    if len(angle)!=20 or any(c not in '0123456789abcdefABCDEF' for c in angle):raise ValueError('80-bit hex input required')
    if not 0<=cw<=65535 or cw&0x3F!=0x3F or (cw>>8)&3==1:
        raise ValueError('Only masked exceptions and defined precision modes are supported')
    machine=Machine(reference);machine.put(0x100,real80(angle));machine.put(0x140,word(cw))
    body=fp(0xD9,0x3E,0x150)+fp(0xD9,0x2E,0x140)+fp(0xDB,0x2E,0x100)
    if operation=='fptan':body+=fp(0xD9,0xF2)
    elif operation=='double':body+=fp(0xD8,0xC0)
    elif operation=='square':body+=fp(0xD8,0xC8)
    elif operation=='add':
        if operand is None or len(operand)!=20:raise ValueError('add operand')
        machine.put(0x180,real80(operand));body+=fp(0xDB,0x2E,0x180)+fp(0xD8,0xC1)
    elif operation!='load-store':raise ValueError('operation')
    body+=fp(0xD9,0x36,0x160)+fp(0xDB,0x3E,0x110)
    if operation=='fptan':body+=fp(0xDB,0x3E,0x120)
    run=machine.run(body);env=machine.get(0x160,14)
    return dict(angle=angle,cw_requested=f'{cw:04X}',operation=operation,
        cw_after_init=f'{int.from_bytes(machine.get(0x150,2),"little"):04X}',
        cw_observed=f'{int.from_bytes(env[:2],"little"):04X}',
        sw=f'{int.from_bytes(env[2:4],"little"):04X}',tag=f'{int.from_bytes(env[4:6],"little"):04X}',
        x=display80(machine.get(0x110,10)),y=display80(machine.get(0x120,10)) if operation=='fptan' else None,**run)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--version',choices=['1.3'],default='1.3');p.add_argument('--angle',default='3FFE8000000000000000')
    p.add_argument('--cw',type=lambda x:int(x,16),default=0x03FF)
    args=p.parse_args()
    if not args.output.resolve().is_relative_to(ROOT/'build'):p.error('output must be below build')
    if args.output.exists():p.error('output already exists')
    reference=load_reference(args.version)
    result=dict(kind='Intel E8087 software reference under integer-only Unicorn, not native 8087',
        linker=reference[1],results=[evaluate(reference,args.angle,args.cw)],native_capture=False,
        hardware_timing_measured=False,rtl_fptan_qualified=False)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['results']))


if __name__=='__main__':main()
