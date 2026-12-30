// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module rounding_grs_tb;
    reg sign;
    reg [66:0] significand_grs;
    reg [1:0] precision_control,rounding_control;
    wire [63:0] significand;
    wire carry,inexact,magnitude_increased,unsupported;
    reg [63:0] expected;
    reg expected_carry,expected_inexact,expected_increased,expected_unsupported;
    reg [139:0] vectors[0:199999];
    reg [4095:0] vector_path;
    integer count,i,checks=0;
    palim8087_round dut(.*);
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>200000)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);
        for(i=0;i<count;i=i+1)begin
            {significand_grs,sign,precision_control,rounding_control,expected,
             expected_carry,expected_inexact,expected_increased,expected_unsupported}=vectors[i];#1;
            checks=checks+1;
            if(unsupported!==expected_unsupported)$fatal(1,"PC qualification vector %0d",i);
            if(!expected_unsupported)begin
                checks=checks+1;
                if({significand,carry,inexact,magnitude_increased}!==
                   {expected,expected_carry,expected_inexact,expected_increased})
                    $fatal(1,"rounding vector %0d PC %0d RC %0d sign %0d GRS %h",i,precision_control,rounding_control,sign,significand_grs);
            end
        end
        $display("PASS rounding GRS: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
