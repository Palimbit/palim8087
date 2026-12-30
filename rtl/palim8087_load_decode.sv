// SPDX-License-Identifier: GPL-3.0-or-later
// Memory-load subset. Effective address and operand collection are external.
`timescale 1ns/1ps
module palim8087_load_decode (
    input wire [7:0] opcode,
    input wire [4:0] modrm_header,
    output reg supported,
    output reg [2:0] format,
    output reg [3:0] operand_bytes
);
    wire memory_operand=modrm_header[4:3]!=2'b11;
    wire [2:0] group_number=modrm_header[2:0];
    always_comb begin
        supported=0;format=0;operand_bytes=0;
        if(memory_operand) begin
            if(opcode==8'hdf && group_number==0) begin supported=1;format=0;operand_bytes=2;end
            else if(opcode==8'hdb && group_number==0) begin supported=1;format=1;operand_bytes=4;end
            else if(opcode==8'hdf && group_number==5) begin supported=1;format=2;operand_bytes=8;end
            else if(opcode==8'hd9 && group_number==0) begin supported=1;format=3;operand_bytes=4;end
            else if(opcode==8'hdd && group_number==0) begin supported=1;format=4;operand_bytes=8;end
            else if(opcode==8'hdb && group_number==5) begin supported=1;format=5;operand_bytes=10;end
            else if(opcode==8'hdf && group_number==4) begin supported=1;format=6;operand_bytes=10;end
        end
    end
endmodule
