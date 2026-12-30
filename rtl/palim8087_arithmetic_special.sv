// SPDX-License-Identifier: GPL-3.0-or-later
// Original-8087 pre-arithmetic special-value policy. Empty tags are handled
// first by the stack sequencer; this module must never inspect an empty value.
`timescale 1ns/1ps
module palim8087_arithmetic_special (
    input wire [79:0] operand_a,operand_b,
    input wire [1:0] operation,
    input wire affine_infinity,denormal_mask,
    output reg handled,
    output reg [79:0] result_data,
    output reg [1:0] result_tag,
    output reg [5:0] exceptions
);
    wire a_denormal=operand_a[78:64]==0 && operand_a[63:0]!=0;
    wire b_denormal=operand_b[78:64]==0 && operand_b[63:0]!=0;
    wire a_nan=operand_a[78:64]==15'h7fff && operand_a[63:0]!=64'h8000000000000000;
    wire b_nan=operand_b[78:64]==15'h7fff && operand_b[63:0]!=64'h8000000000000000;
    wire a_infinity=operand_a[78:0]==79'h7fff8000000000000000;
    wire b_infinity=operand_b[78:0]==79'h7fff8000000000000000;
    wire a_zero=operand_a[78:0]==0;
    wire b_zero=operand_b[78:0]==0;
    wire b_unnormal=operand_b[78:64]!=15'h7fff && !operand_b[63] && !b_zero;
    wire a_unnormal=operand_a[78:64]!=15'h7fff && !operand_a[63] && !a_zero;
    // S-71/S-73 X/Y include nonzero finite unnormals. Pseudo-zeros and
    // raw denormals stay excluded from this bounded special-value path.
    wire a_nonzero_unnormal=a_unnormal && !a_denormal && operand_a[63:0]!=0;
    wire b_nonzero_unnormal=b_unnormal && !b_denormal && operand_b[63:0]!=0;
    wire unnormal_special=(a_nonzero_unnormal && (b_infinity || (operation==3 && b_zero))) ||
                          (b_nonzero_unnormal && a_infinity && operation!=3);
    wire effective_b_sign=operand_b[79] ^ (operation==1);
    wire exclusive_sign=operand_a[79]^operand_b[79];
    always_comb begin
        handled=1;result_data=80'hffffc000000000000000;result_tag=2;exceptions=0;
        if((a_denormal || b_denormal) && !denormal_mask)begin
            // Unmasked D precedes NaN/arithmetic I; stack-I was handled outside.
            exceptions=2;result_data=0;result_tag=3;
        end else if(a_nan || b_nan)begin
            exceptions=1;
            if(!b_nan || (a_nan && operand_a[78:0]>operand_b[78:0]))result_data=operand_a;
            else result_data=operand_b;
            // Equal-magnitude NANs with different signs need a chip tie rule.
            if(a_nan && b_nan && operand_a[78:0]==operand_b[78:0] && operand_a[79]!=operand_b[79])handled=0;
        end else if(operation==3 && b_unnormal)begin
            exceptions=1;
        end else if(operation==2 && ((a_nonzero_unnormal && b_zero) || (b_nonzero_unnormal && a_zero)))begin
            result_data={exclusive_sign,79'd0};result_tag=1;
        end else if((a_unnormal || b_unnormal || a_denormal || b_denormal) && !unnormal_special)begin
            // Reduced-significance arithmetic, including pseudo-zero
            // combinations, needs the unnormal datapath; do not normalize it
            // away or guess an infinity result in this pre-handler.
            handled=0;
        end else if(operation<2 && a_infinity && b_infinity)begin
            if(!affine_infinity || operand_a[79]!=effective_b_sign)exceptions=1;
            else result_data=operand_a;
        end else if(operation==2 && ((a_infinity && b_zero) || (b_infinity && a_zero)))begin
            exceptions=1;
        end else if(operation==3 && ((a_infinity && b_infinity) || (a_zero && b_zero)))begin
            exceptions=1;
        end else if(operation<2 && (a_infinity || b_infinity))begin
            result_data={a_infinity ? operand_a[79] : effective_b_sign,15'h7fff,64'h8000000000000000};
        end else if(operation==2 && (a_infinity || b_infinity))begin
            result_data={exclusive_sign,15'h7fff,64'h8000000000000000};
        end else if(operation==3 && a_infinity)begin
            result_data={exclusive_sign,15'h7fff,64'h8000000000000000};
        end else if(operation==3 && b_infinity)begin
            result_data={exclusive_sign,79'd0};result_tag=1;
        end else if(operation==3 && b_zero)begin
            // Only a finite, nonzero dividend produces Z.
            result_data={exclusive_sign,15'h7fff,64'h8000000000000000};exceptions=4;
        end else handled=0;
    end
endmodule
