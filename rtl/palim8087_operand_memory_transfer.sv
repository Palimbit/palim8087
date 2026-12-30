// SPDX-License-Identifier: GPL-3.0-or-later
// Little-endian 2/4/8/10-byte packets on the internal atomic byte backend.
`timescale 1ns/1ps
module palim8087_operand_memory_transfer (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_write,
    input wire [19:0] request_address,
    input wire [3:0] request_bytes,
    input wire [79:0] request_data,
    output wire response_valid,
    input wire response_ready,
    output wire [79:0] response_data,
    output reg response_error,response_rejected,
    output wire working,
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error
);
    localparam [1:0] IDLE=0,ISSUE=1,WAIT_WORD=2,REPORT=3;
    reg [1:0] state;
    reg write_mode;
    reg [19:0] base;
    reg [3:0] length;
    reg [2:0] index;
    reg [79:0] data,collected;
    wire word_ready,word_valid,word_error,unused_word_working;
    wire [15:0] word_data;
    wire enabled=step_enable && !initialize;
    assign request_ready=enabled && state==IDLE;
    assign response_valid=!initialize && state==REPORT;
    assign response_data=write_mode || response_error ? 80'd0 : collected;
    assign working=state!=IDLE;
    wire take_word=state==WAIT_WORD && (word_error || step_enable);
    palim8087_memory_word_port port(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==ISSUE && !initialize),.request_ready(word_ready),.request_write(write_mode),
        .request_address(base+{16'd0,index,1'b0}),.request_data(data[16*index +: 16]),
        .response_valid(word_valid),.response_ready(take_word),.response_data(word_data),
        .response_error(word_error),.working(unused_word_working),
        .memory_valid(memory_valid),.memory_ready(memory_ready),.memory_write(memory_write),
        .memory_address(memory_address),.memory_write_data(memory_write_data),
        .memory_read_data(memory_read_data),.memory_error(memory_error));
    always @(posedge clk)begin
        if(initialize)begin
            state<=IDLE;write_mode<=0;base<=0;length<=0;index<=0;data<=0;collected<=0;
            response_error<=0;response_rejected<=0;
        end else begin
            if(state==REPORT && response_ready)state<=IDLE;
            if(request_valid && request_ready)begin
                write_mode<=request_write;base<=request_address;length<=request_bytes;data<=request_data;
                collected<=0;index<=0;response_error<=0;response_rejected<=0;
                if(request_bytes==2 || request_bytes==4 || request_bytes==8 || request_bytes==10)state<=ISSUE;
                else begin response_error<=1;response_rejected<=1;state<=REPORT;end
            end
            if(state==ISSUE && word_ready)state<=WAIT_WORD;
            if(state==WAIT_WORD && word_valid && take_word)begin
                if(word_error)begin response_error<=1;state<=REPORT;end
                else begin
                    if(!write_mode)collected[16*index +: 16]<=word_data;
                    if({index,1'b0}+4'd2==length)state<=REPORT;
                    else begin index<=index+3'd1;state<=ISSUE;end
                end
            end
        end
    end
endmodule
