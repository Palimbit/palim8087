# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated synthesis/virtual-port fitting; no assembler or programming."""
import argparse
import os
import ctypes
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['rtl/palim8087_control_slice.sv', 'rtl/palim8087_control_state.sv',
           'rtl/palim8087_control_decode.sv', 'rtl/palim8087_register_file.sv']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quartus-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/foundation-area')
    parser.add_argument('--top', choices=['numeric_slice','pin_slice','f2xm1_software_words','logarithm'], default='pin_slice')
    parser.add_argument('--device', choices=['EP4CE22F17C8', 'EP4CE55F23C8', '5CSEBA6U23I7'], action='append',
                        help='Measure only selected device(s); default retains both historical probes')
    parser.add_argument('--service-mhz', type=float, default=48.0, help='Internal service clock, distinct from external 8/10 MHz targets')
    parser.add_argument('--experimental-f2xm1', action='store_true',
                        help='Enable F2XM1 as measured on the physical chip, in the shared logarithm unit')
    parser.add_argument('--experimental-fptan', action='store_true', help='Enable the FPTAN pin profile')
    parser.add_argument('--experimental-logarithm', action='store_true',
                        help='Enable FYL2X/FYL2XP1 as measured on the physical chip')
    parser.add_argument('--experimental-fpatan-tiny', action='store_true', help='Enable bounded FPATAN on the pin probe')
    parser.add_argument('--experimental-fpatan-raw-special', action='store_true', help='Enable measured E8087 raw normalized/equal special FPATAN formats')
    parser.add_argument('--experimental-fpatan-signed', action='store_true', help='Enable the E8087 FPATAN normal sign/rounding wrapper')
    parser.add_argument('--experimental-fpatan-zero-y', action='store_true', help='Enable the E8087 zero-Y FPATAN endpoint')
    parser.add_argument('--experimental-fpatan-no-rotation', action='store_true',
                        help='Enable reduced no-rotation and equality FPATAN producer')
    parser.add_argument('--experimental-fpatan-pc64-vectoring', action='store_true',
                        help='Enable general PC64 fixed-grid rotations d0..15')
    parser.add_argument('--experimental-fpatan-pc64-d14', action='store_true',
                        help='Enable PC64 raw gap14, one or two rotations')
    parser.add_argument('--experimental-fpatan-pc64-first-rotation', action='store_true',
                        help='Enable first PC64 rotation, raw gap15 B>=A')
    parser.add_argument('--experimental-fpatan-pc64-general', action='store_true',
                        help='Enable common PC64 normalized d16..32 Pad? residue')
    parser.add_argument('--experimental-fpatan-pc64-gap31', action='store_true',
                        help='Enable PC64 raw gap31 B>=A sequential residue table')
    parser.add_argument('--experimental-fpatan-pc64-table', action='store_true',
                        help='Enable PC64 normalized gap32 quotient-residue correction')
    parser.add_argument('--experimental-fpatan-sub33', action='store_true',
                        help='Enable PC24 gaps 24..32 and normalized PC64 gap 33')
    parser.add_argument('--experimental-fpatan-pc64-gap33', action='store_true',
                        help='Enable PC64 FPATAN remaining raw gap 33')
    parser.add_argument('--experimental-fbstp-fractional', action='store_true',
                        help='Enable the fractional FBSTP pin profile')
    parser.add_argument('--experimental-round-c1', action='store_true', help='Enable software-qualified raw C1 retirement')
    parser.add_argument('--fit', action='store_true', help='Fit virtual-port probe and check internal slow/fast timing models')
    args = parser.parse_args()
    if (args.experimental_f2xm1 or args.experimental_fptan or args.experimental_logarithm or args.experimental_fpatan_tiny or args.experimental_fbstp_fractional or args.experimental_round_c1) and args.top != 'pin_slice':
        parser.error('experimental pin profile requires --top pin_slice')
    if (args.experimental_fpatan_pc64_vectoring or args.experimental_fpatan_no_rotation or args.experimental_fpatan_zero_y or args.experimental_fpatan_signed or args.experimental_fpatan_raw_special) and not args.experimental_fpatan_tiny:
        parser.error('FPATAN vectoring requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_raw_special and not args.experimental_fpatan_signed:
        parser.error('FPATAN raw profile requires the sign wrapper')
    if args.experimental_fpatan_pc64_d14 and not args.experimental_fpatan_tiny:
        parser.error('FPATAN d14 requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_pc64_first_rotation and not args.experimental_fpatan_tiny:
        parser.error('FPATAN first rotation requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_pc64_general and not args.experimental_fpatan_tiny:
        parser.error('FPATAN PC64 general requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_pc64_gap31 and not args.experimental_fpatan_tiny:
        parser.error('FPATAN PC64 gap31 requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_pc64_table and not args.experimental_fpatan_tiny:
        parser.error('FPATAN PC64 table requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_sub33 and not args.experimental_fpatan_tiny:
        parser.error('FPATAN sub33 requires --experimental-fpatan-tiny')
    if args.experimental_fpatan_pc64_gap33 and not args.experimental_fpatan_tiny:
        parser.error('PC64 gap33 FPATAN requires --experimental-fpatan-tiny')
    if not (0 < args.service_mhz <= 500):
        parser.error('service clock must be finite and positive, at most 500 MHz')
    args.quartus_bin = args.quartus_bin.resolve()
    output = args.output.resolve()
    storage=os.environ.get('BLUMACH_BUILD_ROOT')
    allowed=output.is_relative_to(ROOT/'build')
    if storage:
        base=Path(storage).resolve()
        if base.is_dir() and output.is_relative_to(base):
            parts=output.relative_to(base).parts
            allowed=bool(parts and parts[0].startswith('palim8087-'))
    if not allowed:parser.error('output must be a new own build or dedicated palim8087- task under configured build storage')
    compiler = args.quartus_bin.resolve() / 'quartus_map.exe'
    if not compiler.is_file():
        parser.error('quartus_map.exe not found')
    if args.fit and not all((args.quartus_bin / name).is_file() for name in ['quartus_fit.exe', 'quartus_sta.exe']):
        parser.error('fitter or timing analyzer not found')
    output.mkdir(parents=True, exist_ok=False)
    if os.name=='nt':
        attrs=ctypes.windll.kernel32.GetFileAttributesW(str(output))
        if attrs==-1 or not ctypes.windll.kernel32.SetFileAttributesW(str(output),attrs|0x2000):raise RuntimeError('cannot mark build NotContentIndexed')
    source_sets = {
        'control_slice': SOURCES,
        'serial_register_file': ['rtl/palim8087_serial_register_file.sv'],
        'serial_control_slice': ['rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_control_state.sv',
                                 'rtl/palim8087_control_decode.sv', 'rtl/palim8087_serial_register_file.sv'],
        'load_convert': ['rtl/palim8087_load_convert.sv'],
        # Complete architectural closure; experimental blocks stay separate.
        'numeric_slice': ['rtl/palim8087_numeric_slice.sv'] + [
            p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'rtl').glob('*.sv'))
            if p.name != 'palim8087_numeric_slice.sv'],
        'f2xm1_software_words': ['rtl/experimental/palim8087_f2xm1_software_words.sv',
                                 'rtl/experimental/palim8087_exponential_reduce.sv'],
        'logarithm': ['rtl/palim8087_logarithm.sv'],
        'tangent_kernel': ['rtl/experimental/palim8087_tangent_kernel.sv'],
        'transcendental_pack': ['rtl/palim8087_transcendental_pack.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    }
    source_sets['pin_slice']=['rtl/palim8087_pin_slice.sv']+[
        q.relative_to(ROOT).as_posix() for q in sorted((ROOT/'rtl').glob('*.sv')) if q.name!='palim8087_pin_slice.sv']
    sources = source_sets[args.top]
    if args.experimental_fbstp_fractional:
        sources += ['rtl/experimental/palim8087_fbstp_fractional.sv']
    source_hashes = {s: sha(ROOT / s) for s in sources}
    runner_hash = sha(Path(__file__))
    shutil.copyfile(Path(__file__), output / 'runner.py')
    entity = 'palim8087_' + args.top
    top = (ROOT / sources[0]).read_text(encoding='utf-8')
    header = re.search(r'module\s+' + entity + r'(?:\s*#\s*\(.*?\))?\s*\((.*?)\n\);', top, re.S)[1]
    header = re.sub(r'//[^\n]*', '', header)
    ports = [re.search(r'([A-Za-z_]\w*)\s*$', part.strip())[1] for part in header.split(',')]
    if len(set(ports)) != len(ports) or 'clk' not in ports:
        raise ValueError('review top-level port inventory')
    version = subprocess.run([str(compiler), '--version'], capture_output=True, timeout=30)
    (output / 'version.log').write_bytes(version.stdout + version.stderr)
    if version.returncode:
        raise RuntimeError('Quartus version check failed')
    devices = list(dict.fromkeys(args.device or ['EP4CE22F17C8', 'EP4CE55F23C8']))
    for device in devices:
        target = output / device
        target.mkdir()
        for source in sources:
            shutil.copyfile(ROOT / source, target / Path(source).name)
            if sha(target / Path(source).name) != source_hashes[source]:
                raise RuntimeError('source changed while taking snapshot: ' + source)
        (target / 'probe.qpf').write_text('PROJECT_REVISION = "probe"\n', encoding='ascii')
        qsf = [
            'set_global_assignment -name FAMILY "' + ('Cyclone V' if device=='5CSEBA6U23I7' else 'Cyclone IV E') + '"',
            f'set_global_assignment -name DEVICE {device}',
            f'set_global_assignment -name TOP_LEVEL_ENTITY {entity}',
            'set_global_assignment -name PROJECT_OUTPUT_DIRECTORY reports',
            'set_global_assignment -name NUM_PARALLEL_PROCESSORS 2',
            'set_global_assignment -name SDC_FILE probe.sdc',
            'set_instance_assignment -name GLOBAL_SIGNAL "GLOBAL CLOCK" -to clk',
        ]
        if args.experimental_f2xm1:
            qsf += ['set_parameter -name EXPERIMENTAL_F2XM1 1']
        if args.experimental_fptan:
            qsf += ['set_parameter -name EXPERIMENTAL_FPTAN 1']
        if args.experimental_logarithm:
            qsf += ['set_parameter -name EXPERIMENTAL_LOGARITHM 1']
        if args.experimental_fpatan_tiny:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_TINY 1']
        if args.experimental_fpatan_pc64_general:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_GENERAL 1']
        if args.experimental_fpatan_pc64_first_rotation:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION 1']
        if args.experimental_fpatan_pc64_d14:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_D14 1']
        if args.experimental_fpatan_raw_special:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_RAW_SPECIAL 1']
        if args.experimental_fpatan_signed:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_SIGNED 1']
        if args.experimental_fpatan_zero_y:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_ZERO_Y 1']
        if args.experimental_fpatan_no_rotation:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_NO_ROTATION 1']
        if args.experimental_fpatan_pc64_vectoring:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_VECTORING 1']
        if args.experimental_fpatan_pc64_gap31:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_GAP31 1']
        if args.experimental_fpatan_pc64_table:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_TABLE 1']
        if args.experimental_fpatan_sub33:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_SUB33 1']
        if args.experimental_fpatan_pc64_gap33:
            qsf += ['set_parameter -name EXPERIMENTAL_FPATAN_PC64_GAP33 1']
        if args.experimental_fbstp_fractional:
            qsf += ['set_parameter -name EXPERIMENTAL_FBSTP_FRACTIONAL 1']
        if args.experimental_round_c1:
            qsf += ['set_parameter -name EXPERIMENTAL_ROUND_C1 1']
        qsf += [f'set_instance_assignment -name VIRTUAL_PIN ON -to {p}' for p in ports if p != 'clk']
        qsf += [f'set_global_assignment -name SYSTEMVERILOG_FILE {Path(s).name}' for s in sources]
        (target / 'probe.qsf').write_text('\n'.join(qsf) + '\n', encoding='ascii')
        # Quartus can append LAST_QUARTUS_VERSION during fit/STA. Preserve
        # the exact submitted recipe as well as the final tool-written file.
        shutil.copyfile(target / 'probe.qsf', target / 'probe-input.qsf')
        # This constraint states an intended service clock, not a measured Fmax.
        (target / 'probe.sdc').write_text(f'create_clock -name service -period {1000/args.service_mhz:.9f} [get_ports clk]\n'
                                        'derive_clock_uncertainty\n', encoding='ascii')
        (target / 'internal-timing.tcl').write_text('''project_open probe
set result_file [open "internal-slack.txt" w]
foreach model {slow fast} {
    create_timing_netlist -model $model
    read_sdc
    update_timing_netlist
    foreach check {setup hold} {
        set paths [get_timing_paths -$check -from_clock service -to_clock service -npaths 1]
        set slack ""
        foreach_in_collection path $paths {
            set slack [get_path_info -slack $path]
        }
        if {$slack eq ""} { error "No internal $model $check paths" }
        puts $result_file "$model $check $slack"
        report_timing -$check -from_clock service -to_clock service -npaths 5 -file "$model-$check.rpt"
    }
    delete_timing_netlist
}
close $result_file
project_close
''', encoding='ascii')

    def measure(device):
        target = output / device
        with (target / 'synthesis.log').open('wb') as log:
            run = subprocess.run([str(compiler), 'probe'], cwd=target,
                                 stdout=log, stderr=subprocess.STDOUT, timeout=600)
        report = target / 'reports/probe.map.rpt'
        report_text = report.read_text(encoding='latin-1') if report.is_file() else ''
        metrics = {}
        for key in ['Total logic elements', 'Total combinational functions', 'Total registers',
                    'Total memory bits', 'M9K blocks', 'Embedded Multiplier 9-bit elements',
                    'Logic utilization (in ALMs)', 'Estimate of Logic utilization (ALMs needed)', 'ALMs: partially or completely used', 'M10K blocks', 'Total block memory bits']:
            match = re.search(r'^; ' + re.escape(key) + r'\s*;\s*([\d,]+)', report_text, re.M)
            if match:
                metrics[key] = int(match[1].replace(',', ''))
        metrics['Inferred M9K instances'] = len(re.findall(r'^;\s*[^;\n]+\|ALTSYNCRAM\s*;\s*M9K\s*;', report_text, re.M))
        warnings = [{'severity': severity, 'code': int(code), 'message': message.strip()}
                    for severity, code, message in re.findall(r'^(Critical Warning|Warning) \((\d+)\): ([^\n]+)', report_text, re.M)]
        case = {'device': device, 'exit_code': run.returncode,
                'metrics': metrics, 'warnings': warnings, 'synthesis_log_sha256': sha(target / 'synthesis.log'),
                'report_sha256': sha(report) if report.is_file() else None,
                'qsf_sha256': sha(target / 'probe-input.qsf'), 'qsf_input_file': 'probe-input.qsf',
                'sdc_sha256': sha(target / 'probe.sdc')}
        if args.fit and run.returncode == 0:
            case['fit_steps'] = []
            for name, command in [('fit', [str(args.quartus_bin / 'quartus_fit.exe'), 'probe']),
                                  ('timing', [str(args.quartus_bin / 'quartus_sta.exe'), '-t', 'internal-timing.tcl'])]:
                with (target / (name + '.log')).open('wb') as log:
                    proc = subprocess.run(command, cwd=target, stdout=log, stderr=subprocess.STDOUT, timeout=600)
                case['fit_steps'].append({'name': name, 'exit_code': proc.returncode, 'log_sha256': sha(target / (name + '.log'))})
                if proc.returncode:
                    break
            fit_report = target / 'reports/probe.fit.rpt'
            fit_text = fit_report.read_text(encoding='latin-1') if fit_report.is_file() else ''
            case['fit_metrics'] = {}
            for key in ['Total logic elements', 'Total registers', 'Total block memory bits', 'M9Ks', 'Embedded Multiplier 9-bit elements',
                        'Logic utilization (in ALMs)', 'ALMs: partially or completely used', 'M10K blocks', 'Total M10K blocks']:
                match = re.search(r'^; ' + re.escape(key) + r'\s*;\s*([\d,]+)', fit_text, re.M)
                if match:
                    case['fit_metrics'][key] = int(match[1].replace(',', ''))
            case['fit_warnings'] = [{'severity': severity, 'code': int(code), 'message': message.strip()}
                                   for severity, code, message in re.findall(r'^(Critical Warning|Warning) \((\d+)\): ([^\n]+)', fit_text, re.M)]
            ram_mode = re.search(r';\s*(?:M9K|M10K)\s*;\s*Simple Dual Port\s*;\s*([^;]+)', fit_text)
            case['fitted_ram_clock_mode'] = ram_mode[1].strip() if ram_mode else None
            case['timing_reports'] = {}
            for model in ['slow', 'fast']:
                for check in ['setup', 'hold']:
                    timing_report = target / (model + '-' + check + '.rpt')
                    if timing_report.is_file():
                        timing_text = timing_report.read_text(encoding='latin-1')
                        model_label = re.search(r'Delay Model:\s*([^\r\n]+)', timing_text)
                        case['timing_reports'][model + '_' + check] = {
                            'model': model_label[1].strip() if model_label else None,
                            'report_sha256': sha(timing_report)}
            slack_file = target / 'internal-slack.txt'
            case['internal_slack_ns'] = {}
            if slack_file.is_file():
                for line in slack_file.read_text().splitlines():
                    model, check, value = line.split()
                    case['internal_slack_ns'][model + '_' + check] = float(value)
            case['internal_timing_passed'] = (len(case['fit_steps']) == 2 and
                all(step['exit_code'] == 0 for step in case['fit_steps']) and
                len(case['internal_slack_ns']) == 4 and min(case['internal_slack_ns'].values()) >= 0)
            case['fit_report_sha256'] = sha(fit_report) if fit_report.is_file() else None
            case['timing_recipe_sha256'] = sha(target / 'internal-timing.tcl')
        case['qsf_final_sha256'] = sha(target / 'probe.qsf')
        return case

    with ThreadPoolExecutor(max_workers=2) as pool:
        cases = list(pool.map(measure, devices))
    software_words = args.top == 'f2xm1_software_words'
    power_two = args.top == 'fyl2x_power_two'
    experimental_only = software_words or power_two
    result = {'kind': 'isolated-virtual-port-fit' if args.fit else 'isolated-synthesis-only', 'top': entity,
              'sources_sha256': source_hashes,
              'runner_sha256': runner_hash, 'tool_sha256': sha(compiler),
              'tool_version': version.stdout.decode(errors='replace').strip(),
              'constraint_service_mhz': args.service_mhz, 'external_target_mhz': [8,10], 'external_targets_qualified': False, 'cases': cases,
              'passed': all(case['exit_code'] == 0 and any(k in case['metrics'] for k in ['Total logic elements','Logic utilization (in ALMs)','Estimate of Logic utilization (ALMs needed)','ALMs: partially or completely used']) and
                            (not args.fit or case.get('internal_timing_passed', False)) for case in cases),
              'fitter': args.fit, 'timing_qualified': False, 'board_tested': False,
              'includes_arithmetic': True, 'includes_machine_core': False,
              'includes_load_conversion': not experimental_only,
              'includes_load_sequencer': not experimental_only,
              'includes_experimental_tangent': args.top == 'tangent_kernel',
              'numeric_FPTAN': args.experimental_fptan,
              'numeric_FPATAN_tiny': args.experimental_fpatan_tiny,
              'numeric_FPATAN_pc64_general': args.experimental_fpatan_pc64_general,
              'numeric_FPATAN_pc64_first_rotation': args.experimental_fpatan_pc64_first_rotation,
              'numeric_FPATAN_pc64_d14': args.experimental_fpatan_pc64_d14,
              'numeric_FPATAN_pc64_vectoring': args.experimental_fpatan_pc64_vectoring,
        'numeric_FPATAN_no_rotation': args.experimental_fpatan_no_rotation,
        'numeric_FPATAN_zero_y': args.experimental_fpatan_zero_y,
        'numeric_FPATAN_signed': args.experimental_fpatan_signed,
        'numeric_FPATAN_raw_special': args.experimental_fpatan_raw_special,
              'numeric_FPATAN_pc64_gap31': args.experimental_fpatan_pc64_gap31,
              'numeric_FPATAN_pc64_table': args.experimental_fpatan_pc64_table,
              'numeric_FPATAN_sub33': args.experimental_fpatan_sub33,
              'numeric_FPATAN_pc64_gap33': args.experimental_fpatan_pc64_gap33,
              'numeric_FBSTP_fractional': args.experimental_fbstp_fractional,
              'numeric_round_c1': args.experimental_round_c1,
              'numeric_logarithm': args.experimental_logarithm,
              'includes_CPU_queue_tracking_and_bus': args.top=='pin_slice', 'numeric_F2XM1': software_words or args.experimental_f2xm1, 'complete_8087_ISA':False, 'tools_sha256':{n:sha(args.quartus_bin/n) for n in ['quartus_map.exe','quartus_fit.exe','quartus_sta.exe']}, 'experimental_f2xm1_pin_profile': args.experimental_f2xm1,
              'note': ('Isolated experimental numerical block; virtual ports and internal timing only.' if experimental_only else 'Standalone current implemented8087 including digital pins/CPU observation/memory arbitration for pin_slice; no host CPU/peripherals or complete ISA. Virtual data ports, no board or physical I/O timing; Device-specific ALM/LE and RAM units must remain separate; Cyclone V device is the MiSTer DE10-Nano target. Internal fit only, not full board integration or native 8/10 MHz scheduling.')}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=result['passed'],top=entity,cases=[dict(device=x['device'],exit_code=x['exit_code'],metrics=x['metrics'],fit_metrics=x.get('fit_metrics'),slack=x.get('internal_slack_ns')) for x in cases])),flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
