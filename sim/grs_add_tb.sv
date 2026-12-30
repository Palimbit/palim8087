// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module grs_add_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0,request_subtract=0;
    reg [67:0] request_a=0,request_b=0;
    wire request_ready,response_valid,response_negative,response_unsupported,working;
    wire [67:0] response_word;wire [1:0] response_cycles;
    reg [211:0] vectors[0:19999];reg [4095:0] vector_path;
    reg [67:0] expected_word;reg expected_negative,expected_bad;reg [1:0] expected_cycles;
    integer count,i,checks=0,edges,cut,j;
    palim8087_grs_add dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>20000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_a,request_b,request_subtract,expected_word,expected_negative,expected_bad,expected_cycles}=vectors[i][208:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_a=~request_a;request_b=~request_b;request_subtract=~request_subtract;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy excludes live replacement");
                step_enable=0;repeat(2)begin tick();require(working && !request_ready && !response_valid,"paused arithmetic");end
                step_enable=1;tick();edges=edges+1;require(edges<=3,"bounded service count");
            end
            request_valid=0;
            require(!working && response_word==expected_word && response_negative==expected_negative && response_unsupported==expected_bad,"Cartesian rational result class");
            require(response_cycles==expected_cycles && edges==int'(expected_cycles),"service count");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_word==expected_word &&
                response_negative==expected_negative && response_unsupported==expected_bad,"held signed result");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=3;cut=cut+1)begin
            request_a=1;request_b=4;request_subtract=1;request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(5)begin tick();require(!working && !response_valid,"no canceled result");end
        end
        $display("PASS grs add: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
