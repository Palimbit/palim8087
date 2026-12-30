// SPDX-License-Identifier: GPL-3.0-or-later
// Internal word/byte transport. Not an original 8087 bus-cycle scheduler.
`timescale 1ns/1ps
module palim8087_memory_word_port (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_write,
    input wire [19:0] request_address,
    input wire [15:0] request_data,
    output wire response_valid,
    input wire response_ready,
    output reg [15:0] response_data,
    output reg response_error,
    output wire working,
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error
);
    reg active,pending,high_byte,write_mode;
    reg [19:0] address;
    reg [15:0] data;
    reg [7:0] low_read;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign memory_valid=active && step_enable && !initialize;
    assign memory_write=write_mode;
    assign memory_address=address;
    assign memory_write_data=high_byte ? data[15:8] : data[7:0];
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;high_byte<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                active<=1;pending<=0;high_byte<=0;write_mode<=request_write;
                address<=request_address;data<=request_data;
                response_data<=0;response_error<=0;
            end else if(memory_valid && memory_ready)begin
                if(high_byte || memory_error)begin
                    active<=0;pending<=1;response_error<=memory_error;
                    response_data<=!write_mode && !memory_error ? {memory_read_data,low_read} : 16'd0;
                end else begin
                    low_read<=memory_read_data;
                    address<=address+20'd1;high_byte<=1;
                end
            end
        end
    end
endmodule
