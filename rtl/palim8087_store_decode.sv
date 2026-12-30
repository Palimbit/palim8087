// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module palim8087_store_decode (
    input wire [7:0] opcode,
    input wire [4:0] modrm_header,
    output reg supported,
    output reg [2:0] format,
    output reg [3:0] operand_bytes,
    output reg pop_stack
);
    always_comb begin
        supported=0;format=0;operand_bytes=0;pop_stack=0;
        if(modrm_header[4:3]!=3)begin
            case({opcode,modrm_header[2:0]})
                {8'hdf,3'd2},{8'hdf,3'd3}: begin supported=1;format=0;operand_bytes=2;pop_stack=modrm_header[0];end
                {8'hdb,3'd2},{8'hdb,3'd3}: begin supported=1;format=1;operand_bytes=4;pop_stack=modrm_header[0];end
                {8'hdf,3'd7}: begin supported=1;format=2;operand_bytes=8;pop_stack=1;end
                {8'hd9,3'd2},{8'hd9,3'd3}: begin supported=1;format=3;operand_bytes=4;pop_stack=modrm_header[0];end
                {8'hdd,3'd2},{8'hdd,3'd3}: begin supported=1;format=4;operand_bytes=8;pop_stack=modrm_header[0];end
                {8'hdb,3'd7}: begin supported=1;format=5;operand_bytes=10;pop_stack=1;end
                {8'hdf,3'd6}: begin supported=1;format=6;operand_bytes=10;pop_stack=1;end
                default: ;
            endcase
        end
    end
endmodule
