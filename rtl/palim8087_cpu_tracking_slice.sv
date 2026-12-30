// SPDX-License-Identifier: GPL-3.0-or-later
// Qualified CPU bus/QS observations connected to the shared-memory frontend.
// No raw pin sampler, physical bus master or original latency schedule.
`timescale 1ns/1ps
module palim8087_cpu_tracking_slice #(parameter bit CPU_8088=1'b0,parameter bit PREPARE_WRITES=1'b0,parameter bit PREPARE_HEADER=1'b0,
    parameter bit EXPERIMENTAL_F2XM1=1'b0,
    parameter bit EXPERIMENTAL_FPTAN=1'b0,
    parameter bit EXPERIMENTAL_LOGARITHM=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_TINY=1'b0,
    parameter bit EXPERIMENTAL_FBSTP_FRACTIONAL=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GAP33=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_SUB33=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_TABLE=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GAP31=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GENERAL=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_D14=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_VECTORING=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_NO_ROTATION=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_ZERO_Y=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_SIGNED=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_RAW_SPECIAL=1'b0,
    parameter bit EXPERIMENTAL_ROUND_C1=1'b0)(
    input wire clk,initialize,step_enable,cpu_step,
    input wire cpu_bus_owned,cpu_cycle_start,cpu_cycle_complete,cpu_cycle_error,
    input wire [2:0] cpu_bus_status,
    input wire [19:0] cpu_bus_address,
    input wire cpu_bhe_n,
    input wire [15:0] cpu_bus_read_data,
    input wire [1:0] cpu_queue_status,
    input wire pointer_power_initialize,observation_fault,
    output wire transport_cancelled,
    output wire tracking_faulted,wait_decoded,
    output wire [2:0] tracked_queue_count,
    output wire [19:0] instruction_address,operand_address,
    output wire [10:0] instruction_opcode,
    output wire [2:0] pointer_defined_mask,
    // Shared internal atomic-byte backend for numeric/control/context operands.
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error,memory_preview_valid,
    input wire [15:0] memory_preview_data,
    output wire memory_header_validated,memory_header_rejected,
    output wire memory_faulted,memory_session,memory_last_word,memory_next_read,memory_next_last,memory_next_write,
    output wire [15:0] memory_next_write_data,
    output wire memory_after_next_read,memory_after_next_write,
    output wire [15:0] memory_after_next_write_data,
    input wire cpu_waiting,
    output wire response_valid,
    input wire response_ready,
    output wire [1:0] response_code,
    output wire response_numeric,
    output wire [15:0] response_word,response_defined_mask,
    output wire [5:0] response_exceptions,
    output wire [7:0] response_cycles,
    output wire response_cycles_saturated,
    output wire [2:0] stack_top,
    output wire [15:0] tag_word,control_word,status_word,status_defined_mask,
    output wire busy,interrupt_pin,interrupt_pending,
    // Read-only internal inspection port; no physical CPU interface implied.
    input wire inspect_valid,
    output wire inspect_ready,
    input wire [2:0] inspect_slot,inspect_limb,
    output wire inspect_response_valid,
    input wire inspect_response_ready,
    output wire [15:0] inspect_response_data,
    output wire inspect_response_error
);
    wire capture_fault,tracker_fault,fetch_valid,read_valid;
    wire [19:0] observed_address;
    wire [1:0] observed_lanes;
    wire [15:0] observed_data;
    palim8087_cpu_bus_capture #(.CPU_8088(CPU_8088)) capture(
        .clk(clk),.initialize(initialize),.cpu_step(cpu_step),.cpu_bus_owned(cpu_bus_owned),
        .cycle_start(cpu_cycle_start),.cycle_complete(cpu_cycle_complete),.cycle_error(cpu_cycle_error),
        .bus_status(cpu_bus_status),.queue_status(cpu_queue_status),.bus_address(cpu_bus_address),.bus_bhe_n(cpu_bhe_n),.bus_read_data(cpu_bus_read_data),
        .fetch_valid(fetch_valid),.read_valid(read_valid),.observed_address(observed_address),
        .observed_lanes(observed_lanes),.observed_data(observed_data),.faulted(capture_fault));
    wire command_valid,command_ready,command_memory;
    wire [7:0] command_opcode,command_modrm;
    wire [19:0] command_instruction_address,command_operand_address;
    wire [15:0] command_first_word;
    palim8087_cpu_tracker #(.CPU_8088(CPU_8088)) tracker(
        .clk(clk),.initialize(initialize),.cpu_step(cpu_step),.queue_status(cpu_queue_status),
        .fetch_valid(fetch_valid),.fetch_address(observed_address),.fetch_lanes(observed_lanes),.fetch_data(observed_data),
        .read_valid(read_valid),.read_address(observed_address),.read_lanes(observed_lanes),.read_data(observed_data),
        .command_valid(command_valid),.command_ready(command_ready),.command_opcode(command_opcode),.command_modrm(command_modrm),
        .command_instruction_address(command_instruction_address),.command_operand_address(command_operand_address),
        .command_memory(command_memory),.command_first_word(command_first_word),.wait_decoded(wait_decoded),
        .faulted(tracker_fault),.queue_count(tracked_queue_count));
    assign tracking_faulted=capture_fault || tracker_fault || observation_fault;
    wire core_request_ready;
    wire admitted=command_valid && command_ready;
    assign transport_cancelled=admitted && command_opcode==8'hdb && command_modrm==8'he3;
    assign command_ready=core_request_ready && !tracking_faulted;
    wire load_supported,memory_supported,context_supported,context_load;
    wire control_supported,control_read;
    wire [2:0] unused_load_format,unused_memory_format,unused_control_index;
    wire [3:0] unused_load_bytes,unused_memory_bytes,unused_control_operation;
    wire unused_memory_compare,unused_memory_pop,unused_memory_reverse,unused_context_full,unused_control_write;
    wire [1:0] unused_memory_operation;
    wire [6:0] unused_context_bytes;
    palim8087_load_decode load_decode(.opcode(command_opcode),.modrm_header(command_modrm[7:3]),
        .supported(load_supported),.format(unused_load_format),.operand_bytes(unused_load_bytes));
    palim8087_memory_decode memory_decode(.opcode(command_opcode),.modrm_header(command_modrm[7:3]),
        .supported(memory_supported),.compare_operation(unused_memory_compare),.pop_stack(unused_memory_pop),
        .reverse_operands(unused_memory_reverse),.operation(unused_memory_operation),.format(unused_memory_format),.operand_bytes(unused_memory_bytes));
    palim8087_control_decode control_decode(.opcode(command_opcode),.modrm(command_modrm),.operation(unused_control_operation),
        .supported(control_supported),.memory_read(control_read),.memory_write(unused_control_write),.stack_index(unused_control_index));
    palim8087_context_decode context_decode(.opcode(command_opcode),.modrm_header(command_modrm[7:3]),
        .supported(context_supported),.load_context(context_load),.full_context(unused_context_full),.operand_bytes(unused_context_bytes));
    wire seed_enable=command_memory && (load_supported || memory_supported ||
        (control_supported && control_read) || (context_supported && context_load));
    wire client_valid,client_ready,client_write,client_error;
    wire [19:0] client_address;
    wire [7:0] client_write_data,client_read_data;
    palim8087_cpu_first_word first_word(
        .clk(clk),.initialize(initialize),.command_start(admitted),.command_seed(seed_enable),
        .command_address(command_operand_address),.command_word(command_first_word),
        .client_valid(client_valid),.client_ready(client_ready),.client_write(client_write),.client_address(client_address),
        .client_write_data(client_write_data),.client_read_data(client_read_data),.client_error(client_error),
        .memory_valid(memory_valid),.memory_ready(memory_ready),.memory_write(memory_write),.memory_address(memory_address),
        .memory_write_data(memory_write_data),.memory_read_data(memory_read_data),.memory_error(memory_error));
    palim8087_numeric_memory_slice #(.PREPARE_WRITES(PREPARE_WRITES),.PREPARE_HEADER(PREPARE_HEADER),
        .EXPERIMENTAL_F2XM1(EXPERIMENTAL_F2XM1),
        .EXPERIMENTAL_FPTAN(EXPERIMENTAL_FPTAN),
        .EXPERIMENTAL_LOGARITHM(EXPERIMENTAL_LOGARITHM),
        .EXPERIMENTAL_FPATAN_TINY(EXPERIMENTAL_FPATAN_TINY),
        .EXPERIMENTAL_FPATAN_PC64_GAP33(EXPERIMENTAL_FPATAN_PC64_GAP33),
        .EXPERIMENTAL_FPATAN_SUB33(EXPERIMENTAL_FPATAN_SUB33),
        .EXPERIMENTAL_FPATAN_PC64_TABLE(EXPERIMENTAL_FPATAN_PC64_TABLE),
        .EXPERIMENTAL_FPATAN_PC64_GAP31(EXPERIMENTAL_FPATAN_PC64_GAP31),
        .EXPERIMENTAL_FPATAN_PC64_GENERAL(EXPERIMENTAL_FPATAN_PC64_GENERAL),
        .EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION(EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION),
        .EXPERIMENTAL_FPATAN_PC64_D14(EXPERIMENTAL_FPATAN_PC64_D14),
        .EXPERIMENTAL_FPATAN_PC64_VECTORING(EXPERIMENTAL_FPATAN_PC64_VECTORING),
        .EXPERIMENTAL_FPATAN_NO_ROTATION(EXPERIMENTAL_FPATAN_NO_ROTATION),
        .EXPERIMENTAL_FPATAN_ZERO_Y(EXPERIMENTAL_FPATAN_ZERO_Y),
        .EXPERIMENTAL_FPATAN_SIGNED(EXPERIMENTAL_FPATAN_SIGNED),
        .EXPERIMENTAL_FPATAN_RAW_SPECIAL(EXPERIMENTAL_FPATAN_RAW_SPECIAL),
        .EXPERIMENTAL_ROUND_C1(EXPERIMENTAL_ROUND_C1),
        .EXPERIMENTAL_FBSTP_FRACTIONAL(EXPERIMENTAL_FBSTP_FRACTIONAL)) core(
        .request_valid(command_valid && !tracking_faulted),.request_ready(core_request_ready),
        .request_opcode(command_opcode),.request_modrm(command_modrm),.request_data(80'd0),
        .request_pointer_valid(1'b1),.request_instruction_address(command_instruction_address),.request_operand_address(command_operand_address),
        .memory_valid(client_valid),.memory_ready(client_ready),.memory_write(client_write),.memory_address(client_address),
        .memory_write_data(client_write_data),.memory_read_data(client_read_data),.memory_error(client_error),.*);
endmodule
