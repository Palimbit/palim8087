// SPDX-License-Identifier: GPL-3.0-or-later
// Positive N Q83 / D Q66 -> real80, explicit RC; NOT native F2XM1 policy.
`timescale 1ns/1ps
module palim8087_f2xm1_quotient (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [86:0] request_numerator,
    input wire [66:0] request_denominator,
    input wire [1:0] request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_inexact,response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [1:0] IDLE=0,NORMALIZE=1,DIVIDE=2,PACK=3;
    reg [1:0] state,rounding;
    reg pending;
    reg [86:0] numerator,denominator,remainder;
    reg [65:0] quotient;
    reg signed [8:0] exponent;
    reg [6:0] iteration;
    reg [7:0] elapsed;
    wire below=numerator<denominator;
    wire [87:0] initial_value=below ? {numerator,1'b0} : {1'b0,numerator};
    wire [87:0] shifted={remainder,1'b0};
    wire take=shifted>={1'b0,denominator};
    wire [63:0] rounded;
    wire carry,inexact;
    wire [1:0] unused_round;
    wire signed [18:0] biased=19'sd16383+{{10{exponent[8]}},exponent}+(carry ? 19'sd1 : 19'sd0);
    wire [3:0] unused_exponent=biased[18:15];
    palim8087_round rounder(
        .sign(1'b0),.significand_grs({quotient,|remainder}),.precision_control(2'd3),.rounding_control(rounding),
        .significand(rounded),.carry(carry),.inexact(inexact),
        .magnitude_increased(unused_round[0]),.unsupported(unused_round[1]));
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_data<=0;response_inexact<=0;response_cycles<=0;elapsed<=0;pending<=0;
                response_unsupported<=!request_denominator[66];
                if(!request_denominator[66] || request_numerator==0)pending<=1;
                else begin
                    numerator<=request_numerator;denominator<={request_denominator,20'd0};
                    rounding<=request_rounding;exponent<=9'sd3;state<=NORMALIZE;
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    NORMALIZE:begin
                        if(!numerator[86])begin numerator<=numerator<<1;exponent<=exponent-9'sd1;end
                        else begin
                            remainder<=87'(initial_value-{1'b0,denominator});quotient<=1;iteration<=0;
                            if(below)exponent<=exponent-9'sd1;state<=DIVIDE;
                        end
                    end
                    DIVIDE:begin
                        remainder<=take ? 87'(shifted-{1'b0,denominator}) : shifted[86:0];
                        quotient<={quotient[64:0],take};iteration<=iteration+7'd1;
                        if(iteration==64)state<=PACK;
                    end
                    PACK:begin
                        response_data<={1'b0,biased[14:0],rounded};response_inexact<=inexact;
                        response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
