# SPDX-License-Identifier: GPL-3.0-or-later
"""Run strict Verilator checks on both storage/control candidates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'context_memory_transfer': ['rtl/palim8087_context_memory_transfer.sv','rtl/palim8087_context_transfer.sv','rtl/palim8087_memory_word_port.sv'],
    'memory_word_port': ['rtl/palim8087_memory_word_port.sv'],
    'f2xm1_residual_transfer': ['rtl/experimental/palim8087_f2xm1_residual_transfer.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'f2xm1_reconstruct_words': ['rtl/experimental/palim8087_f2xm1_reconstruct_words.sv'],
    'fptan_software_profile': ['rtl/experimental/palim8087_fptan_software_profile.sv',
        'rtl/palim8087_transcendental_product.sv'],
    'tangent_field_frontend': ['rtl/experimental/palim8087_tangent_field_frontend.sv',
        'rtl/experimental/palim8087_square_x_fields.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/palim8087_transcendental_product.sv'],
    'square_x_fields': ['rtl/experimental/palim8087_square_x_fields.sv'],
    'tangent_finalize': ['rtl/experimental/palim8087_tangent_finalize.sv'],
    'tangent_copy_exit': ['rtl/experimental/palim8087_tangent_copy_exit.sv','rtl/experimental/palim8087_tangent_finalize.sv',
        'rtl/experimental/palim8087_cordic_rotate64_step.sv','rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv',
        'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv',
        'rtl/experimental/palim8087_tangent_frontend.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv'],
    'temporary64': ['rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'cordic_rotate64_step': ['rtl/experimental/palim8087_cordic_rotate64_step.sv','rtl/palim8087_temporary64.sv',
        'rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv'],
    'tangent64': ['rtl/experimental/palim8087_tangent64.sv','rtl/experimental/palim8087_cordic_rotate64_step.sv',
        'rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv',
        'rtl/experimental/palim8087_tangent_frontend.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv'],
    'cordic_inverse_grs': ['rtl/experimental/palim8087_cordic_inverse_grs.sv','rtl/experimental/palim8087_cordic_rotate_step.sv',
        'rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv'],
    'grs_add': ['rtl/palim8087_grs_add.sv'],
    'cordic_rotate_step': ['rtl/experimental/palim8087_cordic_rotate_step.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv'],
    'grs_shift': ['rtl/palim8087_grs_shift.sv'],
    'cordic_inverse_interval': ['rtl/experimental/palim8087_cordic_inverse_interval.sv'],
    'cordic_reduce': ['rtl/experimental/palim8087_cordic_reduce.sv'],
    'tangent_frontend': ['rtl/experimental/palim8087_tangent_frontend.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv',
        'rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'tangent_seed': ['rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv'],
    'transcendental_product': ['rtl/palim8087_transcendental_product.sv'],
    'transcendental_pack': ['rtl/palim8087_transcendental_pack.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'tangent_kernel': ['rtl/experimental/palim8087_tangent_kernel.sv'],
    'pointer_state': ['rtl/palim8087_pointer_state.sv'],
    'context_decode': ['rtl/palim8087_context_decode.sv'],
    'context_header_check': ['rtl/palim8087_context_header_check.sv'],
    'context_slice': ['rtl/palim8087_context_header_check.sv', 'rtl/palim8087_context_slice.sv', 'rtl/palim8087_context_transfer.sv',
                      'rtl/palim8087_environment_codec.sv', 'rtl/palim8087_serial_control_slice.sv',
                      'rtl/palim8087_serial_register_file.sv', 'rtl/palim8087_control_state.sv',
                      'rtl/palim8087_control_decode.sv'],
    'environment_codec': ['rtl/palim8087_environment_codec.sv'],
    'context_transfer': ['rtl/palim8087_context_transfer.sv'],
    'control_slice': ['rtl/palim8087_control_slice.sv', 'rtl/palim8087_control_state.sv',
                      'rtl/palim8087_control_decode.sv', 'rtl/palim8087_register_file.sv'],
    'serial_register_file': ['rtl/palim8087_serial_register_file.sv'],
    'serial_control_slice': ['rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_control_state.sv',
                             'rtl/palim8087_control_decode.sv', 'rtl/palim8087_serial_register_file.sv'],
    'load_convert': ['rtl/palim8087_load_convert.sv'],
    'arithmetic': ['rtl/palim8087_arithmetic.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'store_convert': ['rtl/palim8087_store_convert.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'sqrt': ['rtl/palim8087_sqrt.sv', 'rtl/palim8087_transfer_decode.sv', 'rtl/palim8087_compare.sv', 'rtl/palim8087_compare_decode.sv', 'rtl/palim8087_memory_decode.sv', 'rtl/palim8087_extract.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'remainder': ['rtl/palim8087_remainder.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'scale_round': ['rtl/palim8087_scale_round.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'],
    'extract': ['rtl/palim8087_extract.sv'],
    'compare': ['rtl/palim8087_compare.sv'],
    'fpatan_pc64_general': ['rtl/palim8087_fpatan_pc64_general.sv'],
    'numeric_slice': ['rtl/palim8087_context_header_check.sv', 'rtl/palim8087_numeric_slice.sv', 'rtl/palim8087_fpatan_pc64_general.sv', 'rtl/palim8087_load_convert.sv',
                      'rtl/palim8087_context_slice.sv', 'rtl/palim8087_context_transfer.sv', 'rtl/palim8087_environment_codec.sv', 'rtl/palim8087_context_decode.sv', 'rtl/palim8087_pointer_state.sv',
                      'rtl/palim8087_remainder.sv', 'rtl/palim8087_scale_round.sv', 'rtl/palim8087_store_convert.sv', 'rtl/palim8087_store_decode.sv', 'rtl/palim8087_sqrt.sv', 'rtl/palim8087_transfer_decode.sv', 'rtl/palim8087_compare.sv', 'rtl/palim8087_compare_decode.sv', 'rtl/palim8087_memory_decode.sv', 'rtl/palim8087_extract.sv',
                      'rtl/palim8087_arithmetic.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv', 'rtl/palim8087_arithmetic_decode.sv', 'rtl/palim8087_arithmetic_special.sv',
                      'rtl/palim8087_load_decode.sv', 'rtl/palim8087_serial_control_slice.sv',
                      'rtl/palim8087_control_state.sv', 'rtl/palim8087_control_decode.sv',
                      'rtl/palim8087_serial_register_file.sv'],
}

CASES['numeric_context_memory_slice']=['rtl/palim8087_numeric_context_memory_slice.sv',
    'rtl/palim8087_context_memory_transfer.sv','rtl/palim8087_memory_word_port.sv',*CASES['numeric_slice']]

CASES['operand_memory_transfer']=['rtl/palim8087_operand_memory_transfer.sv','rtl/palim8087_memory_word_port.sv']
CASES['memory_arbiter']=['rtl/palim8087_memory_arbiter.sv']
CASES['numeric_memory_slice']=['rtl/palim8087_numeric_memory_slice.sv','rtl/palim8087_operand_memory_transfer.sv',
    'rtl/palim8087_memory_arbiter.sv',*CASES['numeric_context_memory_slice'][1:]]

CASES['cpu_bus_capture']=['rtl/palim8087_cpu_bus_capture.sv']
CASES['cpu_tracker']=['rtl/palim8087_cpu_tracker.sv']
CASES['cpu_first_word']=['rtl/palim8087_cpu_first_word.sv']
CASES['cpu_tracking_slice']=['rtl/palim8087_cpu_tracking_slice.sv',*CASES['cpu_bus_capture'],
    *CASES['cpu_tracker'],*CASES['cpu_first_word'],*CASES['numeric_memory_slice']]

CASES['cpu_pin_sampler']=['rtl/palim8087_cpu_pin_sampler.sv']
CASES['rqgt']=['rtl/palim8087_rqgt.sv']
CASES['pin_word_master']=['rtl/palim8087_pin_word_master.sv']
CASES['pin_word_bridge']=['rtl/palim8087_pin_word_bridge.sv']
CASES['pin_odd_bridge']=['rtl/palim8087_pin_odd_bridge.sv']
CASES['pin_burst_bridge']=['rtl/palim8087_pin_burst_bridge.sv',*CASES['pin_word_bridge'],*CASES['pin_odd_bridge']]
CASES['pin_slice']=['rtl/palim8087_pin_slice.sv',*CASES['cpu_pin_sampler'],*CASES['rqgt'],
    *CASES['pin_word_master'],*CASES['pin_burst_bridge'],*CASES['cpu_tracking_slice']]

# Explicitly opt-in command laboratory; the ordinary numeric_slice stays default-off.
CASES['numeric_fptan_slice'] = ['rtl/experimental/palim8087_numeric_fptan_slice.sv',
    'rtl/palim8087_logarithm.sv',*CASES['numeric_slice']]
CASES['f2xm1_tiny_envelope'] = ['rtl/experimental/palim8087_f2xm1_tiny_envelope.sv',
    'rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']

CASES['numeric_transcendental_slice'] = ['rtl/experimental/palim8087_numeric_transcendental_slice.sv',
    *CASES['numeric_fptan_slice'][1:]]

CASES['f2xm1_tiny_precision_envelope'] = ['rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv',
    'rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']
CASES['numeric_f2xm1_precision_slice'] = ['rtl/experimental/palim8087_numeric_f2xm1_precision_slice.sv',
    *CASES['numeric_transcendental_slice'][1:]]

CASES['exponential_reduce']=['rtl/experimental/palim8087_exponential_reduce.sv']

CASES['f2xm1_seed_pair']=['rtl/experimental/palim8087_f2xm1_seed_pair.sv',
    'rtl/experimental/palim8087_f2xm1_residual_transfer.sv','rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']
CASES['f2xm1_reciprocal_words']=['rtl/experimental/palim8087_f2xm1_reciprocal_words.sv',
    *CASES['f2xm1_seed_pair'],'rtl/experimental/palim8087_exponential_reduce.sv',
    'rtl/experimental/palim8087_f2xm1_reconstruct_words.sv']

CASES['f2xm1_software_words'] = ['rtl/experimental/palim8087_f2xm1_software_words.sv',
    'rtl/experimental/palim8087_exponential_reduce.sv']
CASES['logarithm'] = ['rtl/palim8087_logarithm.sv']
CASES['f2xm1_quotient']=['rtl/experimental/palim8087_f2xm1_quotient.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']
CASES['f2xm1_quotient_pair']=['rtl/experimental/palim8087_f2xm1_quotient_pair.sv',*CASES['f2xm1_quotient']]
CASES['f2xm1_word_result']=['rtl/experimental/palim8087_f2xm1_word_result.sv',
    *CASES['f2xm1_reciprocal_words'],*CASES['f2xm1_quotient_pair'][:-2]]

CASES['f2xm1_reciprocal_seed']=['rtl/experimental/palim8087_f2xm1_reciprocal_seed.sv',
    'rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']


CASES['pin_slice_logarithm'] = [*CASES['pin_slice'], *CASES['logarithm']]
CASES['pin_slice_f2xm1'] = [*CASES['pin_slice'], *CASES['logarithm']]
CASES['pin_slice_fptan'] = [*CASES['pin_slice'], *CASES['logarithm']]
CASES['pin_slice_fpatan'] = [*CASES['pin_slice'], *CASES['logarithm']]
CASES['logarithm_arctangent'] = [*CASES['logarithm']]
CONFIGURED_CASES = {
    'pin_slice_logarithm': ('pin_slice', ["-GEXPERIMENTAL_LOGARITHM=1'b1"]),
    'pin_slice_f2xm1': ('pin_slice', ["-GEXPERIMENTAL_F2XM1=1'b1"]),
    'pin_slice_fptan': ('pin_slice', ["-GEXPERIMENTAL_FPTAN=1'b1"]),
    'pin_slice_fpatan': ('pin_slice', ["-GEXPERIMENTAL_FPATAN_PC64_GENERAL=1'b1", "-GEXPERIMENTAL_FPATAN_PC64_VECTORING=1'b1",
                                       "-GEXPERIMENTAL_FPATAN_NO_ROTATION=1'b1"]),
    'logarithm_arctangent': ('logarithm', ["-GENABLE_ARCTANGENT=1'b1", "-GENABLE_VECTORING=1'b1", "-GENABLE_EQUAL=1'b1"]),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_optional_parameter_config(output):
    """Verilator waiver file for the older checkers. The logarithm parameters it
    once silenced are gone; the file stays so that their commands are unchanged."""
    config = output / 'optional-parameters.vlt'
    config.write_text("`verilator_config\n", encoding='ascii', newline='\n')
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verilator-bin', type=Path, required=True)
    parser.add_argument('--runtime-bin', type=Path, action='append', default=[])
    parser.add_argument('--output', type=Path, default=ROOT / 'build/lint')
    args = parser.parse_args()
    compiler = args.verilator_bin.resolve() / ('verilator_bin.exe' if os.name == 'nt' else 'verilator')
    if not compiler.is_file():
        parser.error('Verilator executable not found')
    output = args.output.resolve()
    if not is_build_output(output, ROOT):
        parser.error('output must be inside project build directory')
    output.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env['PATH'] = os.pathsep.join([str(p.resolve()) for p in args.runtime_bin] + [env.get('PATH', '')])
    verilator_root = compiler.parent.parent / 'share/verilator'
    if verilator_root.is_dir():
        env['VERILATOR_ROOT'] = str(verilator_root)
    sources = sorted({s for files in CASES.values() for s in files})
    result = {'sources_sha256': {s: sha(ROOT / s) for s in sources},
              'storage_helper_sha256': sha(ROOT/'tools/build_storage.py'), 'runner_sha256': sha(Path(__file__)), 'tool_sha256': sha(compiler),
              'steps': [], 'passed': False,
              'note': 'Local UNUSEDPARAM waivers cover the Quartus RAM_STYLE attribute.'}
    for case, files in CASES.items():
        top, parameters = CONFIGURED_CASES.get(case, (case, []))
        command = [str(compiler), '--lint-only', '-Wall', '--top-module', 'palim8087_' + top,
                   *parameters,
                   *[str(ROOT / s) for s in files]]
        run = subprocess.run(command, env=env, capture_output=True, timeout=60)
        log = output / (case + '.log')
        log.write_bytes(run.stdout + run.stderr)
        result['steps'].append({'case': case, 'command': command, 'exit_code': run.returncode, 'log_sha256': sha(log)})
    result['passed'] = all(s['exit_code'] == 0 for s in result['steps'])
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'passed': result['passed'], 'output': str(output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
