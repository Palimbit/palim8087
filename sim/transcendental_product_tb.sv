// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module transcendental_product_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [63:0] request_a=0,request_b=0;
    wire request_ready,response_valid,working;
    wire [127:0] response_product;
    wire [5:0] response_cycles;
    reg [255:0] vectors[0:29999];
    reg [4095:0] vector_path;
    reg [127:0] expected,held;
    integer count,i,checks=0,enabled_edges,j,cut;
    palim8087_transcendental_product dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>30000)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_a,request_b,expected}=vectors[i];
            // Most requests drain the previous result and capture on one edge.
            response_ready=1;request_valid=1;#1;require(request_ready,"capture or simultaneous drain/capture");
            tick();response_ready=0;require(working && !response_valid,"captured operation");
            request_a=~request_a;request_b=64'h123456789abcdef0;
            enabled_edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy blocks changing held requests");
                if(enabled_edges==0 || (enabled_edges==7 && i%31==0))begin
                    step_enable=0;held=response_product;
                    repeat(3)begin tick();require(working && !response_valid && !request_ready && response_product==held,"paused datapath");end
                    step_enable=1;
                end
                tick();enabled_edges=enabled_edges+1;
                require(enabled_edges<=33,"bounded completion");
            end
            request_valid=0;
            require(enabled_edges==33 && response_cycles==33 && !working,"exact service edge count");
            require(response_product==expected,"all 128 product bits");
            require(!request_ready,"held result blocks replacement");
            if(i%17==0)begin
                step_enable=0;held=response_product;
                repeat(3)begin tick();require(response_valid && response_product==held && !request_ready,"held response while paused");end
                step_enable=1;
            end
            if(i%19==0)begin
                step_enable=0;response_ready=1;tick();response_ready=0;
                require(!response_valid && !working && !request_ready,"response drains with service paused");step_enable=1;
            end
        end
        response_ready=1;tick();response_ready=0;
        // Reset cancels every work edge and a completed, unconsumed result.
        for(cut=0;cut<=33;cut=cut+1)begin
            request_a=64'hffffffffffffffff;request_b=64'hffffffffffffffff;
            request_valid=1;#1;require(request_ready,"cancel capture");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            step_enable=0;initialize=1;request_valid=1;response_ready=1;#1;
            require(!request_ready && !response_valid,"INIT gates handshakes");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(35)begin tick();require(!working && !response_valid && request_ready,"canceled operation never completes");end
        end
        $display("PASS transcendental product: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
