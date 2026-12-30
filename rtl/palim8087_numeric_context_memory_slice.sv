// SPDX-License-Identifier: GPL-3.0-or-later
// Numeric command laboratory with context byte transport enabled.
// No CPU queue tracking, operand bus collection or original latency schedule.
`timescale 1ns/1ps
module palim8087_numeric_context_memory_slice (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [7:0] request_opcode,request_modrm,
    input wire [79:0] request_data,
    // Address metadata supplied by the future CPU tracker. A false valid bit
    // invalidates IP/opcode knowledge for accepted NEU work, not its execution.
    input wire pointer_power_initialize,request_pointer_valid,
    input wire [19:0] request_instruction_address,request_operand_address,
    output wire [19:0] instruction_address,operand_address,
    output wire [10:0] instruction_opcode,
    output wire [2:0] pointer_defined_mask,
    // Internal atomic-byte backend for context instructions only.
    output wire context_byte_valid,
    input wire context_byte_ready,
    output wire context_byte_write,
    output wire [19:0] context_byte_address,
    output wire [7:0] context_byte_write_data,
    input wire [7:0] context_byte_read_data,
    input wire context_byte_error,
    output wire context_faulted,
    input wire cpu_waiting,
    output wire response_valid,
    input wire response_ready,
    output wire [1:0] response_code,
    output wire response_numeric,
    output wire [15:0] response_word,response_defined_mask,
    output wire [5:0] response_exceptions,
    output wire [7:0] response_cycles,
    output wire response_cycles_saturated,
    // A store packet is accepted atomically by the normalized memory sink.
    // The physical CPU adapter must perform/guarantee that write on handshake.
    output wire response_memory_write,
    output wire [79:0] response_memory_data,
    output wire [3:0] response_memory_bytes,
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
    wire unused_context_write_valid,unused_context_read_ready;
    wire [15:0] unused_context_write_data;
    wire [5:0] unused_context_word_index;
    wire unused_next_write,unused_after_next_write;
    wire [15:0] unused_after_next_data;
    wire [15:0] unused_next_data;
    palim8087_numeric_slice #(.CONTEXT_BYTE_MEMORY(1'b1)) core(
        .context_after_next_write_valid(unused_after_next_write),.context_after_next_write_data(unused_after_next_data),.context_next_write_valid(unused_next_write),.context_next_write_data(unused_next_data),
        .context_memory_write_valid(unused_context_write_valid),.context_memory_write_ready(1'b0),
        .context_memory_write_data(unused_context_write_data),.context_memory_word_index(unused_context_word_index),
        .context_memory_read_valid(1'b0),.context_memory_read_ready(unused_context_read_ready),.context_memory_read_data(16'd0),.*);
endmodule
