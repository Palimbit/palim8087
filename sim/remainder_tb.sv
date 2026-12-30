// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module remainder_tb #(parameter integer PREPARATION_EDGES=0);
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_a=0,request_b=0;
    reg [1:0] request_tag_a=0,request_tag_b=0;
    reg [3:0] request_condition=0,request_condition_mask=0;
    reg request_underflow_mask=1,request_denormal_mask=1,fixture_invalid_mask;
    reg [1:0] request_precision=3,request_rounding=0;
    wire request_ready,response_valid,working,response_unsupported;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire [3:0] response_condition,response_condition_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    reg [287:0] vectors[0:65535];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg [3:0] expected_condition,expected_condition_mask;
    reg [5:0] expected_flags;
    reg expected_unsupported;
    reg [7:0] expected_cycles;
    integer count,i,elapsed,checks=0;
    // The unit keeps its own rounder; the shared-rounder ports stay idle.
    wire [71:0] round_request;
    wire [67:0] round_response=68'd0;
    palim8087_remainder dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition!==1'b1)$fatal(1,"%0s vector %0d result %020x expected %020x cc %x expected %x mask %x expected %x cycles %d expected %d",
                message,i,response_data,expected_data,response_condition,expected_condition,response_condition_mask,expected_condition_mask,response_cycles,expected_cycles);
        end
    endtask
    task check_result;
        begin
            require({response_data,response_tag,response_exceptions,response_unsupported,response_condition,response_condition_mask}===
                    {expected_data,expected_tag,expected_flags,expected_unsupported,expected_condition,expected_condition_mask},"exact result and original CC history policy");
            require(response_cycles==expected_cycles && int'(response_cycles)==elapsed,"work edges");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>65536)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_a,request_b,request_tag_a,request_tag_b,request_condition,request_condition_mask,request_underflow_mask,request_denormal_mask,fixture_invalid_mask,
             expected_data,expected_tag,expected_flags,expected_unsupported,expected_condition,expected_condition_mask,expected_cycles}=vectors[i][279:0];
            {request_precision,request_rounding}=vectors[i][283:280];
            expected_cycles=expected_cycles+8'(PREPARATION_EDGES);
            request_valid=1;#1;require(request_ready,"acceptance");tick();request_valid=0;elapsed=0;
            request_a=~request_a;request_b=~request_b;request_tag_a=3;request_tag_b=3;
            request_condition=~request_condition;request_condition_mask=~request_condition_mask;request_underflow_mask=~request_underflow_mask;request_denormal_mask=~request_denormal_mask;
            request_precision=~request_precision;request_rounding=~request_rounding;
            while(!response_valid)begin
                require(working && !request_ready,"operand isolation");
                if(i%101==0 && elapsed==3)begin step_enable=0;repeat(3)begin tick();require(working && !response_valid,"paused reduction");end step_enable=1;end
                tick();elapsed=elapsed+1;if(elapsed>140)$fatal(1,"reduction timeout");
            end
            check_result();
            if(i%97==0)begin request_valid=1;repeat(3)begin #1;require(!request_ready,"backpressure");tick();check_result();end request_valid=0;end
            response_ready=1;step_enable=0;tick();require(!response_valid,"paused response drain");step_enable=1;response_ready=0;
        end
        request_a=80'h403effffffffffffffff;request_b=80'h3fff8000000000000000;request_tag_a=0;request_tag_b=0;request_valid=1;
        tick();request_valid=0;repeat(3)tick();require(working,"active before cancel");initialize=1;tick();initialize=0;
        repeat(140)tick();require(!working && !response_valid,"initialize cancels remainder");
        $display("PASS remainder: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
