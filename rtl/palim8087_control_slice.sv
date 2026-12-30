// SPDX-License-Identifier: GPL-3.0-or-later
// Composed control/storage slice with an internal atomic-commit interface.
// No CPU queue tracking, bus master, numerical execution or latency model.
`timescale 1ns/1ps
module palim8087_control_slice (
    input wire clk, initialize, step_enable,
    input wire command_commit,
    input wire [7:0] opcode, modrm,
    input wire [15:0] operand_word,
    input wire cpu_waiting,
    output wire command_supported, memory_read, memory_write,
    output wire [15:0] store_word, store_defined_mask,
    // Future numerical unit commits are accepted only on neu_ready.
    input wire neu_valid,
    output wire neu_ready,
    input wire neu_data_write, neu_tag_write, neu_top_write,
    input wire [2:0] neu_write_index, neu_top_next,
    input wire [79:0] neu_write_data,
    input wire [1:0] neu_write_tag,
    input wire [5:0] neu_exception_set,
    input wire neu_busy_set, neu_busy_clear,
    input wire [3:0] neu_condition_write_mask, neu_condition_invalidate_mask, neu_condition_data,
    input wire [3:0] neu_condition_unknown_mask,
    input wire [2:0] read_a_index, read_b_index,
    output wire [79:0] read_a_data, read_b_data,
    output wire [1:0] read_a_tag, read_b_tag,
    output wire [2:0] stack_top,
    output wire [15:0] tag_word, control_word, status_word, status_defined_mask,
    output wire busy, interrupt_pin, interrupt_pending, execution_active
);
    wire [3:0] decoded_operation;
    wire [2:0] stack_index;
    wire [15:0] control_defined_mask;
    wire commit_command=step_enable && command_commit && command_supported && !initialize;
    wire [3:0] operation=commit_command ? decoded_operation : 4'd0;
    // A deterministic serialization boundary, not original 8087 CU/NEU timing.
    assign neu_ready=step_enable && !initialize && !commit_command;
    wire commit_neu=neu_valid && neu_ready;
    wire reset_stack=initialize || operation==1;
    wire rotate_stack=operation==9 || operation==10;
    wire free_stack=operation==11;
    wire [2:0] free_index=stack_top + stack_index;
    wire [2:0] next_top=operation==9 ? stack_top+3'd1 :
                        operation==10 ? stack_top-3'd1 : neu_top_next;
    assign store_word=decoded_operation==6 ? control_word :
                      decoded_operation==7 ? status_word : 16'd0;
    assign store_defined_mask=decoded_operation==6 ? control_defined_mask :
                              decoded_operation==7 ? status_defined_mask : 16'd0;
    palim8087_control_decode decode(
        .opcode(opcode),.modrm(modrm),.operation(decoded_operation),
        .supported(command_supported),.memory_read(memory_read),
        .memory_write(memory_write),.stack_index(stack_index));
    palim8087_control_state state_bank(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .operation(operation),.operand_word(operand_word),.stack_top(stack_top),
        .restore_status_word(16'd0),.restore_condition_mask(4'd0),
        .exception_set(commit_neu ? neu_exception_set : 6'd0),
        .busy_set(commit_neu && neu_busy_set),.busy_clear(commit_neu && neu_busy_clear),
        .condition_write_mask(commit_neu ? neu_condition_write_mask : 4'd0),
        .condition_invalidate_mask(commit_neu ? neu_condition_invalidate_mask : 4'd0),
        .condition_unknown_mask(commit_neu ? neu_condition_unknown_mask : 4'd0),
        .condition_data(neu_condition_data),.cpu_waiting(cpu_waiting),
        .control_word(control_word),.control_defined_mask(control_defined_mask),
        .status_word(status_word),.status_defined_mask(status_defined_mask),
        .busy(busy),.interrupt_pin(interrupt_pin),.interrupt_pending(interrupt_pending),.execution_active(execution_active));
    palim8087_register_file stack_bank(
        .clk(clk),.initialize(reset_stack),
        .commit_enable(step_enable && (rotate_stack || free_stack || commit_neu)),
        .top_write(rotate_stack || (commit_neu && neu_top_write)),.top_next(next_top),
        .data_write(commit_neu && neu_data_write),
        .tag_write(free_stack || (commit_neu && neu_tag_write)),
        .physical_write_index(free_stack ? free_index : neu_write_index),
        .write_data(neu_write_data),.write_tag(free_stack ? 2'b11 : neu_write_tag),
        .read_a_index(read_a_index),.read_b_index(read_b_index),
        .read_a_data(read_a_data),.read_b_data(read_b_data),
        .read_a_tag(read_a_tag),.read_b_tag(read_b_tag),
        .stack_top(stack_top),.tag_word(tag_word));
endmodule
