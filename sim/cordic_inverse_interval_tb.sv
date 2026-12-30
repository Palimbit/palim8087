// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module cordic_inverse_interval_tb;
    localparam WIDTH=192;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg signed [WIDTH-1:0] request_x_lower,request_x_upper,request_y_lower,request_y_upper;
    reg [15:0] request_decisions;
    wire request_ready,response_valid,response_unsupported,working;
    wire signed [WIDTH-1:0] response_x_lower,response_x_upper,response_y_lower,response_y_upper;
    wire [4:0] response_cycles;
    reg [1559:0] vectors[0:99999];reg [4095:0] vector_path;
    reg signed [WIDTH-1:0] expected_x_lower,expected_x_upper,expected_y_lower,expected_y_upper;
    reg [4:0] expected_cycles;reg expected_bad;
    integer count,i,edges,checks=0,cut,j;
    palim8087_cordic_inverse_interval #(.WIDTH(WIDTH)) dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>100000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_x_lower,request_x_upper,request_y_lower,request_y_upper,request_decisions,
             expected_x_lower,expected_x_upper,expected_y_lower,expected_y_upper,expected_cycles,expected_bad}=vectors[i][1557:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"simultaneous drain/capture");tick();response_ready=0;
            request_x_lower=1;request_x_upper=0;request_y_lower=-1;request_y_upper=-2;request_decisions=~request_decisions;
            edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy captures no live input");
                if(edges==0 || edges==9)begin
                    step_enable=0;repeat(2)begin tick();require(working && !request_ready && !response_valid,"paused active");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=16,"bounded service count");
            end
            request_valid=0;
            require(!working && edges==int'(expected_cycles) && response_cycles==expected_cycles,"service count");
            require(response_unsupported==expected_bad && response_x_lower==expected_x_lower && response_x_upper==expected_x_upper &&
                response_y_lower==expected_y_lower && response_y_upper==expected_y_upper,"outward rational matrix endpoints");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_x_lower==expected_x_lower &&
                response_x_upper==expected_x_upper && response_y_lower==expected_y_lower && response_y_upper==expected_y_upper,"held endpoints");end
            if(i%11==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=16;cut=cut+1)begin
            request_x_lower=100000;request_x_upper=100001;request_y_lower=100;request_y_upper=101;request_decisions=16'hffff;
            request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            step_enable=0;initialize=1;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(18)begin tick();require(!working && !response_valid,"no canceled reply");end
        end
        $display("PASS cordic inverse interval: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
