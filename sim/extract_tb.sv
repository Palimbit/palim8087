// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module extract_tb;
    reg [79:0] operand;
    wire [79:0] significand_data,exponent_data;
    wire [1:0] significand_tag,exponent_tag;
    wire unsupported;
    reg [255:0] vectors[0:69999];
    reg [4095:0] vector_path;
    reg [79:0] expected_sig,expected_exp;
    reg [1:0] expected_st,expected_et;
    reg expected_unsupported;
    integer count,i,checks=0;
    palim8087_extract dut(.*);
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>70000)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);
        for(i=0;i<count;i=i+1)begin
            {operand,expected_sig,expected_exp,expected_st,expected_et,expected_unsupported}=vectors[i][244:0];#1;
            checks=checks+1;
            if({significand_data,exponent_data,significand_tag,exponent_tag,unsupported}!==
               {expected_sig,expected_exp,expected_st,expected_et,expected_unsupported})
                $fatal(1,"FXTRACT vector %0d operand %020x got sig %020x exp %020x expected %020x %020x",i,operand,
                       significand_data,exponent_data,expected_sig,expected_exp);
        end
        $display("PASS extract: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
