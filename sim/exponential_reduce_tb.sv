// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module exponential_reduce_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [67:0] request_value=0;
    reg [3:0] request_first_index=0;
    wire request_ready,response_valid,working,response_unsupported;
    wire [67:0] response_value;
    wire [15:0] response_decisions;
    wire [4:0] response_cycles;
    reg [163:0] vectors[0:9999];reg [4095:0] vector_path;
    reg [67:0] expected_value;
    reg [15:0] expected_decisions;
    reg [4:0] expected_cycles;
    reg expected_unsupported;
    integer count,i,checks=0,edges,j,cut;
    palim8087_exponential_reduce dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d index %0d",message,i,dut.index);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>10000)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_value,request_first_index,expected_value,expected_decisions,expected_cycles,expected_unsupported}=vectors[i][161:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_value=68'hfffffffffffffffff;request_first_index=0;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy excludes replacement");
                if(edges==0 || (edges==5 && i%7==0))begin
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid && !request_ready,"paused reduction");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=16,"bounded reduction");
            end
            request_valid=0;
            require(!working && response_cycles==expected_cycles && edges==int'(expected_cycles),"index-dependent service count");
            require(response_value==expected_value && response_decisions==expected_decisions && response_unsupported==expected_unsupported,"fraction conservation and decisions");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_value==expected_value && response_decisions==expected_decisions,"held reply");end
            if(i%13==0)begin response_ready=1;tick();response_ready=0;require(!response_valid && !working,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=16;cut=cut+1)begin
            request_value=68'h7ffffffffffffffff;request_first_index=0;request_valid=1;#1;require(request_ready,"cancel admission");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            step_enable=0;initialize=1;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"reset priority");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(18)begin tick();require(!working && !response_valid,"no canceled result");end
            request_value=1;request_first_index=15;request_valid=1;#1;require(request_ready,"recovery admission");tick();request_valid=0;tick();
            require(response_valid && response_value==1 && response_decisions==0 && response_cycles==1,"last-index recovery");response_ready=1;tick();response_ready=0;
        end
        $display("PASS exponential reduce: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
