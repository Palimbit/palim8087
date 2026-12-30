# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated synthesis/virtual-port fitting; no assembler or programming."""
import argparse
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
    parser.add_argument('--top', choices=['control_slice', 'serial_register_file', 'serial_control_slice', 'load_convert', 'numeric_slice', 'tangent_kernel', 'transcendental_pack'], default='control_slice')
    parser.add_argument('--device', choices=['EP4CE22F17C8', 'EP4CE55F23C8'], action='append',
                        help='Measure only selected device(s); default retains both historical probes')
    parser.add_argument('--fit', action='store_true', help='Fit virtual-port probe and check internal slow/fast timing models')
    args = parser.parse_args()
    args.quartus_bin = args.quartus_bin.resolve()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('output must be inside this project build directory')
    compiler = args.quartus_bin.resolve() / 'quartus_map.exe'
    if not compiler.is_file():
        parser.error('quartus_map.exe not found')
    if args.fit and not all((args.quartus_bin / name).is_file() for name in ['quartus_fit.exe', 'quartus_sta.exe']):
        parser.error('fitter or timing analyzer not found')
    output.mkdir(parents=True, exist_ok=False)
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
        'tangent_kernel': ['rtl/experimental/palim8087_tangent_kernel.sv'],
        'transcendental_pack': ['rtl/palim8087_transcendental_pack.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    }
    sources = source_sets[args.top]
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
            'set_global_assignment -name FAMILY "Cyclone IV E"',
            f'set_global_assignment -name DEVICE {device}',
            f'set_global_assignment -name TOP_LEVEL_ENTITY {entity}',
            'set_global_assignment -name PROJECT_OUTPUT_DIRECTORY reports',
            'set_global_assignment -name NUM_PARALLEL_PROCESSORS 2',
            'set_global_assignment -name SDC_FILE probe.sdc',
            'set_instance_assignment -name GLOBAL_SIGNAL "GLOBAL CLOCK" -to clk',
        ]
        qsf += [f'set_instance_assignment -name VIRTUAL_PIN ON -to {p}' for p in ports if p != 'clk']
        qsf += [f'set_global_assignment -name SYSTEMVERILOG_FILE {Path(s).name}' for s in sources]
        (target / 'probe.qsf').write_text('\n'.join(qsf) + '\n', encoding='ascii')
        # Quartus can append LAST_QUARTUS_VERSION during fit/STA. Preserve
        # the exact submitted recipe as well as the final tool-written file.
        shutil.copyfile(target / 'probe.qsf', target / 'probe-input.qsf')
        # This constraint states an intended service clock, not a measured Fmax.
        (target / 'probe.sdc').write_text('create_clock -name service -period 20.833333 [get_ports clk]\n'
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
                    'Total memory bits', 'M9K blocks', 'Embedded Multiplier 9-bit elements']:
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
            for key in ['Total logic elements', 'Total registers', 'Total block memory bits', 'M9Ks', 'Embedded Multiplier 9-bit elements']:
                match = re.search(r'^; ' + re.escape(key) + r'\s*;\s*([\d,]+)', fit_text, re.M)
                if match:
                    case['fit_metrics'][key] = int(match[1].replace(',', ''))
            case['fit_warnings'] = [{'severity': severity, 'code': int(code), 'message': message.strip()}
                                   for severity, code, message in re.findall(r'^(Critical Warning|Warning) \((\d+)\): ([^\n]+)', fit_text, re.M)]
            ram_mode = re.search(r';\s*M9K\s*;\s*Simple Dual Port\s*;\s*([^;]+)', fit_text)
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
    result = {'kind': 'isolated-virtual-port-fit' if args.fit else 'isolated-synthesis-only', 'top': entity,
              'sources_sha256': source_hashes,
              'runner_sha256': runner_hash, 'tool_sha256': sha(compiler),
              'tool_version': version.stdout.decode(errors='replace').strip(),
              'constraint_service_mhz': 48, 'cases': cases,
              'passed': all(case['exit_code'] == 0 and 'Total logic elements' in case['metrics'] and
                            (not args.fit or case.get('internal_timing_passed', False)) for case in cases),
              'fitter': args.fit, 'timing_qualified': False, 'board_tested': False,
              'includes_arithmetic': args.top == 'numeric_slice', 'includes_machine_core': False,
              'includes_load_conversion': args.top in ['load_convert', 'numeric_slice'],
              'includes_load_sequencer': args.top == 'numeric_slice',
              'includes_experimental_tangent': args.top == 'tangent_kernel',
              'numeric_FPTAN': False,
              'note': 'Virtual data ports; E55 is a resource comparison, not a supported board.'}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
