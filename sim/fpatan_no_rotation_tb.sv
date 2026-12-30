// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fpatan_no_rotation_tb #(parameter bit CANCELLATIONS=1);
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    wire [66:0] request_q67=0;
    wire [5:0] request_gap=0;
    wire request_shift=0,request_rotation=0,request_gap14=0;
    reg [1:0] request_precision;
    reg [5:0] request_no_rotation_gap;
    wire request_no_rotation=request_no_rotation_gap!=0;
    wire request_equal=request_no_rotation_gap==0;
    wire request_underflow=0,request_underflow_masked=0;
    wire [15:0] request_underflow_gap=0;
    wire [1:0] request_rounding=0;
    wire response_increment;
    wire request_vectoring=0;
    wire [3:0] request_raw_gap=0;
    reg [63:0] request_a,request_b;
    wire request_ready,response_valid,working;
    wire [79:0] response_data;
    palim8087_fpatan_pc64_general #(.ENABLE_NO_ROTATION(1'b1)) dut(.*);
    reg [224:0] vectors[0:32767];
    reg [79:0] expected;
    reg [8:0] expected_edges;
    reg [1023:0] fixture;
    integer count,index,checks=0,enabled_edges,cycles,phase;
    task tick;begin @(posedge clk);#1;end endtask
    task check(input bit condition,input [511:0] message);
        begin checks=checks+1;if(!condition)$fatal(1,"case %0d state %0d: %s got %020h expected %020h",index,dut.state,message,response_data,expected);end
    endtask
    task start;
        begin
            check(request_ready && !response_valid && !working,"idle ready");
            step_enable=1;request_valid=1;tick();request_valid=0;
            check(working && !request_ready && !response_valid,"accepted");
        end
    endtask
    task finish_case;
        begin
            enabled_edges=0;cycles=0;
            while(!response_valid && cycles<700)begin
                step_enable=(cycles%19!=5 && cycles%19!=6);
                if(step_enable)enabled_edges=enabled_edges+1;
                tick();cycles=cycles+1;
                check(!response_valid || enabled_edges==expected_edges,"response only at path-specific enabled edge");
            end
            check(response_valid && !working && !request_ready && enabled_edges==expected_edges,"final valid");
            check(response_data===expected,"exact result");
            response_ready=1;step_enable=0;
            repeat(3)begin tick();check(response_valid && response_data===expected && !request_ready,"held response while disabled");end
            step_enable=1;tick();response_ready=0;
            check(request_ready && !response_valid && !working,"response consumed");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",fixture) || !$value$plusargs("count=%d",count))$fatal(1,"fixture required");
        if(count<1 || count>32768)$fatal(1,"bad count");
        $readmemh(fixture,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(index=0;index<count;index=index+1)begin
            {request_a,request_b,request_no_rotation_gap,request_precision,expected,expected_edges}=vectors[index];
            start();finish_case();
        end
        // First four fixtures: PC24, corrected PC53, short PC53, equality.
        if(CANCELLATIONS)for(index=0;index<4;index=index+1)begin
            {request_a,request_b,request_no_rotation_gap,request_precision,expected,expected_edges}=vectors[index];
            for(phase=1;phase<=25;phase=phase+1)
                if((index==3 && phase==25) ||
                   (index!=3 && (phase==13 || phase==23 || phase==24)) ||
                   (index==1 && phase<=7))begin
                    start();cycles=0;
                    while(dut.state!=5'(phase) && cycles<700)begin tick();cycles=cycles+1;end
                    check(cycles<700 && !response_valid,"cancel phase reached");
                    step_enable=0;repeat(3)begin tick();check(dut.state==5'(phase) && !response_valid,"phase held");end
                    initialize=1;tick();initialize=0;
                    check(request_ready && !working && !response_valid,"reset cancels while disabled");
                    step_enable=1;repeat(3)begin tick();check(!response_valid && request_ready,"no stale response");end
                    start();finish_case();
                end
        end
        $display("PASS FPATAN no rotation: %0d checks, %0d vectors, 17 cancellations",checks,count);$finish;
    end
endmodule
