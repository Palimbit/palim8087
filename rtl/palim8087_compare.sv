// SPDX-License-Identifier: GPL-3.0-or-later
// 1981 S-98 comparison writes C3/C0; X fields are unaffected, not undefined.
`timescale 1ns/1ps
module palim8087_compare #(parameter bit ENABLE_F2XM1_PROMOTION=1'b0) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_a,request_b,
    input wire [1:0] request_tag_a,request_tag_b,
    input wire request_examine,request_affine,request_invalid_mask,request_denormal_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [3:0] response_condition,response_condition_mask,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    reg pending,active,sign_a,sign_b;
    reg [14:0] exponent_a,exponent_b;
    reg [63:0] significand_a,significand_b;
    reg [6:0] elapsed;
    wire a_nan=request_a[78:64]==15'h7fff && request_a[63:0]!=64'h8000000000000000;
    wire b_nan=request_b[78:64]==15'h7fff && request_b[63:0]!=64'h8000000000000000;
    wire a_infinity=request_a[78:0]==79'h7fff8000000000000000;
    wire b_infinity=request_b[78:0]==79'h7fff8000000000000000;
    wire a_pseudo=request_a[78:64]==0 && request_a[63];
    wire b_pseudo=request_b[78:64]==0 && request_b[63];
    // The F2XM1 carry form has a special tag and represents the
    // smallest normal magnitude in the masked comparison work area.
    wire promoted_a=ENABLE_F2XM1_PROMOTION && request_denormal_mask && request_tag_a==2
                    && request_a[78:0]==79'h00008000000000000000;
    wire promoted_b=ENABLE_F2XM1_PROMOTION && request_denormal_mask && request_tag_b==2
                    && request_b[78:0]==79'h00008000000000000000;
    wire a_reduced=promoted_a || (request_a[78:64]!=15'h7fff && !request_a[63] && request_a[63:0]!=0);
    wire b_reduced=promoted_b || (request_b[78:64]!=15'h7fff && !request_b[63] && request_b[63:0]!=0);
    wire a_shift=significand_a!=0 && !significand_a[63] && exponent_a>1;
    wire b_shift=significand_b!=0 && !significand_b[63] && exponent_b>1;
    wire a_zero=significand_a==0;
    wire b_zero=significand_b==0;
    wire same_magnitude=(a_zero && b_zero) || (!a_zero && !b_zero && exponent_a==exponent_b && significand_a==significand_b);
    wire magnitude_less=a_zero || (!b_zero && ({exponent_a,significand_a}<{exponent_b,significand_b}));
    wire value_less=sign_a!=sign_b ? sign_a : (sign_a ? !magnitude_less : magnitude_less);
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin pending<=0;active<=0;elapsed<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                pending<=1;elapsed<=0;response_cycles<=0;response_condition<=0;response_condition_mask<=9;
                response_exceptions<=0;response_unsupported<=0;
                if(request_examine)begin
                    if(request_tag_a==3)response_condition<=9;
                    else begin
                        response_condition_mask<=15;
                        if(request_tag_a==1 || request_a[78:0]==0)response_condition<={2'b10,request_a[79],1'b0};
                        else if(a_infinity)response_condition<={2'b01,request_a[79],1'b1};
                        else if(a_nan)response_condition<={2'b00,request_a[79],1'b1};
                        else if(request_a[78:64]==0)response_condition<={2'b11,request_a[79],1'b0};
                        else response_condition<={1'b0,request_a[63],request_a[79],1'b0};
                    end
                end else if(request_tag_a==3 || request_tag_b==3)begin
                    // Selected stack-I precedence; cross-operand D collision
                    // needs original-chip validation, as documented.
                    response_exceptions<=1;response_condition<=9;
                    if(!request_invalid_mask)response_condition_mask<=0;
                end else if((a_reduced || b_reduced) && !request_denormal_mask)begin
                    response_exceptions<=2;response_condition_mask<=0;
                end else if(a_nan || b_nan || ((!request_affine) && (a_infinity!=b_infinity)))begin
                    response_exceptions<=1;response_condition<=9;
                    if(!request_invalid_mask)response_condition_mask<=0;
                end else if(!request_affine && a_infinity && b_infinity)begin
                    response_condition<=8;
                end else if((a_pseudo && !promoted_a) || (b_pseudo && !promoted_b))begin
                    response_unsupported<=1;response_condition_mask<=0;
                end else begin
                    pending<=0;active<=1;
                    response_exceptions<=(a_reduced || b_reduced) ? 6'd2 : 6'd0;
                    sign_a<=request_a[79];sign_b<=request_b[79];
                    exponent_a<=request_a[78:64]==0 ? 15'd1 : request_a[78:64];
                    exponent_b<=request_b[78:64]==0 ? 15'd1 : request_b[78:64];
                    significand_a<=request_a[63:0];significand_b<=request_b[63:0];
                end
            end else if(active && step_enable)begin
                elapsed<=elapsed+7'd1;
                if(a_shift)begin significand_a<=significand_a<<1;exponent_a<=exponent_a-15'd1;end
                if(b_shift)begin significand_b<=significand_b<<1;exponent_b<=exponent_b-15'd1;end
                if(!a_shift && !b_shift)begin
                    active<=0;pending<=1;response_cycles<=elapsed+7'd1;
                    response_condition<=same_magnitude && (sign_a==sign_b || (a_zero && b_zero)) ? 4'd8 : value_less ? 4'd1 : 4'd0;
                end
            end
        end
    end
endmodule
