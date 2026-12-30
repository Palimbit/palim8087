// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module temporary64_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0,request_subtract=0;
    reg [67:0] request_a=0,request_b=0;reg signed [17:0] request_exponent=0;reg [1:0] request_rounding=0;
    wire request_ready,response_valid,response_unsupported,working;wire [79:0] response_data;wire [1:0] response_tag;wire [7:0] response_cycles;
    reg [247:0] vectors[0:19999];reg [4095:0] vector_path;
    reg [79:0] expected_data;reg [1:0] expected_tag;reg expected_bad;reg [7:0] expected_cycles;
    integer count,i,checks=0,edges,cut,j;
    palim8087_temporary64 dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d upper %0d",message,i,dut.state,dut.upper);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>20000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_a,request_b,request_subtract,request_exponent,request_rounding,expected_data,expected_tag,expected_bad,expected_cycles}=vectors[i];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_a=~request_a;request_b=~request_b;request_subtract=~request_subtract;request_exponent=131071;request_rounding=~request_rounding;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy input capture");
                if(edges==0 || dut.pack_valid)begin
                    step_enable=0;repeat(2)begin tick();require(working && !response_valid && !request_ready,"paused endpoint reply");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=139,"bounded quantization");
            end
            request_valid=0;
            require(!working && response_data==expected_data && response_tag==expected_tag && response_unsupported==expected_bad,"one-sided rational limits");
            require(response_cycles==expected_cycles && edges==int'(expected_cycles),"service count");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_data==expected_data && response_unsupported==expected_bad,"held temporary");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=139;cut=cut+1)begin
            request_a=2;request_b=0;request_subtract=0;request_exponent=0;request_rounding=0;request_valid=1;tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;repeat(141)begin tick();require(!working && !response_valid,"no canceled temporary");end
            request_a=0;request_b=0;request_valid=1;tick();request_valid=0;edges=0;
            while(!response_valid)begin tick();edges=edges+1;require(edges<=5,"zero recovery bound");end
            require(!response_unsupported && response_data==0 && response_tag==1 && response_cycles==5,"zero recovery");response_ready=1;tick();response_ready=0;
        end
        $display("PASS temporary64: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
