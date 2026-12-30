// SPDX-License-Identifier: GPL-3.0-or-later
// Initial register arithmetic subset; outside coverage is not silicon-invalid.
`timescale 1ns/1ps
module palim8087_arithmetic_decode (
    input wire [7:0] opcode, modrm,
    output wire supported,
    output wire [1:0] operation,
    output wire reverse_operands, destination_indexed, pop_stack,
    output wire [2:0] stack_index
);
    wire [2:0] group_code=modrm[5:3];
    assign supported=modrm[7:6]==3 && (opcode==8'hd8 || opcode==8'hdc || opcode==8'hde) &&
                     (group_code==0 || group_code==1 || group_code>=4);
    assign operation=group_code==0 ? 2'd0 : group_code==1 ? 2'd2 :
                     group_code<6 ? 2'd1 : 2'd3;
    // A always starts as ST(0), B as ST(i). This definition deliberately
    // accounts for the reversed DC/DE mnemonic naming relative to D8.
    assign reverse_operands=group_code==5 || group_code==7;
    assign destination_indexed=opcode!=8'hd8;
    assign pop_stack=opcode==8'hde;
    assign stack_index=modrm[2:0];
endmodule
