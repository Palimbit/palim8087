// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_tiny_precision_envelope_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_data=0;
    reg [1:0] request_precision=3,request_rounding=0;
    wire request_ready,response_valid,response_unsupported,response_ambiguous,working;
    wire request_underflow_mask=1'b1;
    wire response_underflow,response_c1_known,response_c1;
    wire [79:0] response_data;
    wire [7:0] response_cycles;
    reg [175:0] vectors[0:8191];reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg expected_bad,expected_amb;
    reg [7:0] expected_cycles;
    integer count,i,j,checks=0,attempts,service,cut;
    palim8087_f2xm1_tiny_precision_envelope dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task value_check;
        begin require(response_valid && !working && !response_underflow && !response_c1_known && response_data==expected_data &&
            response_unsupported==expected_bad && response_ambiguous==expected_amb && response_cycles==expected_cycles,
            "F2XM1 envelope result");end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>8192)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_data,request_precision,request_rounding,expected_data,expected_bad,expected_amb,expected_cycles}=vectors[i][173:0];
            step_enable=1;response_ready=1;request_valid=1;#1;require(request_ready,"capture and previous drain");tick();
            response_ready=0;request_valid=0;request_data=~request_data;request_precision=0;request_rounding=~request_rounding;
            attempts=0;service=0;
            while(!response_valid && attempts<150)begin
                step_enable=(attempts%5)!=0;request_valid=(attempts%13)==0;
                #1;require(!request_ready,"overlap rejected");if(step_enable)service=service+1;
                tick();if(!step_enable)require(!response_valid && working,"paused work");attempts=attempts+1;
            end
            require(response_valid,"response timeout");request_valid=0;
            require(service==expected_cycles,"enabled service count");value_check();
            step_enable=0;repeat(2)begin tick();value_check();require(!request_ready,"paused held result");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused consume");end
        end
        step_enable=1;response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=36;cut=cut+1)begin
            request_data=80'h3fbe8000000000000000;request_precision=3;request_rounding=0;request_valid=1;
            #1;require(request_ready,"cancel setup ready");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;
            require(!request_ready && !response_valid,"initialize priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(75)begin tick();require(!working && !response_valid,"no canceled response");end
            request_data=80'h3fbe8000000000000000;request_precision=3;request_rounding=0;request_valid=1;
            #1;require(request_ready,"recovery ready");tick();request_valid=0;attempts=0;
            while(!response_valid && attempts<100)begin tick();attempts=attempts+1;end
            require(response_valid,"recovery timeout");
            require(!response_unsupported && !response_ambiguous && response_data==80'h3fbdb17217f7d1cf79ac,"recovery data");
            response_ready=1;tick();response_ready=0;
        end
        $display("PASS F2XM1 tiny precision envelope: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
