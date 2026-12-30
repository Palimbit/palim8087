// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module control_decode_tb;
    reg [7:0] opcode=0,modrm=0;
    wire [3:0] operation;
    wire supported,memory_read,memory_write;
    wire [2:0] stack_index;
    reg [15:0] expected [0:65535];
    reg [15:0] actual;
    reg [4095:0] vectors;
    integer instruction,checks=0;
    palim8087_control_decode dut(.*);
    initial begin
        if(!$value$plusargs("vectors=%s",vectors)) $fatal(1,"missing vectors");
        $readmemh(vectors,expected);
        // Every possible two-byte sequence, including modern instructions and
        // neighboring reserved encodings, must be classified explicitly.
        for(instruction=0;instruction<65536;instruction=instruction+1) begin
            opcode=instruction/256;modrm=instruction%256;#1;
            actual={9'b0,supported,memory_read,memory_write,operation};
            if(actual !== expected[instruction])
                $fatal(1,"decode %04x actual %04x expected %04x",instruction,actual,expected[instruction]);
            if(stack_index !== modrm[2:0]) $fatal(1,"register index");
            checks=checks+2;
        end
        $display("PASS control decode: %0d checks",checks);$finish;
    end
endmodule
