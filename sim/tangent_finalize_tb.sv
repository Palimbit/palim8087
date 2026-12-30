// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_finalize_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [63:0] request_x_fraction=0;reg [67:0] request_y_word=0;
    reg [14:0] request_input_exponent=0;reg request_first_angle_used=0;
    wire request_ready,response_valid,response_unsupported,response_cycles,working;wire [79:0] response_x,response_y;
    reg [311:0] vectors[0:19999];reg [4095:0] vector_path;
    reg [79:0] expected_x,expected_y;reg expected_bad;
    integer count,i,checks=0,cut,j;
    palim8087_tangent_finalize dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>20000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_x_fraction,request_y_word,request_input_exponent,request_first_angle_used,expected_x,expected_y,expected_bad}=vectors[i][308:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_x_fraction=~request_x_fraction;request_y_word=~request_y_word;request_input_exponent=0;request_first_angle_used=~request_first_angle_used;
            step_enable=0;repeat(2)begin tick();require(working && !response_valid && !request_ready,"paused frame");end
            step_enable=1;tick();request_valid=0;
            require(response_valid && !working && response_cycles && response_x==expected_x && response_y==expected_y && response_unsupported==expected_bad,"fractional value and scale contract");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_x==expected_x && response_y==expected_y && response_unsupported==expected_bad,"held pair");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=1;cut=cut+1)begin
            request_x_fraction=64'h8000000000000001;request_y_word=68'd1<<66;request_input_exponent=16367;request_first_angle_used=0;
            request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;repeat(3)begin tick();require(!working && !response_valid,"no canceled frame");end
        end
        $display("PASS tangent finalize: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
