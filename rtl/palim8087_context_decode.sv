// SPDX-License-Identifier: GPL-3.0-or-later
// Original 8087 14/94-byte memory instructions; WAIT is supplied by the CPU.
`timescale 1ns/1ps
module palim8087_context_decode (
    input wire [7:0] opcode,
    input wire [4:0] modrm_header,
    output wire supported,load_context,full_context,
    output wire [6:0] operand_bytes
);
    assign supported=modrm_header[4:3]!=2'b11 && (opcode==8'hd9 || opcode==8'hdd) &&
        (modrm_header[2:0]==3'd4 || modrm_header[2:0]==3'd6);
    assign load_context=supported && modrm_header[2:0]==3'd4;
    assign full_context=supported && opcode==8'hdd;
    assign operand_bytes=!supported ? 7'd0 : full_context ? 7'd94 : 7'd14;
endmodule
