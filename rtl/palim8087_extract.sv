// SPDX-License-Identifier: GPL-3.0-or-later
// Original 8087 S-35 extraction, currently normal finite and true signed zero.
// Two exact temporary-real results; no PC/RC rounding and no modern zero rule.
`timescale 1ns/1ps
module palim8087_extract (
    input wire [79:0] operand,
    output reg [79:0] significand_data,exponent_data,
    output reg [1:0] significand_tag,exponent_tag,
    output reg unsupported
);
    wire signed [15:0] unbiased=$signed({1'b0,operand[78:64]})-16'sd16383;
    wire [15:0] magnitude=unbiased[15] ? (~$unsigned(unbiased)+16'd1) : $unsigned(unbiased);
    reg [5:0] position;
    reg found;
    integer bit_index;
    always_comb begin
        position=0;found=0;
        for(bit_index=15;bit_index>=0;bit_index=bit_index-1)begin
            if(!found && magnitude[bit_index])begin position=6'(bit_index);found=1;end
        end
        significand_data=0;exponent_data=0;
        significand_tag=3;exponent_tag=3;unsupported=0;
        if(operand[78:0]==0)begin
            significand_data={operand[79],79'd0};exponent_data={operand[79],79'd0};
            significand_tag=1;exponent_tag=1;
        end else if(operand[78:64]!=0 && operand[78:64]!=15'h7fff && operand[63])begin
            significand_data={operand[79],15'h3fff,operand[63:0]};significand_tag=0;
            if(magnitude!=0)begin
                exponent_data={unbiased[15],(15'd16383+{9'd0,position}),( {48'd0,magnitude} << (6'd63-position))};
                exponent_tag=0;
            end else exponent_tag=1;
        end else unsupported=1;
    end
endmodule
