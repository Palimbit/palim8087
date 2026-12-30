// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module arithmetic_special_tb #(parameter integer MAX_VECTORS=4096);
    reg [79:0] operand_a,operand_b;
    reg [1:0] operation;
    reg affine_infinity,denormal_mask;
    wire handled;
    wire [79:0] result_data;
    wire [1:0] result_tag;
    wire [5:0] exceptions;
    reg [255:0] vectors[0:MAX_VECTORS-1];
    reg [4095:0] vector_path;
    reg expected_handled;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg [5:0] expected_flags;
    integer i,count,checks=0;
    palim8087_arithmetic_special dut(.*);
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing fixtures");
        if(count>MAX_VECTORS || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);
        for(i=0;i<count;i=i+1)begin
            {operation,operand_a,operand_b,affine_infinity,denormal_mask,
             expected_handled,expected_data,expected_tag,expected_flags}=vectors[i][252:0];#1;
            checks=checks+1;
            if(handled!==expected_handled)$fatal(1,"handled classification vector %0d",i);
            if(handled)begin
                checks=checks+3;
                if(result_data!==expected_data || result_tag!==expected_tag || exceptions!==expected_flags)
                    $fatal(1,"special response vector %0d payload %020x expected %020x flags %02x expected %02x",i,result_data,expected_data,exceptions,expected_flags);
            end
        end
        $display("PASS arithmetic special: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
