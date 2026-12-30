// SPDX-License-Identifier: GPL-3.0-or-later
// Serial fixed-scale magnitude -> normal temporary real, using the common
// 64+GRS rounder. This is a numerical interface, not original FPTAN policy.
// magnitude[0] summarizes an unknown tail in (0,2) when set; bit 66 has
// the supplied unbiased exponent. Ambiguous left normalization is rejected.
`timescale 1ns/1ps
module palim8087_transcendental_pack (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_sign,
    input wire [67:0] request_magnitude,
    input wire signed [17:0] request_exponent,
    input wire [1:0] request_precision,request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg response_inexact,response_magnitude_increased,response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    localparam [1:0] IDLE=0,NORMALIZE=1,PACK=2;
    reg [1:0] state;
    reg pending,saved_sign,saved_sticky;
    reg [1:0] saved_precision,saved_rounding;
    reg [67:0] magnitude;
    reg signed [18:0] exponent;
    reg [6:0] left_count,left_limit;
    reg [6:0] elapsed;
    wire [63:0] rounded;
    wire carry,inexact,increased,round_unsupported;
    wire signed [18:0] biased_exponent=exponent+19'sd16383;
    wire signed [18:0] final_exponent=biased_exponent+(carry ? 19'sd1 : 19'sd0);
    assign request_ready=state==IDLE && step_enable && !initialize && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign working=state!=IDLE;
    palim8087_round round_result(.sign(saved_sign),.significand_grs(magnitude[66:0]),
        .precision_control(saved_precision),.rounding_control(saved_rounding),
        .significand(rounded),.carry(carry),.inexact(inexact),
        .magnitude_increased(increased),.unsupported(round_unsupported));
    always @(posedge clk)begin
        if(initialize)begin
            state<=IDLE;pending<=0;response_data<=0;response_tag<=2;
            response_inexact<=0;response_magnitude_increased<=0;
            response_unsupported<=0;response_cycles<=0;elapsed<=0;
        end else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_data<=0;response_tag<=2;response_inexact<=0;
                response_magnitude_increased<=0;response_unsupported<=0;response_cycles<=0;
                saved_sign<=request_sign;saved_precision<=request_precision;saved_rounding<=request_rounding;
                saved_sticky<=request_magnitude[0];magnitude<=request_magnitude;
                exponent<={request_exponent[17],request_exponent};left_count<=0;elapsed<=0;
                case(request_precision)
                    2'b00:left_limit<=request_rounding==0 ? 7'd41 : 7'd42;
                    2'b10:left_limit<=request_rounding==0 ? 7'd12 : 7'd13;
                    default:left_limit<=request_rounding==0 ? 7'd1 : 7'd2;
                endcase
                if(request_precision==1 || request_magnitude==68'd1)begin
                    response_unsupported<=1;pending<=1;
                end else if(request_magnitude==0)begin
                    response_data<={request_sign,79'd0};response_tag<=1;pending<=1;
                end else state<=NORMALIZE;
            end else if(step_enable && working)begin
                elapsed<=elapsed+7'd1;
                case(state)
                    NORMALIZE:begin
                        if(magnitude[67])begin
                            magnitude<={1'b0,magnitude[67:2],(|magnitude[1:0])};
                            exponent<=exponent+19'sd1;
                        end else if(magnitude[66])state<=PACK;
                        else if(saved_sticky && left_count==left_limit)begin
                            // An OR summary cannot be promoted into a known
                            // guard/significand bit. Caller needs finer data.
                            response_unsupported<=1;response_cycles<=elapsed+7'd1;
                            pending<=1;state<=IDLE;
                        end else begin
                            magnitude<=magnitude<<1;exponent<=exponent-19'sd1;
                            left_count<=left_count+7'd1;
                        end
                    end
                    PACK:begin
                        response_cycles<=elapsed+7'd1;pending<=1;state<=IDLE;
                        if(round_unsupported || biased_exponent<1 || biased_exponent>32766 || final_exponent>32766)begin
                            response_unsupported<=1;
                        end else begin
                            response_data<={saved_sign,final_exponent[14:0],rounded};response_tag<=0;
                            response_inexact<=inexact;response_magnitude_increased<=increased;
                        end
                    end
                    default: ;
                endcase
            end
        end
    end
endmodule
