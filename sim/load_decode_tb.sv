// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module load_decode_tb;
    reg [7:0] opcode=0,modrm=0;
    wire supported;
    wire [2:0] format;
    wire [3:0] operand_bytes;
    reg [15:0] expected[0:65535];
    reg [4095:0] vector_path;
    integer i;
    palim8087_load_decode dut(.opcode(opcode),.modrm_header(modrm[7:3]),
                             .supported(supported),.format(format),.operand_bytes(operand_bytes));
    initial begin
        if(!$value$plusargs("decode_vectors=%s",vector_path))$fatal(1,"missing decoder vectors");
        $readmemh(vector_path,expected);
        for(i=0;i<65536;i=i+1)begin
            opcode=i/256;modrm=i%256;#1;
            if({8'd0,supported,operand_bytes,format}!==expected[i])$fatal(1,"load decode %04x",i);
        end
        $display("PASS load decode: 65536 checks");$finish;
    end
endmodule
