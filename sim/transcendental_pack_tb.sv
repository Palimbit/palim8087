// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module transcendental_pack_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    wire request_ready,response_valid,working;
    reg request_sign=0;
    reg [67:0] request_magnitude=0;
    reg signed [17:0] request_exponent=0;
    reg [1:0] request_precision=3,request_rounding=0;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire response_inexact,response_magnitude_increased,response_unsupported;
    wire [6:0] response_cycles;
    reg [183:0] vectors[0:199999];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg expected_inexact,expected_increased,expected_unsupported;
    reg [6:0] expected_cycles;
    reg [67:0] held_magnitude;
    reg [6:0] held_elapsed;
    integer count,i,checks=0,timeout;
    palim8087_transcendental_pack dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    task send(input [67:0] magnitude,input signed [17:0] exponent);
        begin
            request_magnitude=magnitude;request_exponent=exponent;request_valid=1;#1;
            require(request_ready,"request admission");tick();request_valid=0;
        end
    endtask
    task await_response;
        begin
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>75)$fatal(1,"response timeout");end
        end
    endtask
    task drain;
        begin response_ready=1;tick();response_ready=0;require(!response_valid && !working,"single completed transaction");end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>200000)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_magnitude,request_exponent,request_sign,request_precision,request_rounding,
             expected_data,expected_tag,expected_inexact,expected_increased,expected_unsupported,expected_cycles}=vectors[i][182:0];
            request_valid=1;#1;require(request_ready,"idle ready");tick();request_valid=0;
            // All request inputs may change immediately after capture.
            request_magnitude=68'hfffffffffffffffff;request_exponent=-18'sd99999;
            request_sign=~request_sign;request_precision=1;request_rounding=3;
            if(working && i%17==0)begin
                held_magnitude=dut.magnitude;held_elapsed=dut.elapsed;
                step_enable=0;repeat(3)begin tick();require(working && !response_valid && !request_ready && dut.magnitude==held_magnitude && dut.elapsed==held_elapsed,"paused normalization");end
                step_enable=1;
            end
            await_response();
            require(!request_ready && !working,"held reply owns interface");
            require({response_data,response_tag,response_inexact,response_magnitude_increased,response_unsupported}===
                    {expected_data,expected_tag,expected_inexact,expected_increased,expected_unsupported},"rational interval packing");
            require(response_cycles==expected_cycles,"enabled service edges, not original chip clocks");
            if(i%127==0)begin
                step_enable=0;request_valid=1;
                repeat(3)begin tick();require(response_valid && !request_ready && response_data==expected_data && response_cycles==expected_cycles,"held response rejects replay");end
                request_valid=0;
                // Draining a reply does not require the work clock enable.
                drain();step_enable=1;
            end else drain();
        end
        request_sign=0;request_precision=3;request_rounding=0;
        // INIT cancels long normalization, packing and a held immediate reply.
        send(68'd2,18'sd65);tick();require(working,"long normalization active");
        initialize=1;tick();initialize=0;require(!working && !response_valid,"INIT cancels normalization");
        send(68'd1<<66,0);tick();require(dut.state==2,"packing phase reached");
        initialize=1;tick();initialize=0;require(!working && !response_valid,"INIT cancels packing");
        send(0,0);require(response_valid,"immediate exact zero reply");
        initialize=1;tick();initialize=0;require(!response_valid,"INIT flushes held reply");
        // A drained reply and new request may share the same edge.
        send(0,0);response_ready=1;send(68'd1<<66,0);response_ready=0;
        await_response();require(response_data==80'h3fff8000000000000000 && !response_unsupported,"simultaneous drain and capture");drain();
        repeat(4)tick();require(!response_valid,"no abandoned completion");
        $display("PASS transcendental pack: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
