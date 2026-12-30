// SPDX-License-Identifier: GPL-3.0-or-later
// Round a normalized positive magnitude plus guard/round/sticky bits.
// Range exceptions require a separate original-8087 exception policy.
`timescale 1ns/1ps
module palim8087_round (
    input wire sign,
    input wire [66:0] significand_grs,
    input wire [1:0] precision_control,
    input wire [1:0] rounding_control,
    output reg [63:0] significand,
    output reg carry,
    output reg inexact,
    output reg magnitude_increased,
    output wire unsupported
);
    reg [66:0] discarded_mask;
    reg [64:0] retained, rounded;
    reg guard_bit, below_guard;
    reg [5:0] trailing;
    assign unsupported=precision_control==2'b01;
    always_comb begin
        case(precision_control)
            2'b00: trailing=6'd40;
            2'b10: trailing=6'd11;
            default: trailing=0;
        endcase
        discarded_mask=(67'd1 << (trailing+6'd3))-67'd1;
        retained={1'b0,significand_grs[66:3]} >> trailing;
        guard_bit=significand_grs[{1'b0,trailing}+7'd2];
        below_guard=|(significand_grs & (discarded_mask >> 1));
        inexact=|(significand_grs & discarded_mask);
        case(rounding_control)
            2'b00: magnitude_increased=guard_bit && (below_guard || retained[0]);
            2'b01: magnitude_increased=sign && inexact;
            2'b10: magnitude_increased=!sign && inexact;
            default: magnitude_increased=0;
        endcase
        rounded=(retained+{64'd0,magnitude_increased}) << trailing;
        carry=rounded[64];
        significand=carry ? rounded[64:1] : rounded[63:0];
    end
endmodule
