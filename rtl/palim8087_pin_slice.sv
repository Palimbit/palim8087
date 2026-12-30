// SPDX-License-Identifier: GPL-3.0-or-later
// Multiplexed pin composition, digital phase profile; no board pad assignments.
// Original instruction latency and electrical timing remain unqualified.
`timescale 1ns/1ps
module palim8087_pin_slice #(parameter bit CPU_8088=1'b0,parameter bit PACK_ODD_BURSTS=1'b1,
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
    input wire clk,initialize,step_enable,cpu_rise,cpu_fall,
    input wire [15:0] ad_in,
    input wire [3:0] a_status_in,
    input wire bhe_in,
    input wire [2:0] status_in,
    input wire [1:0] qs_in,
    input wire ready_pin,rq0_n,rq1_n,pointer_power_initialize,
    output wire [15:0] ad_out,ad_oe,
    output wire [3:0] a_status_out,
    output wire a_status_oe,bhe_out,bhe_oe,
    output wire [2:0] status_out,
    output wire status_oe,rq0_drive_low,rq1_drive_low,
    output wire controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n,
    output wire pin_faulted,
    output wire tracking_faulted,wait_decoded,
    output wire [2:0] tracked_queue_count,
    output wire [19:0] instruction_address,operand_address,
    output wire [10:0] instruction_opcode,
    output wire [2:0] pointer_defined_mask,
    output wire memory_faulted,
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
    output reg busy,interrupt_pin,
    output wire interrupt_pending,
    // Read-only internal inspection port; no physical CPU interface implied.
    input wire inspect_valid,
    output wire inspect_ready,
    input wire [2:0] inspect_slot,inspect_limb,
    output wire inspect_response_valid,
    input wire inspect_response_ready,
    output wire [15:0] inspect_response_data,
    output wire inspect_response_error
);
    wire cpu_owned,self_granted,other_granted,continue_granted,rq_fault,sample_fault,bridge_fault,master_fault;
    wire core_busy,core_interrupt_pin;
    always @(posedge clk)begin
        if(initialize)begin busy<=0;interrupt_pin<=0;end
        else if(cpu_rise)begin busy<=core_busy;interrupt_pin<=core_interrupt_pin;end
    end
    wire observe_step,cycle_start,cycle_complete;
    wire [19:0] observed_address;
    wire [2:0] observed_kind;
    wire observed_bhe;
    wire [15:0] observed_data;
    wire [1:0] observed_qs;
    palim8087_cpu_pin_sampler sampler(
        .clk(clk),.initialize(initialize),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),.cpu_owned(cpu_owned),
        .ad(ad_in),.a_status(a_status_in),.bhe_status(bhe_in),.status(status_in),.qs(qs_in),
        .observed_step(observe_step),.cycle_start(cycle_start),.cycle_complete(cycle_complete),
        .address(observed_address),.kind(observed_kind),.bhe_n(observed_bhe),.data(observed_data),.queue_status(observed_qs),.faulted(sample_fault));
    wire front_valid,front_ready,front_write,front_error,front_session,front_last_word,front_next_read,front_next_last,front_next_write,cancel;
    wire [15:0] front_next_write_data;
    wire front_after_next_read,front_after_next_write;
    wire [15:0] front_after_next_write_data;
    wire front_preview_valid,front_header_validated,front_header_rejected,word_preview_valid;
    wire [15:0] front_preview_data,word_preview_data;
    wire [19:0] front_address;
    wire [7:0] front_write_data,front_read_data;
    assign pin_faulted=sample_fault || rq_fault || bridge_fault || master_fault;
    palim8087_cpu_tracking_slice #(.CPU_8088(CPU_8088),.PREPARE_WRITES(1'b1),.PREPARE_HEADER(1'b1),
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
        .EXPERIMENTAL_FBSTP_FRACTIONAL(EXPERIMENTAL_FBSTP_FRACTIONAL)) tracked(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.cpu_step(observe_step),.cpu_bus_owned(1'b1),
        .cpu_cycle_start(cycle_start),.cpu_cycle_complete(cycle_complete),.cpu_cycle_error(1'b0),
        .cpu_bus_status(observed_kind),.cpu_bus_address(observed_address),.cpu_bhe_n(observed_bhe),
        .cpu_bus_read_data(observed_data),.cpu_queue_status(observed_qs),
        .observation_fault(pin_faulted),.transport_cancelled(cancel),
        .memory_preview_valid(front_preview_valid),.memory_preview_data(front_preview_data),.memory_header_validated(front_header_validated),.memory_header_rejected(front_header_rejected),
        .memory_valid(front_valid),.memory_ready(front_ready),.memory_write(front_write),.memory_address(front_address),
        .memory_write_data(front_write_data),.memory_read_data(front_read_data),.memory_error(front_error),.memory_session(front_session),.memory_last_word(front_last_word),.memory_next_read(front_next_read),.memory_next_last(front_next_last),.memory_next_write(front_next_write),.memory_next_write_data(front_next_write_data),
        .memory_after_next_read(front_after_next_read),.memory_after_next_write(front_after_next_write),.memory_after_next_write_data(front_after_next_write_data),
        .busy(core_busy),.interrupt_pin(core_interrupt_pin),.*);
    wire prepare_valid,prepare_ready,prepare_last,prepare_write,prepare_byte;
    wire [15:0] prepare_data;
    wire [19:0] prepare_address;
    wire word_valid,word_ready,word_write,word_last,word_byte,last_cycle,response_valid_word,response_ready_word,need_bus,master_working,bus_safe;
    // The frontend retains a checked rejected verdict through service pause.
    // It ends the lease only at final read T4; acknowledge the read normally.
    wire rejected_last_cycle=front_header_rejected && word_preview_valid && bus_safe;
    wire physical_last_cycle=last_cycle || rejected_last_cycle;
    wire [19:0] word_address;
    wire [15:0] word_data,response_word_data;
    palim8087_pin_burst_bridge #(.CPU_8088(CPU_8088),.PACK_ODD_BURSTS(PACK_ODD_BURSTS)) bridge(
        .word_preview_valid(word_preview_valid),.word_preview_data(word_preview_data),
        .client_preview_valid(front_preview_valid),.client_preview_data(front_preview_data),.client_header_validated(front_header_validated),
        .clk(clk),.initialize(initialize),.cancel(cancel),.session(front_session),
        .client_after_next_read(front_after_next_read),.client_after_next_write(front_after_next_write),.client_after_next_write_data(front_after_next_write_data),
        .client_next_write(front_next_write),.client_next_write_data(front_next_write_data),.client_next_read(front_next_read),.client_next_last(front_next_last),.terminal_complete(physical_last_cycle && cpu_fall),
        .prepare_byte(prepare_byte),.prepare_valid(prepare_valid),.prepare_ready(prepare_ready),.prepare_address(prepare_address),.prepare_last(prepare_last),.prepare_write(prepare_write),.prepare_data(prepare_data),
        .client_last_word(front_last_word),.client_valid(front_valid),.client_ready(front_ready),.client_write(front_write),.client_address(front_address),
        .client_write_data(front_write_data),.client_read_data(front_read_data),.client_error(front_error),
        .word_valid(word_valid),.word_ready(word_ready),.word_write(word_write),.word_last(word_last),.word_byte(word_byte),.word_address(word_address),.word_data(word_data),
        .response_valid(response_valid_word),.response_ready(response_ready_word),.response_data(response_word_data),.need_bus(need_bus),.faulted(bridge_fault));
    palim8087_rqgt arbitration(
        .clk(clk),.initialize(initialize),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),.rq0_n(rq0_n),.rq1_n(rq1_n),
        .need_bus((need_bus || master_working) && !physical_last_cycle),.bus_safe(bus_safe),.rq0_drive_low(rq0_drive_low),.rq1_drive_low(rq1_drive_low),
        .continue_granted(continue_granted),.self_granted(self_granted),.cpu_owned(cpu_owned),.other_granted(other_granted),.faulted(rq_fault));
    palim8087_pin_word_master #(.CPU_8088(CPU_8088)) master(
        .request_byte(word_byte),
        .read_sample_valid(word_preview_valid),.read_sample_data(word_preview_data),
        .clk(clk),.initialize(initialize),.cancel(cancel),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),.granted(self_granted),.continue_granted(continue_granted),.ready_pin(ready_pin),
        .prepare_byte(prepare_byte),.prepare_valid(prepare_valid),.prepare_ready(prepare_ready),.prepare_address(prepare_address),.prepare_last(prepare_last),.prepare_write(prepare_write),.prepare_data(prepare_data),
        .request_valid(word_valid),.request_ready(word_ready),.request_write(word_write),.request_last(word_last),.request_address(word_address),.request_data(word_data),
        .response_valid(response_valid_word),.response_ready(response_ready_word),.response_data(response_word_data),.working(master_working),.bus_safe(bus_safe),.last_cycle(last_cycle),
        .ad_in(ad_in),.ad_out(ad_out),.ad_oe(ad_oe),.a_status_out(a_status_out),.a_status_oe(a_status_oe),.bhe_out(bhe_out),.bhe_oe(bhe_oe),
        .status_out(status_out),.status_oe(status_oe),.controller_ale(controller_ale),.controller_den(controller_den),.controller_dt_r(controller_dt_r),
        .controller_mrdc_n(controller_mrdc_n),.controller_mwtc_n(controller_mwtc_n),.faulted(master_fault));
    wire unused_other_granted=other_granted;
endmodule
