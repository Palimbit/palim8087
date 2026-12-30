// SPDX-License-Identifier: GPL-3.0-or-later
// Compact composition of the documented control subset and limb RAM store.
// Internal normalized interface only; not a pin-compatible complete 8087.
`timescale 1ns/1ps
module palim8087_serial_control_slice (
    input wire clk, initialize, step_enable,
    input wire command_commit,
    input wire [7:0] opcode, modrm,
    input wire [15:0] operand_word,
    input wire cpu_waiting,
    output wire command_supported, memory_read, memory_write,
    output wire [15:0] store_word, store_defined_mask,
    input wire payload_valid,
    output wire payload_ready,
    input wire payload_write,
    input wire [2:0] payload_slot, payload_limb,
    input wire [15:0] payload_data,
    output wire payload_response_valid,
    input wire payload_response_ready,
    output wire [15:0] payload_response_data,
    output wire payload_response_error,
    input wire neu_valid,
    output wire neu_ready,
    input wire neu_tag_write, neu_top_write,
    input wire [2:0] neu_tag_index, neu_top_next,
    input wire [1:0] neu_tag_data,
    input wire [5:0] neu_exception_set,
    input wire neu_busy_set, neu_busy_clear,
    input wire [3:0] neu_condition_write_mask, neu_condition_invalidate_mask, neu_condition_data,
    input wire [3:0] neu_condition_unknown_mask,
    // Bounded normalized metadata publisher, not FLDENV/FRSTOR decoding.
    input wire context_restore_valid,
    output wire context_restore_ready,context_restore_supported,
    input wire [15:0] context_control,context_status,context_tags,
    input wire [3:0] context_condition_mask,
    output wire [2:0] stack_top,
    output wire [15:0] tag_word, control_word, status_word, status_defined_mask,
    output wire busy, interrupt_pin, interrupt_pending, execution_active
);
    wire [3:0] decoded_operation;
    wire [2:0] stack_index;
    wire [15:0] control_defined_mask;
    wire commit_command=step_enable && command_commit && command_supported && !initialize;
    wire restore_requested=step_enable && !initialize && !commit_command && context_restore_valid;
    wire restored_pending=|(context_status[5:0] & ~context_control[5:0]);
    assign context_restore_supported=!context_status[6] &&
        ((!context_status[15] && !context_status[7]) ||
         (context_status[15] && context_status[7] && restored_pending));
    assign context_restore_ready=step_enable && !initialize && !commit_command && !payload_response_valid;
    wire commit_restore=restore_requested && context_restore_ready && context_restore_supported;
    wire [3:0] operation=commit_command ? decoded_operation : commit_restore ? 4'd12 : 4'd0;
    assign neu_ready=step_enable && !initialize && !commit_command && !restore_requested;
    wire commit_neu=neu_valid && neu_ready;
    // Keep cancellation independent of the RAM-response/restore-ready path.
    wire reset_stack=initialize || (commit_command && decoded_operation==1);
    wire rotate_stack=operation==9 || operation==10;
    wire free_stack=operation==11;
    wire [2:0] free_index=stack_top + stack_index;
    wire [2:0] next_top=operation==9 ? stack_top+3'd1 :
                        operation==10 ? stack_top-3'd1 : neu_top_next;
    wire ram_request_ready;
    assign payload_ready=ram_request_ready && !commit_command && !restore_requested;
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
        .operation(operation),.operand_word(commit_restore ? context_control : operand_word),.stack_top(stack_top),
        .restore_status_word(context_status),.restore_condition_mask(context_condition_mask),
        .exception_set(commit_neu ? neu_exception_set : 6'd0),
        .busy_set(commit_neu && neu_busy_set),.busy_clear(commit_neu && neu_busy_clear),
        .condition_write_mask(commit_neu ? neu_condition_write_mask : 4'd0),
        .condition_invalidate_mask(commit_neu ? neu_condition_invalidate_mask : 4'd0),
        .condition_unknown_mask(commit_neu ? neu_condition_unknown_mask : 4'd0),
        .condition_data(neu_condition_data),.cpu_waiting(cpu_waiting),
        .control_word(control_word),.control_defined_mask(control_defined_mask),
        .status_word(status_word),.status_defined_mask(status_defined_mask),
        .busy(busy),.interrupt_pin(interrupt_pin),.interrupt_pending(interrupt_pending),.execution_active(execution_active));
    palim8087_serial_register_file stack_bank(
        .clk(clk),.initialize(reset_stack),.step_enable(step_enable),
        .request_valid(payload_valid && !commit_command && !restore_requested),.request_ready(ram_request_ready),
        .request_write(payload_write),.request_slot(payload_slot),.request_limb(payload_limb),
        .request_data(payload_data),.response_valid(payload_response_valid),
        .response_ready(payload_response_ready),.response_data(payload_response_data),
        .response_error(payload_response_error),
        .state_commit(rotate_stack || free_stack || commit_neu),
        .top_write(rotate_stack || (commit_neu && neu_top_write)),.top_next(next_top),
        .tag_write(free_stack || (commit_neu && neu_tag_write)),
        .tag_index(free_stack ? free_index : neu_tag_index),
        .tag_data(free_stack ? 2'b11 : neu_tag_data),
        .context_restore(commit_restore),.context_top(context_status[13:11]),.context_tags(context_tags),
        .stack_top(stack_top),.tag_word(tag_word));
endmodule
