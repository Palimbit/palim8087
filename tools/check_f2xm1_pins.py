# SPDX-License-Identifier: GPL-3.0-or-later
"""Run opt-in PC3 F2XM1 through ESC, FRSTOR and the digital pin adapter."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
from itertools import product
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from check_pin_cadence import frames
from probe_f2xm1_neighborhood import BASELINE, ROOT, source_hashes

from context_reference import pack_environment
from f2xm1_nearest_boundary_reference import admission as previous_nearest
from f2xm1_division_exact_reference import potentially_exact
from f2xm1_masked_grid_reference import directed_regression_rows
from f2xm1_short_guard_reference import full_masked_regression_rows
from f2xm1_short_guard_reference import admission, rounding_direction, uncertain_range
from pin_ratio_reference import PROFILES, SIGNALS, decode_events, pattern_parameters
from scale_nan_remainder_c2_reference import pack

BENCH = 'sim/pin_nan_c2_tb.sv'
RTL_DIR = ROOT/'rtl'
EXPERIMENTAL = [
    'rtl/experimental/palim8087_exponential_reduce.sv',
    'rtl/experimental/palim8087_f2xm1_software_words.sv',
    'rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv',
]
PATTERNS = ((48, 8, PROFILES['six']), (48, 10, PROFILES['fractional48over10']),
            (50, 8, ((2, 4), (2, 4), (2, 4), (2, 5))), (50, 10, PROFILES['five']))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_fixture(capture, baseline, path, pc24, pc53, minimum, masked, reduced, nearest, quarters, divisors, directed, exact, full, narrow):
    selected = {}
    rng = Random(0x8087_15C0)
    for rc in range(4):
        previous = [r for r in baseline['pairs'] if r['predicted_original'] != r['previous_result']]
        for row in previous:
            selected[row['angle'],3,rc] = row['previous_result']
        observed = [r for r in capture['results'] if r['rc']==rc and r['factors']]
        assert all(row['observed']==row['predicted'] for row in observed)
        for row in rng.sample(observed, 7):
            selected[row['angle'],3,rc] = row['observed']
    if pc24:
        for rc in range(4):
            rows=[r for r in pc24['results'] if (r['pc'],r['rc'])==(0,rc)]
            equality=[r for r in rows if r['raw']=='3FF7B84E236BD563BA57']
            assert len(equality)==1 and all(r['observed']==r['predicted'] for r in rows)
            for row in equality+rng.sample([r for r in rows if r not in equality],5):
                selected[row['raw'],0,rc]=row['observed']
    if pc53:
        for rc in range(4):
            rows=[r for r in pc53['results'] if (r['pc'],r['rc'])==(2,rc)]
            assert all(r['observed']==r['predicted'] and r['tag']=='3FFF' for r in rows)
            for has_factors in (False,True):
                group=[r for r in rows if bool(r['factors'])==has_factors]
                for row in rng.sample(group,6):
                    selected[row['raw'],2,rc]=row['observed']
    vectors = []
    for index, ((raw,pc,rc), expected) in enumerate(sorted(selected.items())):
        top = index % 8
        unmask = bool(index & 1)
        cw = (0x003F | (pc << 8) | (rc << 10) | (0x80 if index & 2 else 0)) ^ (0x20 if unmask else 0)
        tags = 0xFFFF & ~(3 << (2 * top))
        image = pack_environment(cw, top << 11, tags, 0x63456, 0x7C0, 0x23456)
        image += int(raw,16).to_bytes(10,'little') + bytes(70)
        vectors.append(pack(image, 0xD9F0, int(expected,16), 2 if unmask else 0, 32, 1, 5))
    if minimum:
        for pc,rc in product((0,2,3),range(4)):
            groups=[[r for r in minimum['results'] if (r['pc'],r['rc'])==(pc,rc) and predicate(r)] for predicate in (
                lambda r:r['expected_flags']==32,lambda r:r['expected_flags']==48,
                lambda r:r['outcome']=='masked-underflow')]
            for group in groups:
                sample=rng.sample(group,2)
                for row in sample:
                    top=len(vectors)%8
                    flags=row['expected_flags']
                    word=int(row['expected'],16)
                    unsupported=row['outcome']!='supported'
                    cw=int(row['cw'],16)
                    if row['outcome']=='masked-underflow' and admission(int(row['raw'],16),pc,rc) is not None:
                        word=int(row['result'],16)
                        unsupported,flags=False,32 if rc in (1,2) else 48
                    code=1 if unsupported else 2 if flags&~cw&63 else 0
                    raw=int(row['raw'],16)
                    if potentially_exact(raw) or uncertain_range(raw,pc,cw):
                        unsupported, flags, code = True, 0, 1
                    c1=rounding_direction(raw,pc,rc,word if not unsupported and cw&16 and word>>64==0 else None)
                    cc,mask=(0,0) if c1 is None else (c1<<1,2)
                    image=pack_environment(cw,(top<<11)|((c1==0)<<9),0xffff&~(3<<(2*top)),0x63456,0x7c0,0x23456)
                    image+=raw.to_bytes(10,'little')+bytes(70)
                    vectors.append(pack(image,0xd9f0,word,code,flags,int(not unsupported),5,cc,mask))
    def append_masked_case(row):
        top=len(vectors)%8
        cw=int(row['cw'],16)
        raw=int(row['raw'],16)
        word=admission(raw,row['pc'],row['rc'])
        assert word is None or word==int(row['result'],16)
        flags=row['flags'] if word is not None else 0
        code=1 if word is None else 2 if flags&~cw&63 else 0
        c1=rounding_direction(raw,row['pc'],row['rc'],word)
        if c1 is not None and 'sw' in row:
            assert c1==(int(row['sw'],16)>>9&1)
        cc,mask=(0,0) if c1 is None else (c1<<1,2)
        image=pack_environment(cw,(top<<11)|((c1==0)<<9),0xffff&~(3<<(2*top)),0x63456,0x7c0,0x23456)
        image+=raw.to_bytes(10,'little')+bytes(70)
        vectors.append(pack(image,0xd9f0,int(row['result'],16),code,flags,int(word is not None),5,cc,mask))

    if masked:
        for pc,rc in product((0,2,3),range(4)):
            group=[r for r in masked['results'] if (r['pc'],r['rc'])==(pc,rc)]
            selected=group[-2:]+rng.sample(group[:-2],2)
            selected+=[r for r in group[:-2] if pc==3 and rc in (0,3) and not r['admitted']]
            for row in selected:
                append_masked_case(row)
    if reduced:
        for pc in (0,2):
            group=[r for r in reduced['results'] if r['pc']==pc]
            selected=rng.sample([r for r in group if r['admitted']],8)
            selected+=rng.sample([r for r in group if not r['admitted']],8)
            for row in selected:
                append_masked_case(row)
    if nearest:
        for pc in (0,2):
            group=[r for r in nearest['results'] if r['pc']==pc]
            for name,count in (('agreement',8),('normal-boundary',4),('rounding-order-or-interval',8)):
                for row in rng.sample([r for r in group if r['classification']==name],count):
                    append_masked_case(row)
    for pc in (0,2):
        early_carry=[row for row in quarters if row['pc']==pc and row['family']=='early-promotion']
        accepted=[row for row in early_carry if admission(int(row['raw'],16),pc,0) is not None]
        rejected=[row for row in early_carry if row not in accepted]
        for row in accepted[-2:]+rejected[:2]:
            append_masked_case(row)
        anchors=[r for r in divisors if r['pc']==pc and previous_nearest(int(r['raw'],16),pc,0) is not None]
        if divisors:
            assert anchors and all(admission(int(r['raw'],16),pc,0) is None for r in anchors)
        for row in anchors[:4]:
            append_masked_case(dict(row,**row['f2xm1'],rc=0,flags=48))
    for row in directed_regression_rows(directed):
        append_masked_case(row)
    for row in full_masked_regression_rows(full):
        append_masked_case(row)
    for group in sorted({(r['pc'],r['rc'],r['group']) for r in narrow}):
        sample=[r for r in narrow if (r['pc'],r['rc'],r['group'])==group]
        for row in rng.sample(sample,min(len(sample),4)):
            observed=row['observed']
            append_masked_case(dict(row,result=observed['result'],flags=observed['flags'],
                                    sw=f'{observed["c1"]<<9:04X}'))
    for row in exact:
        if row['rc'] not in (0,2):
            continue
        top=len(vectors)%8
        cw=int(row['cw'],16)
        raw=int(row['raw'],16)
        assert potentially_exact(raw)
        image=pack_environment(cw,top<<11,0xffff&~(3<<(2*top)),0x63456,0x7c0,0x23456)
        image+=raw.to_bytes(10,'little')+bytes(70)
        vectors.append(pack(image,0xd9f0,raw,1,0,0,5))
    path.write_text(''.join(f'{v:0218x}\n' for v in vectors), encoding='ascii', newline='\n')
    return len(vectors)


def simulate_profiles(iverilog_bin, output, rtl, bench, fixture, cases, label, expected_bus=None,
                      *, expected_commands=None, timeout_s=180, workers=3, selected_profiles=None):
    commands = 3 * cases if expected_commands is None else expected_commands
    extension = '.exe' if os.name=='nt' else ''
    compiler = iverilog_bin.resolve()/('iverilog'+extension)
    runtime = compiler.with_name('vvp'+extension)
    env = dict(os.environ)
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH','')

    def profile(job):
        (service, external, pattern), mode = job
        folder = output/f'{service}-{external}-mode{mode}'
        folder.mkdir()
        image = folder/'test.vvp'
        params = [p.replace('pin_slice_tb.', 'pin_nan_c2_tb.') for p in pattern_parameters(pattern,0)]
        compile_cmd = [compiler,'-g2012','-s','pin_nan_c2_tb','-Ppin_nan_c2_tb.FREE_RUNNING_CLOCK=1',
                       '-Ppin_nan_c2_tb.READY_STRESS=1',f'-Ppin_nan_c2_tb.MODE_8088={mode}',*params,
                       '-o',image,*[output/'source'/file for file in rtl],bench]
        compile_run = subprocess.run(compile_cmd,cwd=folder,env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(compile_run.stdout+compile_run.stderr)
        assert compile_run.returncode==0, folder
        sim = subprocess.run([runtime,image,'+empty='+str(fixture),'+count='+str(cases)],
                             cwd=folder,env=env,capture_output=True,timeout=timeout_s)
        (folder/'sim.log').write_bytes(sim.stdout+sim.stderr)
        match = re.search(rb'PASS pin '+label.encode('ascii')+rb': (\d+) checks, (\d+) scenarios, (\d+) commands',sim.stdout)
        assert sim.returncode==0 and match and int(match[2])==cases and int(match[3])==commands, folder
        wave=folder/'waves.vcd'
        decoded=decode_events(frames(wave),pattern,0)
        expected_leases, expected_cycles = (
            (cases, 92*cases if mode else 46*((cases+1)//2)+48*(cases//2))
            if expected_bus is None else expected_bus(mode)
        )
        assert decoded['leases']==expected_leases, (folder, decoded['leases'], expected_leases)
        assert decoded['return_after_T4_end_clocks']=={1:expected_leases}, folder
        assert decoded['physical_cycles']==expected_cycles, (folder, decoded['physical_cycles'], expected_cycles)
        assert decoded['active_strobe_READY_low_rises']>0
        raw=wave.read_bytes()
        archive=folder/'waves.vcd.gz'
        archive.write_bytes(gzip.compress(raw,mtime=0))
        assert gzip.decompress(archive.read_bytes())==raw
        wave.unlink()
        image.unlink()
        print(folder.name, cases, decoded['physical_cycles'], flush=True)
        detailed = folder/'decoded.json'
        detailed.write_text(json.dumps(decoded,indent=2)+'\n',encoding='ascii',newline='\n')
        counts = {key:value for key,value in decoded.items() if key not in ('cycles','releases','gaps','signature')}
        return dict(service_mhz=service, external_mhz=external, mode_8088=mode, start_phase=0,
                    scenarios=cases, checks=int(match[1]), commands=int(match[3]), simulated_bus=counts,
                    detailed_bus_sha256=digest(detailed),
                    compile_log_sha256=digest(folder/'compile.log'), sim_log_sha256=digest(folder/'sim.log'),
                    raw_wave_sha256=hashlib.sha256(raw).hexdigest(), wave_archive_sha256=digest(archive))

    jobs=[job for job in product(PATTERNS,(0,1)) if selected_profiles is None or (job[0][0],job[0][1],job[1]) in selected_profiles]
    assert jobs and workers>=1 and timeout_s>=180
    with ThreadPoolExecutor(max_workers=workers) as executor:
        results=list(executor.map(profile,jobs))
    return results, {p.name:digest(p) for p in (compiler,runtime)}


def pin_driver(driver, pc24, pc53):
    # PC24/PC53 options were retired: the chip ignores PC in the general path.
    pin_options = ""
    for original,replacement in (
        ('#(.CPU_8088(MODE_8088))',
         "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_F2XM1(1'b1)"+pin_options+")"),
        ('if(empty_write)empty_tags[2*empty_top+:2]=2;',
         "if(empty_write)empty_tags[2*empty_top+:2]=pair_result[78:0]==0 ? 2'd1 : "
         "pair_result[78:64]==0 ? 2'd2 : 2'd0;"),
        ('initial begin', 'initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+
         ', '.join(SIGNALS.split())+');'),
        ('PASS pin NaN C2:', 'PASS pin F2XM1:'),
    ):
        assert driver.count(original)==1
        driver=driver.replace(original,replacement)
    return driver


def run(args):
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        raise ValueError('new output directory under build required')
    capture = json.loads(args.capture.read_bytes())
    baseline = json.loads((ROOT/BASELINE).read_bytes())
    assert capture['passed'] and source_hashes(capture['source_git_lf_sha256'])==capture['source_git_lf_sha256']
    def reduced_capture(path):
        if not path:
            return None
        report=json.loads(path.read_bytes())
        assert report['passed'] and not report['native_capture']
        assert source_hashes(report['source_git_lf_sha256'])==report['source_git_lf_sha256']
        return report
    pc24=reduced_capture(args.pc24_capture)
    pc53=reduced_capture(args.pc53_capture)
    minimum=None
    if args.minimum_exponent:
        minimum=json.loads(args.minimum_exponent.read_bytes())
        assert minimum['passed'] and not minimum['native_capture']
        assert source_hashes(minimum['sources_sha256'])==minimum['sources_sha256']
    masked=None
    if args.masked_underflow:
        assert minimum
        masked=json.loads(args.masked_underflow.read_bytes())
        assert masked['passed'] and not masked['native_capture']
        assert source_hashes(masked['sources_sha256'])==masked['sources_sha256']
    reduced=None
    if args.reduced_underflow:
        assert minimum
        reduced=json.loads(args.reduced_underflow.read_bytes())
        assert reduced['passed'] and not reduced['native_capture']
        assert source_hashes(reduced['sources_sha256'])==reduced['sources_sha256']
    nearest=None
    if args.nearest_underflow:
        assert minimum
        nearest=json.loads(args.nearest_underflow.read_bytes())
        assert nearest['passed'] and not nearest['native_capture']
        assert source_hashes(nearest['sources_sha256'])==nearest['sources_sha256']
    quarters=[]
    if args.double_round_observations:
        assert nearest
        followup=json.loads(args.double_round_observations.read_bytes())
        assert followup['passed'] and not followup['native_capture']
        assert source_hashes(followup['sources_sha256'])==followup['sources_sha256']
        quarters=followup['results']
    divisors=[]
    if args.divisor_observations:
        assert nearest
        followup=json.loads(args.divisor_observations.read_bytes())
        assert followup['passed'] and not followup['native_capture']
        assert source_hashes(followup['sources_sha256'])==followup['sources_sha256']
        divisors=followup['results']
    directed=[]
    if args.directed_observations:
        assert reduced
        followup=json.loads(args.directed_observations.read_bytes())
        assert followup['passed'] and not followup['native_capture']
        assert source_hashes(followup['sources_sha256'])==followup['sources_sha256']
        directed=followup['results']
    exact=[]
    if args.exact_divisor_observations:
        followup=json.loads(args.exact_divisor_observations.read_bytes())
        assert followup['passed'] and not followup['native_capture']
        assert source_hashes(followup['sources_sha256'])==followup['sources_sha256']
        exact=followup['results']
    full=[]
    for profile_capture in (args.full_directed_observations,args.full_nearest_observations):
        if profile_capture:
            followup=json.loads(profile_capture.read_bytes())
            assert followup['passed'] and not followup['native_capture']
            assert source_hashes(followup['sources_sha256'])==followup['sources_sha256']
            full.extend(followup['results'])
    output.mkdir(parents=True)
    rtl = [p.relative_to(ROOT).as_posix() for p in sorted(RTL_DIR.glob('*.sv'))] + EXPERIMENTAL
    narrow=[]
    for reference in (args.full_narrow_observations,args.reduced_narrow_observations):
        if reference:
            followup=json.loads(reference.read_bytes())
            assert followup.get('passed',followup.get('passed_word_and_c1')) and not followup['native_capture']
            hashes=followup.get('sources_sha256',{})
            assert source_hashes(hashes)==hashes
            narrow.extend(followup['results'])
    files = [*rtl, BENCH, 'tools/check_f2xm1_pins.py', 'tools/check_pin_cadence.py',
             'verification/context_reference.py', 'verification/pin_ratio_reference.py',
             'verification/scale_nan_remainder_c2_reference.py','verification/f2xm1_masked_underflow_reference.py',
             'verification/f2xm1_reduced_underflow_reference.py','verification/f2xm1_nearest_underflow_reference.py',
             'verification/f2xm1_nearest_boundary_reference.py','verification/f2xm1_short_guard_reference.py','verification/f2xm1_division_exact_reference.py',
             'verification/f2xm1_full_directed_reference.py','verification/f2xm1_full_masked_reference.py',
             'verification/f2xm1_full_narrow_reference.py','verification/f2xm1_endpoint_reference.py',
             'verification/f2xm1_masked_grid_reference.py',
             'verification/f2xm1_nearest_divisor_reference.py']
    hashes = source_hashes(files)
    for name in files:
        dest = output/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    fixture = output/'vectors.hex'
    cases = build_fixture(capture,baseline,fixture,pc24,pc53,minimum,masked,reduced,nearest,quarters,divisors,directed,exact,full,narrow)
    driver = pin_driver((output/'source'/BENCH).read_text(encoding='ascii'), pc24, pc53)
    bench = output/'driver.sv'
    bench.write_text(driver,encoding='ascii',newline='\n')
    results, tools = simulate_profiles(args.iverilog_bin,output,rtl,bench,fixture,cases,'F2XM1')
    assert source_hashes(files)==hashes
    result=dict(schema='palim8087-f2xm1-pins-v1', passed=True, sources_sha256=hashes,
                capture_sha256=digest(args.capture), baseline_sha256=digest(ROOT/BASELINE),
                pc53_capture_sha256=digest(args.pc53_capture) if pc53 else None,
                pc24_capture_sha256=digest(args.pc24_capture) if pc24 else None,
                minimum_capture_sha256=digest(args.minimum_exponent) if minimum else None,
                masked_capture_sha256=digest(args.masked_underflow) if masked else None,
                reduced_capture_sha256=digest(args.reduced_underflow) if reduced else None,
                nearest_capture_sha256=digest(args.nearest_underflow) if nearest else None,
                double_round_capture_sha256=digest(args.double_round_observations) if quarters else None,
                divisor_capture_sha256=digest(args.divisor_observations) if divisors else None,
                directed_capture_sha256=digest(args.directed_observations) if directed else None,
                exact_divisor_capture_sha256=digest(args.exact_divisor_observations) if exact else None,
                full_narrow_capture_sha256=digest(args.full_narrow_observations) if args.full_narrow_observations else None,
                reduced_narrow_capture_sha256=digest(args.reduced_narrow_observations) if args.reduced_narrow_observations else None,
                full_directed_capture_sha256=digest(args.full_directed_observations) if args.full_directed_observations else None,
                full_nearest_capture_sha256=digest(args.full_nearest_observations) if args.full_nearest_observations else None,
                fixture_sha256=digest(fixture), driver_sha256=digest(bench),
                tools_sha256=tools, results=results,
                native_capture=False, original_instruction_timing=False, default_enabled=False)
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for option in ('iverilog-bin','capture','output'):
        parser.add_argument('--'+option, required=True, type=Path)
    parser.add_argument('--pc24-capture', type=Path)
    parser.add_argument('--pc53-capture', type=Path)
    parser.add_argument('--minimum-exponent',type=Path)
    parser.add_argument('--masked-underflow',type=Path)
    parser.add_argument('--reduced-underflow',type=Path)
    parser.add_argument('--nearest-underflow',type=Path)
    parser.add_argument('--double-round-observations',type=Path)
    parser.add_argument('--divisor-observations',type=Path)
    parser.add_argument('--directed-observations',type=Path)
    parser.add_argument('--exact-divisor-observations',type=Path)
    parser.add_argument('--full-directed-observations',type=Path)
    parser.add_argument('--full-nearest-observations',type=Path)
    parser.add_argument('--full-narrow-observations',type=Path)
    parser.add_argument('--reduced-narrow-observations',type=Path)
    run(parser.parse_args())


if __name__ == '__main__':
    main()
