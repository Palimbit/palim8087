// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_copy_exit_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_angle=0;reg [1:0] request_rounding=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [79:0] response_x,response_y;wire [13:0] response_cycles;
    reg [259:0] vectors[0:9999];reg [4095:0] vector_path;
    reg [79:0] expected_x,expected_y;reg expected_bad;reg [13:0] expected_cycles;
    integer count,i,checks=0,edges,cut,j,cancel_row,cancel_cycles;
    palim8087_tangent_copy_exit dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d index %0d",message,i,dut.state,dut.index);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("cancel_row=%d",cancel_row) || !$value$plusargs("cancel_cycles=%d",cancel_cycles))$fatal(1,"fixtures missing");
        if(count<1 || count>10000 || cancel_row<0 || cancel_row>=count || cancel_cycles>6000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_angle,request_rounding,expected_x,expected_y,expected_bad,expected_cycles}=vectors[i][256:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_angle=0;request_rounding=~request_rounding;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"busy retains input/profile");
                if(edges==0 || dut.front_valid || dut.temp_valid || dut.rotate_valid || dut.rotate.shift_valid || dut.rotate.add_valid || dut.exit_valid)begin
                    step_enable=0;repeat(2)begin tick();require(working && !request_ready && !response_valid,"paused descendant reply");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=6000,"bounded profile");
            end
            request_valid=0;
            require(!working && response_x==expected_x && response_y==expected_y && response_unsupported==expected_bad,"explicit-RC rational profile");
            require(response_cycles==expected_cycles && edges==int'(expected_cycles),"composed service count");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_x==expected_x && response_y==expected_y,"held pair");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=cancel_cycles+11;cut=cut+11)begin
            {request_angle,request_rounding,expected_x,expected_y,expected_bad,expected_cycles}=vectors[cancel_row][256:0];
            request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            for(j=0;j<cancel_cycles+3;j=j+1)begin tick();require(!working && !response_valid,"no canceled descendant");end
            request_angle=0;request_valid=1;tick();request_valid=0;tick();tick();
            require(response_valid && response_unsupported && response_x==0 && response_y==0 && response_cycles==2,"unsupported recovery");response_ready=1;tick();response_ready=0;
        end
        $display("PASS tangent copy exit: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
