// SPDX-License-Identifier: GPL-3.0-or-later
// Explicit reciprocal N/D word contract, NOT accepted numerical F2XM1.
`timescale 1ns/1ps
module palim8087_f2xm1_reconstruct_words (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [82:0] request_numerator,
    input wire [66:0] request_denominator,
    input wire [15:0] request_decisions,
    output wire response_valid,
    input wire response_ready,
    output wire [86:0] response_numerator,
    output reg response_unsupported,
    output wire [4:0] response_cycles,
    output wire working
);
    reg active,pending;
    reg [86:0] numerator;
    reg [66:0] denominator;
    reg [15:0] decisions;
    reg [3:0] cursor;
    reg [4:0] elapsed;
    wire [4:0] index=5'd16-{1'b0,cursor};
    wire [103:0] sum=({17'd0,numerator}<<index)+{17'd0,numerator}+{20'd0,denominator,17'd0};
    wire [86:0] shifted=87'(sum>>index);
    reg [6:0] highest,drop;
    reg [86:0] rounded;
    integer bit_index;
    always_comb begin
        highest=0;
        for(bit_index=0;bit_index<87;bit_index=bit_index+1)
            if(shifted[bit_index])highest=7'(bit_index);
        drop=highest>67 ? highest-7'd67 : 7'd0;
        rounded=(shifted>>drop)<<drop;
    end
    assign working=active;
    assign response_numerator=numerator;
    assign response_cycles=elapsed;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                numerator<=request_denominator[66] ? {4'd0,request_numerator} : 87'd0;
                denominator<=request_denominator;decisions<=request_decisions;
                cursor<=0;elapsed<=0;response_unsupported<=!request_denominator[66];
                active<=request_denominator[66];pending<=!request_denominator[66];
            end else if(active && step_enable)begin
                if(decisions[cursor])numerator<=rounded;
                elapsed<=elapsed+5'd1;
                if(cursor==15)begin active<=0;pending<=1;end
                else cursor<=cursor+4'd1;
            end
        end
    end
endmodule
