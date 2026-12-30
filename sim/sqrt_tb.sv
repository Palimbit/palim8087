// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module sqrt_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_data=0;
    reg [1:0] request_precision=0,request_rounding=0;
    reg request_affine=0,request_denormal_mask=1;
    wire request_ready,response_valid,working,response_unsupported,response_magnitude_increased;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire [5:0] response_exceptions;
    wire [6:0] response_cycles;
    reg [191:0] vectors[0:4095];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg [5:0] expected_flags;
    reg expected_unsupported,expected_increased;
    reg [6:0] expected_cycles;
    integer count,i,elapsed,checks=0;
    // The unit keeps its own rounder; the shared-rounder ports stay idle.
    wire [71:0] round_request;
    wire [67:0] round_response=68'd0;
    palim8087_sqrt dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition!==1'b1)$fatal(1,"%0s vector %0d check %0d got=%020x expected=%020x flags=%02x expected=%02x",
                                      message,i,checks,response_data,expected_data,response_exceptions,expected_flags);
        end
    endtask
    task check_result;
        begin
            require(response_data===expected_data,"exact rounded square root");
            require(response_tag===expected_tag,"tag");
            require(response_exceptions===expected_flags,"exceptions");
            require(response_unsupported===expected_unsupported,"coverage boundary");
            require(response_magnitude_increased===expected_increased,"rounding direction");
            require(response_cycles===expected_cycles && int'(response_cycles)==elapsed,"work-edge count");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing fixtures");
        if(count>4096 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_data,request_precision,request_rounding,request_affine,request_denormal_mask,
             expected_data,expected_tag,expected_flags,expected_unsupported,expected_increased,expected_cycles}=vectors[i][182:0];
            request_valid=1;#1;require(request_ready,"acceptance");tick();request_valid=0;elapsed=0;
            request_data=~request_data;request_precision=1;request_rounding=3;request_affine=~request_affine;request_denormal_mask=~request_denormal_mask;
            while(!response_valid)begin
                require(working && !request_ready,"active isolation");
                if(i%197==0 && elapsed==3)begin
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid,"paused work");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;if(elapsed>70)$fatal(1,"timeout");
            end
            check_result();
            if(i%101==0)begin
                request_valid=1;
                repeat(3)begin #1;require(!request_ready && response_valid,"backpressure");tick();check_result();end
                request_valid=0;
            end
            response_ready=1;step_enable=0;tick();require(!response_valid,"paused drain");step_enable=1;response_ready=0;
        end
        request_data=80'h40008000000000000000;request_precision=3;request_valid=1;
        tick();request_valid=0;repeat(3)tick();require(working,"active before reset");
        initialize=1;request_valid=1;tick();initialize=0;request_valid=0;
        repeat(75)tick();require(!response_valid && !working,"reset cancels square root");
        $display("PASS square root: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
