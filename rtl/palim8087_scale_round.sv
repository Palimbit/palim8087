// SPDX-License-Identifier: GPL-3.0-or-later
// FSCALE and FRNDINT as measured on an Intel D8087-2 (PCS 86 capture,
// 2026-12-16), one bit per step. A 67-bit register shifts right with a sticky
// bit, or left to normalize; one rounder serves both instructions.
//
// The chip rules, all from the capture:
// - Operands are classed by tag. A ZERO tag on either FSCALE operand, or on
//   the FRNDINT operand, leaves everything unchanged and sets no flag.
// - A SPECIAL denormal sets D first; unmasked, nothing else happens. An
//   EMPTY operand still lets the other one raise D.
// - Every NaN raises I, quiet or not, and is returned unchanged. Of two NaNs
//   the one with the larger fraction wins, ST(0) on a tie. An infinite scale
//   factor is invalid for any ST(0) but a NaN.
// - VALID operands are used raw, even with exponent 7FFFh. A zero exponent
//   counts as 1. The factor is the fraction shifted right by
//   (16446-exponent) mod 128, zero from 64 places on.
// - Overflow, masked: infinity unless RC is down with a positive or up with
//   a negative result; chop gives infinity. P alone with directed rounding,
//   O and P otherwise. The largest finite keeps a denormal's fraction.
// - Underflow, masked: shift right by 1-exponent read as a signed 16-bit
//   count (negative: no shift), round to PC, exponent zero even if rounding
//   sets J. U unless rounding is directed, P if inexact, C1 if increased.
// - Unmasked O or U: the exponent is adjusted by 24576 modulo 2^15 and the
//   sign and fraction are kept.
// - C1 is written on every reply: the increment, or zero.
// The requester holds every request input until the response is taken.
// Unmeasured factors are refused: magnitude 2^16 or more, or a normal
// exponent below 16319, where the shift count would wrap.
`timescale 1ns/1ps
module palim8087_scale_round #(parameter bit SHARED_ROUND=1'b0) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_scale,
    input wire [79:0] request_a,request_b,
    input wire [1:0] request_tag_a,request_tag_b,
    input wire [5:0] request_masks,
    input wire [1:0] request_precision,request_rounding,
    output wire response_valid,
    input wire response_ready,
    output wire [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [5:0] response_exceptions,
    output reg response_write,response_c1,response_unsupported,
    output wire [71:0] round_request,
    input wire [67:0] round_response,
    // Computing, not holding a response: the shared rounder is free otherwise.
    output wire working
);
    localparam IDLE=3'd0,CLASSIFY=3'd1,FACTOR=3'd2,RANGE=3'd3,RIGHT=3'd4,ROUND=3'd5,NORMALIZE=3'd6,DONE=3'd7;
    reg [2:0] state;
    // The result is built in place: sign, exponent and the top 64 bits of work.
    reg sign;
    reg [66:0] work;
    reg [6:0] count;
    reg signed [17:0] exponent;
    assign request_ready=!initialize && step_enable && state==IDLE;
    assign response_valid=state==DONE && !initialize;
    assign working=state!=IDLE && state!=DONE;
    assign response_data={sign,exponent[14:0],work[66:3]};

    wire scale=request_scale;
    wire [79:0] a=request_a,b=request_b;
    wire [1:0] tag_a=request_tag_a,tag_b=request_tag_b,rounding=request_rounding;
    wire [5:0] masks=request_masks;
    wire a_sign=a[79];
    wire [14:0] a_exp=a[78:64],b_exp=b[78:64];
    wire a_max=a_exp==15'h7fff,b_max=b_exp==15'h7fff;
    wire a_special=tag_a==2,b_special=tag_b==2;
    wire a_denormal=a_special && a_exp==0 && a[63:0]!=0;
    wire b_denormal=scale && b_special && b_exp==0 && b[63:0]!=0;
    wire b_infinity=b_special && b_max && b[62:0]==0;
    wire a_nan=a_special && a_max && a[62:0]!=0;
    wire b_nan=scale && b_special && b_max && b[62:0]!=0;
    wire any_empty=tag_a==3 || (scale && tag_b==3);
    wire any_zero=tag_a==1 || (scale && tag_b==1);
    wire infinite_factor=scale && b_infinity && !a_nan;
    wire invalid=any_empty || a_nan || b_nan || infinite_factor;
    wire b_wins=b_nan && (!a_nan || b[62:0]>a[62:0]);
    wire [79:0] invalid_data=any_empty || infinite_factor ? 80'hffffc000000000000000 : b_wins ? b : a;
    wire [5:0] denormal_flag={4'd0,a_denormal || b_denormal,1'b0};
    wire [14:0] a_effective=a_exp==0 ? 15'd1 : a_exp;
    wire [6:0] factor_shift=7'd62-(b_exp==0 ? 7'd1 : b_exp[6:0]);
    wire factor_unmeasured=!b_denormal && (b_exp>15'h400e || b_exp<15'd16319);
    wire [15:0] integer_shift=16'd16446-{1'b0,a_effective};
    wire directed=rounding==1 || rounding==2;
    wire overflow_infinity=!(rounding==1 && !a_sign) && !(rounding==2 && a_sign);
    wire [15:0] gradual_shift=16'd1-exponent[15:0];
    wire overflow=exponent>18'sd32766,underflow=exponent<18'sd1;
    wire [14:0] wrapped=exponent[14:0]+(overflow ? -15'sd24576 : 15'sd24576);
    wire [63:0] overflow_significand=overflow_infinity ? 64'h8000000000000000 : a_denormal ? a[63:0] : 64'hffffffffffffffff;

    wire [63:0] rounded;
    wire unused_round_carry,round_inexact,round_increased,unused_round_unsupported;
    palim8087_round_port #(.SHARED(SHARED_ROUND)) rounder(.sign(a_sign),.significand_grs(work),
        .precision_control(scale ? request_precision : 2'd3),.rounding_control(rounding),
        .significand(rounded),.carry(unused_round_carry),.inexact(round_inexact),
        .magnitude_increased(round_increased),.unsupported(unused_round_unsupported),
        .shared_request(round_request),.shared_response(round_response));

    task finish(input [1:0] tag,input [5:0] flags,input write);
        begin response_tag<=tag;response_exceptions<=flags;response_write<=write;state<=DONE;end
    endtask

    always @(posedge clk)begin
        if(initialize)state<=IDLE;
        else if(state==DONE)begin if(response_ready)state<=IDLE;end
        else if(step_enable)case(state)
            IDLE: if(request_valid)begin
                response_c1<=0;response_unsupported<=0;response_exceptions<=0;state<=CLASSIFY;
            end
            CLASSIFY:
                if(any_zero)finish(tag_a,6'd0,1'b0);
                else if((a_denormal || b_denormal) && !masks[1])finish(tag_a,6'd2,1'b0);
                else if(invalid)begin
                    sign<=invalid_data[79];exponent<=$signed({3'd0,invalid_data[78:64]});work<={invalid_data[63:0],3'd0};
                    finish(2'd2,denormal_flag | 6'd1,masks[0]);
                end else if(a_special && a_max)finish(tag_a,denormal_flag,1'b0);
                else if(scale)begin
                    if(factor_unmeasured)begin response_unsupported<=1;state<=DONE;end
                    else begin
                        response_exceptions<=denormal_flag;sign<=a_sign;
                        work<={b[63:0],3'd0};count<=factor_shift;
                        exponent<=$signed({3'd0,a_effective});
                        state<=factor_shift[6] ? RANGE : FACTOR;
                    end
                end else if(integer_shift[15] || integer_shift==0)finish(tag_a,denormal_flag,1'b0);
                else begin
                    response_exceptions<=denormal_flag;sign<=a_sign;
                    work<={a[63:0],3'd0};count<=integer_shift>16'd67 ? 7'd67 : integer_shift[6:0];state<=RIGHT;
                end
            // The factor needs only work[19:3]: the sticky bit cannot reach it.
            FACTOR: if(count!=0)begin work<={1'b0,work[66:2],work[1] | work[0]};count<=count-7'd1;end
                else begin
                    exponent<=b[79] ? exponent-$signed({1'b0,work[19:3]}) : exponent+$signed({1'b0,work[19:3]});
                    state<=RANGE;
                end
            RANGE:begin
                work<={!overflow || !masks[3] ? a[63:0] : overflow_significand,3'd0};
                if(!overflow && !underflow)finish(2'd0,response_exceptions,1'b1);
                else if(!masks[overflow ? 3 : 4])begin
                    exponent<=$signed({3'd0,wrapped});
                    finish(2'd0,response_exceptions|(overflow ? 6'd8 : 6'd16),1'b1);
                end else if(overflow)begin
                    exponent<=overflow_infinity ? 18'sd32767 : 18'sd32766;
                    finish(overflow_infinity ? 2'd2 : 2'd0,response_exceptions|(directed ? 6'd32 : 6'd40),1'b1);
                end else begin
                    count<=gradual_shift[15] ? 7'd0 : gradual_shift>16'd67 ? 7'd67 : gradual_shift[6:0];
                    state<=RIGHT;
                end
            end
            RIGHT: if(count!=0)begin work<={1'b0,work[66:2],work[1] | work[0]};count<=count-7'd1;end
                else state<=ROUND;
            ROUND:begin
                response_c1<=round_increased;
                work<={rounded,3'd0};
                exponent<=scale || rounded==0 ? 18'sd0 : 18'sd16446;
                if(scale)finish(rounded==0 ? 2'd1 : 2'd2,
                    response_exceptions|(round_inexact ? 6'd32 : 6'd0)|(directed ? 6'd0 : 6'd16),1'b1);
                else if(rounded==0)finish(2'd1,response_exceptions|(round_inexact ? 6'd32 : 6'd0),1'b1);
                else begin
                    if(round_inexact)response_exceptions<=response_exceptions|6'd32;
                    state<=NORMALIZE;
                end
            end
            NORMALIZE: if(!work[66])begin work<={work[65:0],1'b0};exponent<=exponent-18'sd1;end
                else finish(2'd0,response_exceptions,1'b1);
            default: state<=IDLE;
        endcase
    end
endmodule
