// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fptan_software_profile_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_angle=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [79:0] response_x,response_y;
    wire [15:0] response_decisions;
    wire [7:0] response_cycles;
    reg [271:0] vectors[0:65535];reg [4095:0] vector_path;
    reg [79:0] expected_x,expected_y;
    reg [15:0] expected_q;reg expected_bad;reg [7:0] expected_cycles;
    integer count,i,j,checks=0,attempts,service,cut;
    palim8087_fptan_software_profile dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task value_check;begin
        require(response_valid && !working && response_x==expected_x && response_y==expected_y &&
            response_decisions==expected_q && response_unsupported==expected_bad && response_cycles==expected_cycles,
            "FPTAN software-profile result");
    end endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>65536)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_angle,expected_x,expected_y,expected_q,expected_bad,expected_cycles}=vectors[i][264:0];
            step_enable=1;response_ready=1;request_valid=1;#1;require(request_ready,"capture and previous drain");tick();
            response_ready=0;request_valid=0;request_angle=~request_angle;attempts=0;service=0;
            while(!response_valid && attempts<180)begin
                step_enable=(attempts%5)!=0;request_valid=(attempts%13)==0;
                #1;require(!request_ready,"reject overlapping requests");
                if(step_enable)service=service+1;
                tick();if(!step_enable)require(!response_valid && working,"paused work");attempts=attempts+1;
            end
            request_valid=0;require(service==expected_cycles,"enabled service count");value_check();
            step_enable=0;repeat(2)begin tick();value_check();require(!request_ready,"held result while paused");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"drain while paused");end
        end
        step_enable=1;response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=69;cut=cut+1)begin
            request_angle=80'h3ffec000000000000000;request_valid=1;tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;
            require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(75)begin tick();require(!working && !response_valid,"canceled child must not respond");end
            request_angle=0;request_valid=1;#1;require(request_ready,"recovery request");tick();request_valid=0;
            require(response_valid && !response_unsupported && response_x==80'h3fff8000000000000000 && response_y==0,"recovery result");
            response_ready=1;tick();response_ready=0;
        end
        $display("PASS FPTAN software profile: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
