// SPDX-License-Identifier: GPL-3.0-or-later
// Memory arithmetic/comparison uses the CPU-collected operand on the normalized
// request channel. This decoder does not perform effective-address collection.
`timescale 1ns/1ps
module palim8087_memory_decode (
    input wire [7:0] opcode,
    input wire [4:0] modrm_header,
    output wire supported,compare_operation,pop_stack,reverse_operands,
    output wire [1:0] operation,
    output reg [2:0] format,
    output reg [3:0] operand_bytes
);
    wire [2:0] group_code=modrm_header[2:0];
    assign supported=modrm_header[4:3]!=3 && (opcode==8'hd8 || opcode==8'hda || opcode==8'hdc || opcode==8'hde);
    assign compare_operation=group_code==2 || group_code==3;
    assign pop_stack=group_code==3;
    assign reverse_operands=group_code==5 || group_code==7;
    assign operation=group_code==0 ? 2'd0 : group_code==1 ? 2'd2 : group_code<6 ? 2'd1 : 2'd3;
    always_comb begin
        case(opcode)
            8'hd8:begin format=3;operand_bytes=4;end
            8'hda:begin format=1;operand_bytes=4;end
            8'hdc:begin format=4;operand_bytes=8;end
            default:begin format=0;operand_bytes=2;end
        endcase
    end
endmodule
