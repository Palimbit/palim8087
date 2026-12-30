// SPDX-License-Identifier: GPL-3.0-or-later
// Exclusive normalized context transport + compact architectural metadata.
// No CPU bus/ISA sequencing, pointer tracking or post-save effects implied.
`timescale 1ns/1ps
module palim8087_context_slice #(parameter bit CONTEXT_BYTE_MEMORY=1'b0,parameter bit PREPARE_WRITES=1'b0) (
    input wire clk,initialize,step_enable,
    input wire command_commit,
    output wire command_ready,
    input wire [7:0] opcode,modrm,
    input wire [15:0] operand_word,
    input wire cpu_waiting,
    output wire command_supported,memory_read,memory_write,
    output wire [15:0] store_word,store_defined_mask,
    input wire payload_valid,
    output wire payload_ready,
    input wire payload_write,
    input wire [2:0] payload_slot,payload_limb,
    input wire [15:0] payload_data,
    output wire payload_response_valid,
    input wire payload_response_ready,
    output wire [15:0] payload_response_data,
    output wire payload_response_error,
    input wire neu_valid,
    output wire neu_ready,
    input wire neu_tag_write,neu_top_write,
    input wire [2:0] neu_tag_index,neu_top_next,
    input wire [1:0] neu_tag_data,
    input wire [5:0] neu_exception_set,
    input wire neu_busy_set,neu_busy_clear,
    input wire [3:0] neu_condition_write_mask,neu_condition_invalidate_mask,neu_condition_data,neu_condition_unknown_mask,
    input wire context_request_valid,
    output wire context_request_ready,
    input wire context_request_load,context_request_full,
    input wire [19:0] context_instruction_address,context_operand_address,
    input wire [10:0] context_instruction_opcode,
    input wire [3:0] context_condition_mask,
    output wire context_memory_write_valid,
    input wire context_memory_write_ready,
    output wire [15:0] context_memory_write_data,
    output wire [5:0] context_memory_word_index,
    input wire context_memory_read_valid,
    output wire context_memory_read_ready,
    input wire [15:0] context_memory_read_data,
    // Physical transfer base is separate from pointers encoded in the image.
    input wire [19:0] context_memory_base,
    output wire context_next_write_valid,
    output wire [15:0] context_next_write_data,
    output wire context_after_next_write_valid,
    output wire [15:0] context_after_next_write_data,
    output wire context_byte_valid,
    input wire context_byte_ready,
    output wire context_byte_write,
    output wire [19:0] context_byte_address,
    output wire [7:0] context_byte_write_data,
    input wire [7:0] context_byte_read_data,
    input wire context_byte_error,
    output wire context_response_valid,
    input wire context_response_ready,
    output wire context_response_error,context_response_rejected,
    output wire context_working,context_save_committed,context_full,
    output reg context_faulted,
    // Accepted-restore event for a future pointer bank. No pointer storage here.
    output wire restored_pointer_valid,
    output wire [19:0] restored_instruction_address,restored_operand_address,
    output wire [10:0] restored_instruction_opcode,
    output wire [2:0] stack_top,
    output wire [15:0] tag_word,control_word,status_word,status_defined_mask,
    output wire busy,interrupt_pin,interrupt_pending,execution_active
);
    wire bank_payload_ready,bank_response_valid,bank_response_error,bank_neu_ready;
    wire [15:0] bank_response_data;
    wire engine_ready,engine_register_valid,engine_register_write,engine_register_response_ready;
    wire [2:0] engine_slot,engine_limb;
    wire [15:0] engine_data;
    wire restore_valid,restore_ready,unused_restore_supported,unused_header_valid;
    wire byte_faulted;
    wire [111:0] snapshot_environment,restored_environment;
    wire [15:0] restored_control,restored_status,restored_tags;
    wire [12:0] reserved_image_bits;
    wire header_supported;
    palim8087_context_header_check header_check(.control_word(restored_control),.status_word(restored_status),
        .reserved_bits(reserved_image_bits),.supported(header_supported));
    // A save serializes current state, including sticky IR after FLDCW masks
    // all recorded exceptions. Restore admission is a separate bounded policy.
    wire save_supported=!interrupt_pending || context_request_full;
    reg [3:0] saved_condition_mask;
    wire initialize_command=opcode==8'hdb && modrm==8'he3;
    assign command_ready=step_enable && !initialize && command_supported && ((!context_working && !context_faulted) || initialize_command);
    wire commit_command=command_commit && command_ready;
    wire cancel=initialize || (commit_command && initialize_command);
    // A prior RAM reply and a committing CU/NEU event belong to the old owner.
    wire context_gate=!commit_command && !neu_valid && !bank_response_valid && !context_faulted && !execution_active;
    assign context_request_ready=engine_ready && context_gate;
    wire context_begin=context_request_valid && context_request_ready;
    assign payload_ready=bank_payload_ready && !context_working && !context_begin && !context_faulted;
    assign payload_response_valid=bank_response_valid && !context_working && !context_faulted;
    assign payload_response_data=bank_response_data;
    assign payload_response_error=bank_response_error;
    assign neu_ready=bank_neu_ready && !context_working && !context_begin && !context_faulted;
    assign restored_pointer_valid=restore_valid && restore_ready && header_supported && !commit_command;

    always @(posedge clk) begin
        if (cancel) begin saved_condition_mask<=0;context_faulted<=0;end
        else begin
            if (context_begin) saved_condition_mask<=context_condition_mask;
            if (byte_faulted || (context_response_valid && context_response_error && !context_response_rejected)) context_faulted<=1;
        end
    end
    palim8087_environment_codec codec(
        .control_word(control_word),.status_word(status_word),.tag_word(tag_word),
        .instruction_address(context_instruction_address),.operand_address(context_operand_address),
        .instruction_opcode(context_instruction_opcode),.packed_environment(snapshot_environment),
        .memory_environment(restored_environment),.restored_control(restored_control),
        .restored_status(restored_status),.restored_tags(restored_tags),
        .restored_instruction_address(restored_instruction_address),.restored_operand_address(restored_operand_address),
        .restored_opcode(restored_instruction_opcode),.ignored_reserved(reserved_image_bits));
    generate if(CONTEXT_BYTE_MEMORY)begin: byte_backend
        wire unused_word_inputs=context_memory_write_ready ^ context_memory_read_valid ^ (|context_memory_read_data);
        assign context_memory_write_valid=1'b0;
        assign context_memory_write_data=16'd0;
        assign context_memory_word_index=6'd0;
        assign context_memory_read_ready=1'b0;
    palim8087_context_memory_transfer #(.PREPARE_WRITES(PREPARE_WRITES)) transfer(
        .next_write_valid(context_next_write_valid),.next_write_data(context_next_write_data),
        .after_next_write_valid(context_after_next_write_valid),.after_next_write_data(context_after_next_write_data),
        .clk(clk),.initialize(cancel),.step_enable(step_enable),
        .request_valid(context_request_valid && context_gate),.request_ready(engine_ready),
        .request_load(context_request_load),.request_full(context_request_full),.request_environment(snapshot_environment),
        // Pending FNSAVE is documented. Pending FNSTENV's IR-clear behavior
        // conflicts with the selected sticky-IR profile: reject before writes.
        .request_supported(context_request_load || save_supported),
        .request_base(context_memory_base),.memory_valid(context_byte_valid),.memory_ready(context_byte_ready),
        .memory_write(context_byte_write),.memory_address(context_byte_address),.memory_write_data(context_byte_write_data),
        .memory_read_data(context_byte_read_data),.memory_error(context_byte_error),.memory_faulted(byte_faulted),
        .register_request_valid(engine_register_valid),.register_request_ready(bank_payload_ready),
        .register_request_write(engine_register_write),.register_slot(engine_slot),.register_limb(engine_limb),.register_write_data(engine_data),
        .register_response_valid(bank_response_valid && context_working),.register_response_ready(engine_register_response_ready),
        .register_read_data(bank_response_data),.register_response_error(bank_response_error),
        .header_valid(unused_header_valid),.header_ready(1'b1),.header_supported(header_supported),
        .restore_valid(restore_valid),.restore_ready(restore_ready && !commit_command),.restored_environment(restored_environment),
        .save_committed(context_save_committed),.context_full(context_full),
        .response_valid(context_response_valid),.response_ready(context_response_ready),
        .response_error(context_response_error),.response_rejected(context_response_rejected),.working(context_working));
    end else begin: word_backend
        wire unused_byte_inputs=(|context_memory_base) ^ context_byte_ready ^ (|context_byte_read_data) ^ context_byte_error;
        assign context_byte_valid=1'b0;
        assign context_byte_write=1'b0;
        assign context_byte_address=20'd0;
        assign context_byte_write_data=8'd0;
        assign byte_faulted=1'b0;
    palim8087_context_transfer #(.PREPARE_WRITES(PREPARE_WRITES)) transfer(
        .next_write_valid(context_next_write_valid),.next_write_data(context_next_write_data),
        .after_next_write_valid(context_after_next_write_valid),.after_next_write_data(context_after_next_write_data),
        .clk(clk),.initialize(cancel),.step_enable(step_enable),
        .request_valid(context_request_valid && context_gate),.request_ready(engine_ready),
        .request_load(context_request_load),.request_full(context_request_full),.request_environment(snapshot_environment),
        // Pending FNSAVE is documented. Pending FNSTENV's IR-clear behavior
        // conflicts with the selected sticky-IR profile: reject before writes.
        .request_supported(context_request_load || save_supported),
        .memory_write_valid(context_memory_write_valid),.memory_write_ready(context_memory_write_ready),
        .memory_write_data(context_memory_write_data),.memory_word_index(context_memory_word_index),
        .memory_read_valid(context_memory_read_valid),.memory_read_ready(context_memory_read_ready),.memory_read_data(context_memory_read_data),
        .register_request_valid(engine_register_valid),.register_request_ready(bank_payload_ready),
        .register_request_write(engine_register_write),.register_slot(engine_slot),.register_limb(engine_limb),.register_write_data(engine_data),
        .register_response_valid(bank_response_valid && context_working),.register_response_ready(engine_register_response_ready),
        .register_read_data(bank_response_data),.register_response_error(bank_response_error),
        .header_valid(unused_header_valid),.header_ready(1'b1),.header_supported(header_supported),
        .restore_valid(restore_valid),.restore_ready(restore_ready && !commit_command),.restored_environment(restored_environment),
        .save_committed(context_save_committed),.context_full(context_full),
        .response_valid(context_response_valid),.response_ready(context_response_ready),
        .response_error(context_response_error),.response_rejected(context_response_rejected),.working(context_working));
    end endgenerate
    palim8087_serial_control_slice banks(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .command_commit(commit_command),.opcode(opcode),.modrm(modrm),.operand_word(operand_word),.cpu_waiting(cpu_waiting),
        .command_supported(command_supported),.memory_read(memory_read),.memory_write(memory_write),
        .store_word(store_word),.store_defined_mask(store_defined_mask),
        .payload_valid(context_working ? engine_register_valid : (payload_valid && !context_begin && !context_faulted)),
        .payload_ready(bank_payload_ready),.payload_write(context_working ? engine_register_write : payload_write),
        .payload_slot(context_working ? engine_slot : payload_slot),.payload_limb(context_working ? engine_limb : payload_limb),
        .payload_data(context_working ? engine_data : payload_data),.payload_response_valid(bank_response_valid),
        .payload_response_ready(context_working ? engine_register_response_ready : payload_response_ready),
        .payload_response_data(bank_response_data),.payload_response_error(bank_response_error),
        .neu_valid(neu_valid && !context_working && !context_begin && !context_faulted),.neu_ready(bank_neu_ready),
        .neu_tag_write(neu_tag_write),.neu_top_write(neu_top_write),.neu_tag_index(neu_tag_index),.neu_top_next(neu_top_next),
        .neu_tag_data(neu_tag_data),.neu_exception_set(neu_exception_set),.neu_busy_set(neu_busy_set),.neu_busy_clear(neu_busy_clear),
        .neu_condition_write_mask(neu_condition_write_mask),.neu_condition_invalidate_mask(neu_condition_invalidate_mask),
        .neu_condition_data(neu_condition_data),.neu_condition_unknown_mask(neu_condition_unknown_mask),
        .context_restore_valid(restore_valid && !commit_command),.context_restore_ready(restore_ready),.context_restore_supported(unused_restore_supported),
        .context_control(restored_control),.context_status(restored_status),.context_tags(restored_tags),.context_condition_mask(saved_condition_mask),
        .stack_top(stack_top),.tag_word(tag_word),.control_word(control_word),.status_word(status_word),.status_defined_mask(status_defined_mask),
        .busy(busy),.interrupt_pin(interrupt_pin),.interrupt_pending(interrupt_pending),.execution_active(execution_active));
endmodule
