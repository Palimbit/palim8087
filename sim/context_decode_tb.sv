// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_decode_tb;
    reg [7:0] opcode=0,modrm=0;
    wire supported,load_context,full_context;
    wire [6:0] operand_bytes;
    reg [9:0] vectors [0:65535];
    reg [1023:0] path;
    integer i,checks=0;
    palim8087_context_decode dut(.opcode(opcode),.modrm_header(modrm[7:3]),.*);
    initial begin
        if (!$value$plusargs("decode=%s",path)) $fatal(1,"missing decode");$readmemh(path,vectors);
        for(i=0;i<65536;i=i+1)begin
            opcode=8'(i>>8);modrm=8'(i);#1;checks=checks+1;
            if ({supported,load_context,full_context,operand_bytes}!==vectors[i]) $fatal(1,"context encoding %04x",i);
        end
        $display("PASS context decode: %0d checks",checks);$finish;
    end
endmodule
