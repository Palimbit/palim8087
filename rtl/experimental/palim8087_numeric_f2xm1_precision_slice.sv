// SPDX-License-Identifier: GPL-3.0-or-later
// Explicit opt-in command laboratory; not the production default.
`timescale 1ns/1ps
module palim8087_numeric_f2xm1_precision_slice (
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
    // Ordered 16-bit environment/full-context stream, separate from <=10-byte
    // numeric store packets. Completion follows final transfer and ISA effects.
    output wire context_memory_write_valid,
    input wire context_memory_write_ready,
    output wire [15:0] context_memory_write_data,
    output wire [5:0] context_memory_word_index,
    input wire context_memory_read_valid,
    output wire context_memory_read_ready,
    input wire [15:0] context_memory_read_data,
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
    wire unused_context_byte_valid,unused_context_byte_write;
    wire [19:0] unused_context_byte_address;
    wire [7:0] unused_context_byte_write_data;
    wire unused_next_write,unused_after_next_write;
    wire [15:0] unused_after_next_data;
    wire [15:0] unused_next_data;
    palim8087_numeric_slice #(.EXPERIMENTAL_FPTAN(1'b1),.EXPERIMENTAL_F2XM1(1'b1)) core(
        .context_after_next_write_valid(unused_after_next_write),.context_after_next_write_data(unused_after_next_data),.context_next_write_valid(unused_next_write),.context_next_write_data(unused_next_data),
        .context_byte_valid(unused_context_byte_valid),.context_byte_write(unused_context_byte_write),
        .context_byte_address(unused_context_byte_address),.context_byte_write_data(unused_context_byte_write_data),
        .context_byte_ready(1'b0),.context_byte_read_data(8'd0),.context_byte_error(1'b0),.*);
endmodule
