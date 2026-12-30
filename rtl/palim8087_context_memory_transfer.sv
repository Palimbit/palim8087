// SPDX-License-Identifier: GPL-3.0-or-later
// Exclusive context engine + internal atomic byte backend, not a CPU bus.
`timescale 1ns/1ps
module palim8087_context_memory_transfer #(parameter bit PREPARE_WRITES=1'b0) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_load,request_full,request_supported,
    input wire [19:0] request_base,
    input wire [111:0] request_environment,
    output wire next_write_valid,
    output wire [15:0] next_write_data,
    output wire after_next_write_valid,
    output wire [15:0] after_next_write_data,
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error,
    output wire register_request_valid,
    input wire register_request_ready,
    output wire register_request_write,
    output wire [2:0] register_slot,register_limb,
    output wire [15:0] register_write_data,
    input wire register_response_valid,
    output wire register_response_ready,
    input wire [15:0] register_read_data,
    input wire register_response_error,
    output wire header_valid,
    input wire header_ready,header_supported,
    output wire restore_valid,
    input wire restore_ready,
    output wire [111:0] restored_environment,
    output wire save_committed,context_full,
    output wire response_valid,
    input wire response_ready,
    output wire response_error,response_rejected,
    output reg memory_faulted,
    output wire working
);
    reg session,inflight,loading,fault_report;
    reg [19:0] base;
    wire engine_ready,engine_response_valid,engine_error,engine_rejected,engine_working;
    wire write_valid,write_ready,read_valid,read_ready;
    wire [15:0] write_data,word_data;
    wire [5:0] word_index;
    wire word_ready,word_valid,word_error,word_working;
    wire word_response_ready;
    wire healthy=!memory_faulted && !initialize;
    wire start=request_valid && request_ready;
    // Retain ownership through header/restore admission and held completion.
    assign request_ready=healthy && !session && engine_ready;
    assign working=session || engine_working || word_working || memory_faulted;
    assign response_valid=!initialize && (fault_report || (healthy && engine_response_valid));
    assign response_error=fault_report || engine_error;
    assign response_rejected=!memory_faulted && engine_rejected;
    // Capture the first payload request on the actual full-header admission
    // edge. The byte port becomes active only after that edge; no early byte
    // acknowledgement or speculative payload request is permitted.
    wire header_launch=header_valid && header_ready && header_supported && context_full;
    wire word_request_valid=healthy && session && !inflight && (loading ? (read_ready || header_launch) : write_valid);
    // No stream acknowledgement until a complete successful word is available.
    assign write_ready=healthy && inflight && !loading && word_valid && !word_error && step_enable;
    assign read_valid=healthy && inflight && loading && word_valid && !word_error;
    // Faults drain even during a step pause and latch quarantine until INIT.
    assign word_response_ready=healthy && inflight &&
        (word_error || (loading ? read_ready : write_valid));
    always @(posedge clk) begin
        if(initialize)begin
            session<=0;inflight<=0;loading<=0;base<=0;
            memory_faulted<=0;fault_report<=0;
        end else begin
            if(start)begin session<=1;loading<=request_load;base<=request_base;end
            if(word_request_valid && word_ready)inflight<=1;
            if(word_valid && word_response_ready)begin
                inflight<=0;
                if(word_error)begin memory_faulted<=1;fault_report<=1;end
            end
            if(response_valid && response_ready)begin
                if(memory_faulted)fault_report<=0;
                else session<=0;
            end
        end
    end
    palim8087_memory_word_port port(
        .clk(clk),.initialize(initialize),.step_enable(step_enable && healthy),
        .request_valid(word_request_valid),.request_ready(word_ready),.request_write(!loading),
        .request_address(base+{13'd0,word_index,1'b0}),.request_data(write_data),
        .response_valid(word_valid),.response_ready(word_response_ready),
        .response_data(word_data),.response_error(word_error),.working(word_working),
        .memory_valid(memory_valid),.memory_ready(memory_ready),.memory_write(memory_write),
        .memory_address(memory_address),.memory_write_data(memory_write_data),
        .memory_read_data(memory_read_data),.memory_error(memory_error));
    palim8087_context_transfer #(.PREPARE_WRITES(PREPARE_WRITES)) engine(
        .next_write_valid(next_write_valid),.next_write_data(next_write_data),
        .after_next_write_valid(after_next_write_valid),.after_next_write_data(after_next_write_data),
        .clk(clk),.initialize(initialize),.step_enable(step_enable && healthy),
        .request_valid(start),.request_ready(engine_ready),
        .request_load(request_load),.request_full(request_full),.request_supported(request_supported),
        .request_environment(request_environment),
        .memory_write_valid(write_valid),.memory_write_ready(write_ready),.memory_write_data(write_data),
        .memory_word_index(word_index),.memory_read_valid(read_valid),.memory_read_ready(read_ready),.memory_read_data(word_data),
        .register_request_valid(register_request_valid),.register_request_ready(register_request_ready && healthy),
        .register_request_write(register_request_write),.register_slot(register_slot),.register_limb(register_limb),
        .register_write_data(register_write_data),.register_response_valid(register_response_valid && healthy),
        .register_response_ready(register_response_ready),.register_read_data(register_read_data),
        .register_response_error(register_response_error),
        .header_valid(header_valid),.header_ready(header_ready),.header_supported(header_supported),
        .restore_valid(restore_valid),.restore_ready(restore_ready),.restored_environment(restored_environment),
        .save_committed(save_committed),.context_full(context_full),
        .response_valid(engine_response_valid),.response_ready(response_ready && healthy),
        .response_error(engine_error),.response_rejected(engine_rejected),.working(engine_working));
endmodule
