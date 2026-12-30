// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module cordic_inverse_grs_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [67:0] request_x=0,request_y=0;reg signed [17:0] request_x_exponent=0,request_y_exponent=0;
    reg [15:0] request_decisions=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [67:0] response_x,response_y;wire signed [17:0] response_x_exponent,response_y_exponent;
    wire [12:0] response_cycles;
    reg [375:0] vectors[0:99999];reg [4095:0] vector_path;
    reg [67:0] expected_x,expected_y;reg signed [17:0] expected_ex,expected_ey;
    reg expected_bad;reg [12:0] expected_cycles;
    integer count,i,checks=0,edges,cut,j;
    palim8087_cordic_inverse_grs dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d index %0d",message,i,dut.index);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>100000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_x,request_y,request_x_exponent,request_y_exponent,request_decisions,expected_x,expected_y,
                expected_ex,expected_ey,expected_bad,expected_cycles}=vectors[i][373:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_x=0;request_y=0;request_x_exponent=0;request_y_exponent=0;request_decisions=0;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy excludes live inputs");
                if(edges==0 || dut.rotate_valid)begin
                    step_enable=0;repeat(2)begin tick();require(working && !response_valid && !request_ready,"paused rotate reply");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=4624,"bounded chain");
            end
            request_valid=0;
            require(!working && response_x==expected_x && response_y==expected_y && response_x_exponent==expected_ex &&
                response_y_exponent==expected_ey && response_unsupported==expected_bad,"exact trajectory class or safe rejection");
            require(response_cycles==expected_cycles && edges==int'(expected_cycles),"chain service count");
            step_enable=0;tick();require(response_valid && !request_ready && response_x==expected_x && response_y==expected_y,"held chain");
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=354;cut=cut+1)begin
            request_x=68'd1<<66;request_y=0;request_x_exponent=0;request_y_exponent=0;request_decisions=16'hffff;
            request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(356)begin tick();require(!working && !response_valid,"no canceled chain");end
            request_x=2;request_y=3;request_decisions=0;request_valid=1;tick();request_valid=0;
            require(response_valid && response_x==2 && response_y==3 && !response_unsupported && response_cycles==0,"copy recovery");
            response_ready=1;tick();response_ready=0;
        end
        $display("PASS cordic inverse grs: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
