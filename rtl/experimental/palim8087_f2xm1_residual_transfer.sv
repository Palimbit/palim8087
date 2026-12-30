// SPDX-License-Identifier: GPL-3.0-or-later
// Own Q82 -> RNE64 transfer contract, not an identified native control.
`timescale 1ns/1ps
module palim8087_f2xm1_residual_transfer (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [68:0] response_numerator,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    reg active,pending;
    reg [66:0] fraction;
    reg [6:0] shifts;
    wire [63:0] rounded;
    wire carry;
    wire [2:0] unused_round;
    wire [15:0] biased=16'd16367-{9'd0,shifts}+{15'd0,carry};
    wire unused_exponent=biased[15];
    wire [68:0] scaled=({5'd0,rounded}<<(carry ? 5 : 4))>>shifts;
    palim8087_round rounder(
        .sign(1'b0),.significand_grs(fraction),.precision_control(2'd3),.rounding_control(2'd0),
        .significand(rounded),.carry(carry),.inexact(unused_round[0]),
        .magnitude_increased(unused_round[1]),.unsupported(unused_round[2]));
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                fraction<=request_value[66:0];shifts<=0;
                response_data<=0;response_numerator<=0;response_cycles<=0;
                response_unsupported<=request_value[67];
                active<=!request_value[67] && |request_value[66:0];
                pending<=request_value[67] || !(|request_value[66:0]);
            end else if(active && step_enable)begin
                if(fraction[66])begin
                    response_data<={1'b0,biased[14:0],rounded};
                    response_numerator<=scaled;response_cycles<=shifts+7'd1;
                    active<=0;pending<=1;
                end else begin fraction<=fraction<<1;shifts<=shifts+7'd1;end
            end
        end
    end
endmodule
