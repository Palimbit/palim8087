// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_field_frontend_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_angle=0;
    reg [2:0] request_sum_grs=0,request_b_grs=0;
    reg request_carry_in=0,request_keep_product_grs=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [67:0] response_x,response_y;
    wire signed [17:0] response_x_exponent,response_y_exponent;
    wire [63:0] response_residual_fraction;
    wire [2:0] response_product_grs,response_x_grs;
    wire [15:0] response_decisions;
    wire [6:0] response_cycles;
    reg [319:0] vectors[0:19999];reg [4095:0] vector_path;
    reg [67:0] expected_x,expected_y;reg [63:0] expected_s;
    reg [2:0] expected_g,expected_t;reg [15:0] expected_q;reg expected_bad;
    reg [6:0] expected_cycles;
    integer count,i,j,checks=0,attempts,service,cut;
    palim8087_tangent_field_frontend dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task value_check;begin
        require(response_valid && !working && response_x==expected_x && response_y==expected_y &&
            response_residual_fraction==expected_s && response_product_grs==expected_g &&
            response_x_grs==expected_t && response_decisions==expected_q && response_unsupported==expected_bad &&
            response_cycles==expected_cycles && response_x_exponent==0 && response_y_exponent==-16,"field frontend result");
    end endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>20000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_angle,request_sum_grs,request_b_grs,request_carry_in,request_keep_product_grs,
             expected_x,expected_y,expected_s,expected_g,expected_t,expected_q,expected_bad,expected_cycles}=vectors[i][317:0];
            step_enable=1;request_valid=1;response_ready=1;#1;require(request_ready,"capture and previous drain");tick();response_ready=0;request_valid=0;
            request_angle=~request_angle;request_sum_grs=~request_sum_grs;request_b_grs=~request_b_grs;
            request_carry_in=~request_carry_in;request_keep_product_grs=~request_keep_product_grs;
            attempts=0;service=0;
            while(!response_valid && attempts<160)begin
                step_enable=(attempts%5)!=0;
                if(step_enable)service=service+1;
                tick();require(!request_ready,"no overlapping input");
                if(!step_enable)require(!response_valid && working,"paused chain");
                attempts=attempts+1;
            end
            require(service==expected_cycles,"enabled service count");value_check();
            step_enable=0;repeat(2)begin tick();value_check();require(!request_ready,"held chain");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"drain while paused");end
        end
        step_enable=1;response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=58;cut=cut+1)begin
            request_angle=80'h3ffec000000000000000;request_sum_grs=3;request_b_grs=5;request_carry_in=0;request_keep_product_grs=1;
            request_valid=1;tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;
            repeat(65)begin tick();require(!working && !response_valid,"no canceled child result");end
        end
        $display("PASS tangent field frontend: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
