# SPDX-License-Identifier: GPL-3.0-or-later
"""Recover a partially timed-out pin run, retaining and re-decoding passed profiles."""
import argparse,gzip,hashlib,json,re
from pathlib import Path
from itertools import product
from build_storage import is_build_output
from check_f2xm1_pins import PATTERNS,simulate_profiles,ROOT,digest
from check_pin_cadence import frames
from pin_ratio_reference import decode_events


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('existing','sequencer','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--pc',type=int,choices=(0,2,3),required=True);a=p.parse_args();old=a.existing.resolve();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists() or not is_build_output(old,ROOT) or (old/'result.json').exists():p.error('new recovery folder and incomplete prior run required')
    rows=a.sequencer.with_name('rows.json');prior=json.loads(a.sequencer.read_bytes());assert prior['passed'] and digest(rows)==prior['rows_sha256'];fixture=old/'vectors.hex';cases=len(fixture.read_text(encoding='ascii').splitlines());assert cases%2==0 and cases>0
    # The RTL, generated driver, input and all original source snapshots
    # are immutable. Only the runner timeout/parallelism changed.
    sources={p.relative_to(old/'source').as_posix():digest(p) for p in sorted((old/'source').rglob('*')) if p.is_file()};changed={'tools/check_f2xm1_pins.py','tools/check_round_c1_pins.py'}
    for n,h in sources.items():
        b=(ROOT/n).read_bytes().replace(b'\r\n',b'\n')
        if n not in changed:assert hashlib.sha256(b).hexdigest()==h,n
    out.mkdir(parents=True);(out/'vectors.hex').write_bytes(fixture.read_bytes());(out/'driver.sv').write_bytes((old/'driver.sv').read_bytes())
    for n,h in sources.items():
        p=out/'source'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((old/'source'/n).read_bytes());assert digest(p)==h
    rtl=[p for p in sources if p.startswith('rtl/') and p.endswith('.sv')];expected=lambda mode:(cases,92*cases if mode else 46*((cases+1)//2)+48*(cases//2));passed=[];missing=set();paths={}
    class InMemory:
        def __init__(self,b):self.data=b
        def read_text(self,encoding):return self.data.decode(encoding)
    for (service,external,pattern),mode in product(PATTERNS,(0,1)):
        name=f'{service}-{external}-mode{mode}';folder=old/name
        if not all((folder/n).is_file() for n in ('compile.log','sim.log','decoded.json','waves.vcd.gz')):
            missing.add((service,external,mode));continue
        raw=gzip.decompress((folder/'waves.vcd.gz').read_bytes());decoded=decode_events(frames(InMemory(raw)),pattern,0);saved=json.loads((folder/'decoded.json').read_bytes());assert json.loads(json.dumps(decoded))==saved,name
        l,c=expected(mode);assert decoded['leases']==l and decoded['physical_cycles']==c and decoded['return_after_T4_end_clocks']=={1:l} and decoded['four_clock_unstalled_cadence'] and decoded['active_strobe_READY_low_rises']>0,name
        match=re.search(rb'PASS pin rounding C1: (\d+) checks, (\d+) scenarios, (\d+) commands',(folder/'sim.log').read_bytes());assert match and int(match[2])==cases and int(match[3])==3*cases
        counts={k:v for k,v in decoded.items() if k not in ('cycles','releases','gaps','signature')};passed.append(dict(service_mhz=service,external_mhz=external,mode_8088=mode,start_phase=0,scenarios=cases,checks=int(match[1]),commands=int(match[3]),simulated_bus=counts,detailed_bus_sha256=digest(folder/'decoded.json'),compile_log_sha256=digest(folder/'compile.log'),sim_log_sha256=digest(folder/'sim.log'),raw_wave_sha256=hashlib.sha256(raw).hexdigest(),wave_archive_sha256=digest(folder/'waves.vcd.gz')));paths[name]=str(folder);print('redecoded',name,flush=True)
    assert passed and missing
    new,tools=simulate_profiles(a.iverilog_bin,out,rtl,out/'driver.sv',out/'vectors.hex',cases,'rounding C1',expected_bus=expected,timeout_s=600,workers=2,selected_profiles=missing)
    for v in new:
        n=f'{v["service_mhz"]}-{v["external_mhz"]}-mode{v["mode_8088"]}';paths[n]=str(out/n)
    profiles=sorted(passed+new,key=lambda v:(v['service_mhz'],v['external_mhz'],v['mode_8088']));assert len(profiles)==8
    report=dict(schema='palim8087-fpatan-pin-recovery-v1',passed=True,groups=cases//2,scenarios_per_profile=cases,selected_pc=a.pc,selected_raw_special=True,selected_signed=True,initial_timeout_s=180,retry_timeout_s=600,initial_completed=len(passed),retried=len(new),original_source_snapshot=sources,recovery_tools_sha256={p.relative_to(ROOT).as_posix():digest(p) for p in (Path(__file__).resolve(),ROOT/'tools/check_f2xm1_pins.py',ROOT/'tools/check_round_c1_pins.py')},source_fixture_sha256=digest(rows),fixture_sha256=digest(fixture),driver_sha256=digest(old/'driver.sv'),tools_sha256=tools,profile_paths=paths,profiles=profiles,original_chip_tested=False,native_timing=False);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n');print('completed 8 pin profiles; recovered',len(passed),'retried',len(new),flush=True)
if __name__=='__main__':main()
