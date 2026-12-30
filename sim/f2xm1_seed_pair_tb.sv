// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_seed_pair_tb;
    parameter TEST_CHAIN=0,QUADRATIC32=0,SHORT34=0;
    localparam MAX_SERVICE=TEST_CHAIN ? 196 : 158;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [83:0] request=0;
    wire request_ready,response_valid,response_bad,working;
    wire [7:0] response_cycles;
    wire [307:0] result;
    generate if(TEST_CHAIN)begin:chain_test
        wire [86:0] nlo,nhi;wire [66:0] dlo,dhi;
        palim8087_f2xm1_reciprocal_words #(.EXPERIMENTAL_QUADRATIC32(QUADRATIC32),.EXPERIMENTAL_SHORT_MULTIPLY34(SHORT34)) dut(
            .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(request_valid),.request_ready(request_ready),
            .request_value(request[83:16]),.request_first_index(request[15:12]),
            .response_valid(response_valid),.response_ready(response_ready),.response_numerator_lower(nlo),.response_numerator_upper(nhi),
            .response_denominator_lower(dlo),.response_denominator_upper(dhi),.response_unsupported(response_bad),
            .response_cycles(response_cycles),.working(working));
        assign result={nlo,nhi,dlo,dhi};
    end else begin:pair_test
        wire [79:0] data;wire [68:0] n;wire [66:0] dlo,dhi;wire [15:0] decisions;
        palim8087_f2xm1_seed_pair #(.EXPERIMENTAL_QUADRATIC32(QUADRATIC32),.EXPERIMENTAL_SHORT_MULTIPLY34(SHORT34)) dut(
            .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(request_valid),.request_ready(request_ready),
            .request_value(request[83:16]),.request_decisions(request[15:0]),
            .response_valid(response_valid),.response_ready(response_ready),.response_data(data),.response_numerator(n),
            .response_denominator_lower(dlo),.response_denominator_upper(dhi),.response_decisions(decisions),.response_unsupported(response_bad),
            .response_cycles(response_cycles),.working(working));
        assign result={9'd0,data,n,dlo,dhi,decisions};
    end endgenerate
    reg [400:0] vectors[0:8191];reg [4095:0] path;
    reg [307:0] expected;
    reg expected_bad;reg [7:0] expected_cycles;
    integer count,i,j,attempts,service,cut,checks=0;
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task value_check;
        begin require(response_valid && !working && result==expected && response_bad==expected_bad &&
            response_cycles==expected_cycles,"seed pair/chain result");end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>8192)$fatal(1,"fixture count");$readmemh(path,vectors,0,count-1);
        initialize=1;tick();tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request,expected,expected_bad,expected_cycles}=vectors[i];
            step_enable=1;response_ready=1;request_valid=1;#1;require(request_ready,"request ready");tick();
            response_ready=0;request_valid=0;request=~request;attempts=0;service=0;
            while(!response_valid && attempts<400)begin
                step_enable=attempts%5!=0;request_valid=attempts%13==0;#1;require(!request_ready,"overlap rejected");
                if(step_enable)service=service+1;tick();
                if(!step_enable)require(working && !response_valid,"paused work");attempts=attempts+1;
            end
            require(response_valid && service==expected_cycles,"enabled service count");request_valid=0;value_check();
            step_enable=0;repeat(2)begin tick();value_check();require(!request_ready,"held result");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused consume");end
        end
        step_enable=1;response_ready=1;tick();response_ready=0;
        {request,expected,expected_bad,expected_cycles}=vectors[0];
        require(expected_cycles==MAX_SERVICE,"maximum-service fixture");
        for(cut=0;cut<=MAX_SERVICE;cut=cut+1)begin
            request_valid=1;#1;require(request_ready,"cancel request ready");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;
            require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(205)begin tick();require(!working && !response_valid,"canceled work");end
            request_valid=1;tick();request_valid=0;attempts=0;
            while(!response_valid && attempts<250)begin tick();attempts=attempts+1;end
            require(response_valid,"recovery timeout");value_check();response_ready=1;tick();response_ready=0;
        end
        $display("PASS seed pair/chain: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
