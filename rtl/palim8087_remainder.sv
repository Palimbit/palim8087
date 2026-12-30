// SPDX-License-Identifier: GPL-3.0-or-later
// Exact FPREM kernel with a bounded 63-bit partial-reduction profile.
// Results, flags and C0-C3 follow 9,577 FPREM cases measured on an Intel
// D8087-2 (docs/fprem-physical-20261217.md); native timing remains pending.
`timescale 1ns/1ps
module palim8087_remainder #(parameter bit SHARED_ROUND=1'b0) (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_a,request_b,
    input wire [1:0] request_tag_a,request_tag_b,
    input wire [3:0] request_condition,request_condition_mask,
    input wire request_underflow_mask,request_denormal_mask,
    input wire [1:0] request_precision,request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [3:0] response_condition,response_condition_mask,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg [7:0] response_cycles,
    output wire [71:0] round_request,
    input wire [67:0] round_response,
    output wire working
);
    // Normalization and denormalization shift one place per step: the 8087
    // ran at 5-10 MHz and the service clock is 48 MHz, so no barrel shifters.
    localparam IDLE=3'd0,REDUCE=3'd1,NORMALIZE=3'd2,PREPARE=3'd3,DISPATCH=3'd4,ALIGN=3'd5,DENORMAL=3'd6;
    reg [2:0] state;
    reg [79:0] saved_a,saved_b,normalized_a;
    reg [1:0] saved_tag_a,saved_tag_b;
    reg saved_underflow_mask,saved_denormal_mask;
    reg [1:0] saved_precision,saved_rounding;
    reg signed [17:0] a_normal_exponent;
    reg pending,sign_a,underflow_mask,partial_reduction;
    reg [64:0] remainder;
    reg signed [17:0] exponent;
    reg [5:0] remaining_shift;
    reg [2:0] quotient_low;
    reg [7:0] elapsed;
    wire [14:0] request_working_exponent={request_a[78:65],request_a[64] || (request_a[78:64]==0 && !request_a[63] && request_a[62:0]!=0)};
    wire a_zero=saved_a[78:0]==0;
    wire a_finite_exponent=saved_a[78:64]!=0 && saved_a[78:64]!=15'h7fff;
    wire a_finite=a_finite_exponent && saved_a[63:0]!=0;
    wire a_unnormal=a_finite_exponent && !saved_a[63];
    wire a_pseudo_zero=a_unnormal && saved_a[63:0]==0;
    wire a_denormal=saved_a[78:64]==0 && saved_a[63:0]!=0;
    wire a_canonical_denormal=a_denormal && !saved_a[63];
    // Masked D retains the significand and uses encoded exponent 1
    // (request_working_exponent); PREPARE then normalizes it.
    // S-70: FPREM normalizes an unnormal dividend. Do not extend this rule
    // to arithmetic which must preserve reduced significance.
    wire a_normalizable=a_finite && a_normal_exponent>=1;
    wire [14:0] tiny_wrapped_exponent=15'(a_normal_exponent+18'sd24576);
    // A tiny nonzero dividend has a working exponent between 1 and 63.
    // Retain its exact subnormal units for one PC/RC round when U is masked.
    wire prepare_gradual=(a_finite || a_canonical_denormal) && a_normal_exponent<1 && saved_underflow_mask;
    wire [63:0] rounded_tiny;
    wire tiny_inexact,tiny_bad_precision,unused_tiny_carry,unused_tiny_increment;
    wire tiny_directed=saved_rounding==1 || saved_rounding==2;
    palim8087_round_port #(.SHARED(SHARED_ROUND)) round_tiny(.sign(saved_a[79]),.significand_grs({normalized_a[63:0],3'b0}),
        .precision_control(saved_precision),.rounding_control(saved_rounding),.significand(rounded_tiny),
        .carry(unused_tiny_carry),.inexact(tiny_inexact),.magnitude_increased(unused_tiny_increment),
        .unsupported(tiny_bad_precision),
        .shared_request(round_request),.shared_response(round_response));
    wire b_normal=saved_b[78:64]!=0 && saved_b[78:64]!=15'h7fff && saved_b[63];
    wire b_denormal=saved_b[78:64]==0 && saved_b[63:0]!=0;
    wire a_infinity=saved_a[78:0]==79'h7fff8000000000000000;
    wire b_infinity=saved_b[78:0]==79'h7fff8000000000000000;
    wire a_nan=saved_a[78:64]==15'h7fff && !a_infinity;
    wire b_nan=saved_b[78:64]==15'h7fff && !b_infinity;
    wire b_unnormal=saved_b[78:64]!=0 && saved_b[78:64]!=15'h7fff && !saved_b[63];
    wire canonical_tags=saved_tag_a==(a_zero ? 2'd1 : (a_denormal || saved_a[78:64]==15'h7fff) ? 2'd2 : 2'd0) &&
                        saved_tag_b==(saved_b[78:0]==0 ? 2'd1 : (b_denormal || saved_b[78:64]==15'h7fff) ? 2'd2 : 2'd0);
    // Equal exponents with a smaller significand reduce to quotient 0 in REDUCE.
    wire a_less=normalized_a[78:64]<saved_b[78:64];
    wire [14:0] exponent_gap=normalized_a[78:64]-saved_b[78:64];
    wire quotient_bit=remainder>={1'b0,saved_b[63:0]};
    // The trial subtraction leaves a magnitude strictly smaller than divisor,
    // so the reduced value always fits 64 bits before the next shift.
    wire [63:0] reduced=64'(remainder-(quotient_bit ? {1'b0,saved_b[63:0]} : 65'd0));
    wire [14:0] wrapped_exponent=15'(exponent+18'sd24576);
    wire unused_modulus_sign=saved_b[79];
    // The previous condition codes are no longer needed: the chip overwrites them.
    wire [7:0] unused_condition_fields={request_condition,request_condition_mask};
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;elapsed<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                pending<=1;elapsed<=0;response_cycles<=0;
                response_data<=0;response_tag<=3;response_condition<=0;response_condition_mask<=0;
                response_exceptions<=0;response_unsupported<=0;
                saved_a<=request_a;saved_b<=request_b;
                saved_tag_a<=request_tag_a;saved_tag_b<=request_tag_b;
                saved_underflow_mask<=request_underflow_mask;saved_denormal_mask<=request_denormal_mask;
                saved_precision<=request_precision;saved_rounding<=request_rounding;
                normalized_a<={request_a[79],15'd0,request_a[63:0]};a_normal_exponent<=$signed({3'd0,request_working_exponent});
                pending<=0;state<=PREPARE;
            end else if(step_enable && working)begin
                elapsed<=elapsed+8'd1;
                if(state==PREPARE)begin
                    // Normalize one place per step; a zero fraction loses 64 at once.
                    if(normalized_a[63:0]==0)begin
                        a_normal_exponent<=a_normal_exponent-18'sd64;normalized_a[78:64]<=15'(a_normal_exponent-18'sd64);state<=DISPATCH;
                    end else if(!normalized_a[63])begin
                        normalized_a[63:0]<={normalized_a[62:0],1'b0};a_normal_exponent<=a_normal_exponent-18'sd1;
                    end else begin
                        normalized_a[78:64]<=a_normal_exponent[14:0];exponent<=a_normal_exponent;
                        state<=prepare_gradual ? ALIGN : DISPATCH;
                    end
                end else if(state==ALIGN)begin
                    // Back down to the denormal grid: exact, the low bits are zero.
                    if(exponent<1)begin normalized_a[63:0]<={1'b0,normalized_a[63:1]};exponent<=exponent+18'sd1;end
                    else state<=DISPATCH;
                end else if(state==DISPATCH)begin
                    pending<=1;state<=IDLE;response_cycles<=elapsed+8'd1;
                // Measured on an Intel D8087-2: a denormal ST(0) with D unmasked
                // traps before an empty ST(1) is seen.
                if(a_denormal && saved_tag_a!=3 && !saved_denormal_mask)response_exceptions<=2;
                else if(saved_tag_a==3 || saved_tag_b==3)begin
                    response_data<=80'hffffc000000000000000;response_tag<=2;response_exceptions<=1;
                end else if(!canonical_tags)response_unsupported<=1;
                else if((a_denormal || b_denormal) && !saved_denormal_mask)begin
                    // Selected S-19 pre-exception priority, as basic arithmetic.
                    response_exceptions<=2;
                end else if(a_nan || b_nan)begin
                    if(a_nan && b_nan && saved_a[78:0]==saved_b[78:0] && saved_a[79]!=saved_b[79])response_unsupported<=1;
                    else begin
                        response_data<=!b_nan || (a_nan && saved_a[78:0]>saved_b[78:0]) ? saved_a : saved_b;
                        response_tag<=2;response_exceptions<=1;
                    end
                end else if(a_infinity || saved_b[78:0]==0 || b_denormal || b_unnormal)begin
                    // The chip also reports D for a denormal divisor.
                    response_data<=80'hffffc000000000000000;response_tag<=2;response_exceptions<={4'd0,b_denormal,1'b1};
                    // S-79 specifically defines complete remainder for these
                    // I responses; zero divisor alone does not define C2.
                    if(a_infinity || b_denormal || b_unnormal)response_condition_mask<=4;
                end else if(a_pseudo_zero && (b_normal || b_infinity))begin
                    // PREPARE subtracts 64 from the exponent of a zero fraction.
                    response_data<={saved_a[79],79'd0};response_tag<=1;
                    response_condition<=a_normal_exponent >= $signed({3'd0,saved_b[78:64]}) ? 4'd4 : 4'd0;
                    response_condition_mask<=4;
                end else if(b_infinity && (a_zero || a_normalizable))begin
                    response_data<=a_zero ? saved_a : normalized_a;response_tag<=a_zero ? 2'd1 : 2'd0;
                    // Measured: a dividend below the modulus, or an infinite modulus,
                    // writes quotient 0 to C3, C1 and C0 (not the table 4b history).
                    response_condition<=0;response_condition_mask<=4'hf;
                end else if((a_finite || a_canonical_denormal) && a_normal_exponent<1 && (b_normal || b_infinity))begin
                    // The chip rounds a tiny dividend on the denormal grid at the PC width
                    // (issue #2); E8087 returned it with exponent 1 and only D.
                    // A canonical D reaches this branch only at modulus exponent 1.
                    if(saved_underflow_mask && tiny_bad_precision)response_unsupported<=1;
                    else begin
                        response_condition_mask<=4;
                        if(saved_underflow_mask)begin
                            response_exceptions<={tiny_inexact,!tiny_directed,2'b00,a_canonical_denormal,1'b0};
                            response_data<={saved_a[79],15'd0,rounded_tiny};
                            response_tag<=rounded_tiny==0 ? 2'd1 : 2'd2;
                        end else begin
                            response_exceptions<=a_canonical_denormal ? 6'd18 : 6'd16;
                            response_data<={saved_a[79],tiny_wrapped_exponent,normalized_a[63:0]};response_tag<=0;
                        end
                    end
                end else if((!a_zero && !a_normalizable) || !b_normal)response_unsupported<=1;
                else if(a_zero || a_less)begin
                    response_data<=a_zero ? saved_a : normalized_a;response_tag<=a_zero ? 2'd1 : 2'd0;
                    // Measured: a dividend below the modulus, or an infinite modulus,
                    // writes quotient 0 to C3, C1 and C0 (not the table 4b history).
                    response_condition<=0;response_condition_mask<=4'hf;
                end else begin
                    pending<=0;state<=REDUCE;remainder<={1'b0,normalized_a[63:0]};
                    // One instruction emits at most64 quotient bits. Larger
                    // gaps use a scaled modulus and return for a software loop.
                    partial_reduction<=exponent_gap>=64;
                    exponent<=exponent_gap>=64 ? a_normal_exponent-18'sd63 : $signed({3'd0,saved_b[78:64]});
                    remaining_shift<=exponent_gap>=64 ? 6'd63 : exponent_gap[5:0];
                    quotient_low<=0;sign_a<=saved_a[79];underflow_mask<=saved_underflow_mask;
                end
                end else if(state==REDUCE)begin
                    quotient_low<={quotient_low[1:0],quotient_bit};
                    if(remaining_shift!=0)begin remainder<={reduced,1'b0};remaining_shift<=remaining_shift-6'd1;end
                    else begin remainder<={1'b0,reduced};state<=NORMALIZE;end
                end else if(state==NORMALIZE && remainder[63:0]!=0 && !remainder[63])begin
                    remainder<={remainder[63:0],1'b0};exponent<=exponent-18'sd1;
                end else if(remainder[63:0]!=0 && exponent<1 && underflow_mask)begin
                    // Masked U: move the exact remainder down to the denormal grid.
                    state<=DENORMAL;remainder<={1'b0,remainder[64:1]};exponent<=exponent+18'sd1;
                end else begin
                    state<=IDLE;pending<=1;response_cycles<=elapsed+8'd1;
                    if(partial_reduction)begin
                        // Conservatively qualify only C2 per late Intel table4a;
                        // the1981 table also lists quotient bits. Keep raw bits.
                        response_condition<={quotient_low[1],1'b1,quotient_low[0],quotient_low[2]};
                        response_condition_mask<=4;
                    end else begin
                        // The chip writes the low quotient bits whatever their number:
                        // Intel table 4b's carried history is not seen (C3=Q1, C1=Q0, C0=Q2).
                        response_condition<={quotient_low[1],1'b0,quotient_low[0],quotient_low[2]};response_condition_mask<=4'hf;
                    end
                    if(remainder[63:0]==0)begin response_data<={sign_a,79'd0};response_tag<=1;end
                    else if(state==DENORMAL)begin
                        response_exceptions<=16;response_data<={sign_a,15'd0,remainder[63:0]};response_tag<=2;
                    end else if(exponent>=1)begin response_data<={sign_a,exponent[14:0],remainder[63:0]};response_tag<=0;end
                    else begin
                        response_exceptions<=16;response_data<={sign_a,wrapped_exponent,remainder[63:0]};response_tag<=0;
                    end
                end
            end
        end
    end
endmodule
