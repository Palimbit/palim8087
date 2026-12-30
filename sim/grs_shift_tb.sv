// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module grs_shift_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [67:0] request_word=0;reg request_left=0;reg [7:0] request_distance=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [67:0] response_word;wire [6:0] response_cycles;
    reg [155:0] vectors[0:99999];reg [4095:0] vector_path;
    reg [67:0] expected_word;reg [6:0] expected_cycles;reg expected_bad;
    integer count,i,edges,checks=0,cut,j;
    palim8087_grs_shift dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>100000)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_word,request_left,request_distance,expected_word,expected_cycles,expected_bad}=vectors[i][152:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"simultaneous drain/capture");tick();response_ready=0;
            request_word=~request_word;request_left=~request_left;request_distance=~request_distance;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy rejects live inputs");
                if(edges==0 || (edges==11 && i%13==0))begin
                    step_enable=0;repeat(2)begin tick();require(working && !response_valid && !request_ready,"paused transfer");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=68,"bounded transfer");
            end
            request_valid=0;
            require(!working && response_word==expected_word && response_unsupported==expected_bad,"rational tail transfer");
            require(edges==int'(expected_cycles) && response_cycles==expected_cycles,"service cadence");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_word==expected_word &&
                response_cycles==expected_cycles && response_unsupported==expected_bad,"held reply");end
            if(i%17==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=67;cut=cut+1)begin
            request_word=68'h80000000000000000;request_left=0;request_distance=255;request_valid=1;#1;require(request_ready,"cancel capture");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();step_enable=0;initialize=1;request_valid=1;response_ready=1;
            #1;require(!request_ready && !response_valid,"INIT priority");tick();initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(70)begin tick();require(!working && !response_valid,"canceled reply");end
        end
        $display("PASS grs shift: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
