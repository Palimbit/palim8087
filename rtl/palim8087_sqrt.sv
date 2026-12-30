// SPDX-License-Identifier: GPL-3.0-or-later
// Digit-by-digit square root with an exact integer remainder and one rounding.
// Internal service edges do not reproduce the original FSQRT schedule.
`timescale 1ns/1ps
module palim8087_sqrt #(parameter bit SHARED_ROUND=1'b0) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_data,
    input wire [1:0] request_precision,request_rounding,
    input wire request_affine,request_denormal_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg response_magnitude_increased,
    output reg [6:0] response_cycles,
    output wire [71:0] round_request,
    input wire [67:0] round_response,
    output wire working
);
    localparam IDLE=2'd0,DIGITS=2'd1,ROUND=2'd2;
    reg [1:0] state;
    reg pending;
    reg [133:0] radicand;
    reg [66:0] remainder;
    reg [65:0] root;
    reg [66:0] magnitude;
    reg [14:0] exponent;
    reg [1:0] precision_mode,rounding_mode;
    reg [6:0] iteration,elapsed;
    wire [14:0] result_exponent={1'b0,request_data[78:65]}+15'd8191+{14'd0,request_data[64]};
    wire [68:0] remainder_shift={remainder,radicand[133:132]};
    wire [68:0] trial={1'b0,root,2'b01};
    wire next_digit=remainder_shift>=trial;
    wire [68:0] remainder_next=remainder_shift-(next_digit ? trial : 69'd0);
    wire [66:0] root_next={root,next_digit};
    wire [63:0] rounded_significand;
    wire rounded_carry,rounded_inexact,rounded_increased,unused_round_unsupported;
    wire [14:0] exponent_after=exponent+{14'd0,rounded_carry};
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_round_port #(.SHARED(SHARED_ROUND)) round_result(
        .sign(1'b0),.significand_grs(magnitude),.precision_control(precision_mode),
        .rounding_control(rounding_mode),.significand(rounded_significand),.carry(rounded_carry),
        .inexact(rounded_inexact),.magnitude_increased(rounded_increased),.unsupported(unused_round_unsupported),
        .shared_request(round_request),.shared_response(round_response));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;elapsed<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_data<=0;response_tag<=3;response_exceptions<=0;response_unsupported<=0;
                response_magnitude_increased<=0;response_cycles<=0;elapsed<=0;pending<=1;
                precision_mode<=request_precision;rounding_mode<=request_rounding;
                if(request_precision==1)response_unsupported<=1;
                else if(request_data[78:0]==0)begin response_data<=request_data;response_tag<=1;end
                else if(request_data[78:64]==0 && !request_denormal_mask)response_exceptions<=2;
                else if(request_data[78:64]==15'h7fff && request_data[63:0]!=64'h8000000000000000)begin
                    response_data<=request_data;response_tag<=2;response_exceptions<=1;
                end else if(request_data[78:64]==15'h7fff && request_affine && !request_data[79])begin
                    response_data<=request_data;response_tag<=2;
                end else if(request_data[79] || request_data[78:64]==0 || !request_data[63] || request_data[78:64]==15'h7fff)begin
                    response_data<=80'hffffc000000000000000;response_tag<=2;response_exceptions<=1;
                end else begin
                    pending<=0;state<=DIGITS;iteration<=0;root<=0;remainder<=0;
                    exponent<=result_exponent;
                    // Biased exponent is odd exactly when true exponent is
                    // even. The odd true exponent contributes a factor two.
                    radicand<=request_data[64] ? {1'b0,request_data[63:0],69'd0} : {request_data[63:0],70'd0};
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+7'd1;
                if(state==DIGITS)begin
                    radicand<=radicand<<2;remainder<=remainder_next[66:0];root<=root_next[65:0];
                    if(iteration==66)begin
                        magnitude<={root_next[66:1],root_next[0]|(|remainder_next)};state<=ROUND;
                    end else iteration<=iteration+7'd1;
                end else begin
                    state<=IDLE;pending<=1;response_cycles<=elapsed+7'd1;
                    response_data<={1'b0,exponent_after,rounded_significand};response_tag<=0;
                    response_exceptions<=rounded_inexact ? 6'd32 : 6'd0;
                    response_magnitude_increased<=rounded_increased;
                end
            end
        end
    end
endmodule
