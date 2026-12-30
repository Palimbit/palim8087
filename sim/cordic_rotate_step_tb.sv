// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module cordic_rotate_step_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [67:0] request_x=0,request_y=0;reg signed [17:0] request_x_exponent=0,request_y_exponent=0;
    reg [3:0] request_index=0;
    wire request_ready,response_valid,response_x_negative,response_unsupported,working;
    wire [67:0] response_x,response_y;wire signed [17:0] response_x_exponent,response_y_exponent;
    wire [8:0] response_cycles;
    reg [359:0] vectors[0:19999];reg [4095:0] vector_path;
    reg [67:0] expected_x,expected_y;reg signed [17:0] expected_ex,expected_ey;
    reg expected_negative,expected_bad;reg [8:0] expected_cycles;
    integer count,i,checks=0,edges,cut,j;
    palim8087_cordic_rotate_step dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d phase %0d",message,i,dut.state,dut.phase);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>20000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_x,request_y,request_x_exponent,request_y_exponent,request_index,expected_x,expected_y,
                expected_ex,expected_ey,expected_negative,expected_bad,expected_cycles}=vectors[i][358:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_x=~request_x;request_y=~request_y;request_x_exponent=131071;request_y_exponent=-131072;request_index=0;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy retains inputs");
                if(edges==0 || dut.shift_valid || dut.add_valid)begin
                    step_enable=0;repeat(2)begin tick();require(working && !response_valid && !request_ready,"paused child response");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=286,"bounded composition");
            end
            request_valid=0;
            require(!working && response_x==expected_x && response_y==expected_y && response_x_exponent==expected_ex &&
                response_y_exponent==expected_ey && response_x_negative==expected_negative && response_unsupported==expected_bad,"independent rotation witnesses");
            require(response_cycles==expected_cycles && edges==int'(expected_cycles),"composed service count");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_x==expected_x && response_y==expected_y,"held pair");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=150;cut=cut+1)begin
            request_x=68'd1<<66;request_y=68'd1<<66;request_x_exponent=82;request_y_exponent=0;request_index=15;
            request_valid=1;#1;require(request_ready,"cancel admission");tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(152)begin tick();require(!working && !response_valid,"no canceled child reply");end
            request_x=0;request_y=0;request_x_exponent=0;request_y_exponent=0;request_index=0;request_valid=1;tick();request_valid=0;edges=0;
            while(!response_valid)begin tick();edges=edges+1;require(edges<=16,"recovery bound");end
            require(!response_unsupported && response_x==0 && response_y==0 && response_cycles==16,"recovery after every cancel");
            response_ready=1;tick();response_ready=0;
        end
        $display("PASS cordic rotate step: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
