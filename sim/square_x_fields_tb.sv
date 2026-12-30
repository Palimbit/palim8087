// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module square_x_fields_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [66:0] request_square_word=0;
    reg [5:0] request_shift_count=0;
    reg [2:0] request_sum_grs=0,request_b_grs=0;
    reg request_carry_in=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [63:0] response_scaled_square,response_x_fraction;
    wire [2:0] response_x_grs,response_square_grs;
    reg [215:0] vectors[0:99999];reg [4095:0] vector_path;
    reg [63:0] expected_q,expected_x;reg [2:0] expected_grs,expected_original;reg expected_bad;
    integer i,j,count,checks=0,cut;
    palim8087_square_x_fields dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task value_check;begin
        require(response_valid && !working && response_scaled_square==expected_q && response_x_fraction==expected_x &&
            response_x_grs==expected_grs && response_square_grs==expected_original && response_unsupported==expected_bad,"field result");
    end endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>100000)$fatal(1,"count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_square_word,request_shift_count,request_sum_grs,request_b_grs,request_carry_in,
             expected_q,expected_x,expected_grs,expected_original,expected_bad}=vectors[i][214:0];
            request_valid=1;response_ready=1;#1;require(request_ready,"capture and previous drain");tick();response_ready=0;request_valid=0;
            request_square_word=~request_square_word;request_shift_count=0;request_sum_grs=~request_sum_grs;request_b_grs=~request_b_grs;request_carry_in=~request_carry_in;
            if(!expected_bad)begin
                for(j=0;j<3;j=j+1)begin
                    step_enable=0;tick();require(working && !response_valid && !request_ready,"paused transfer");
                    step_enable=1;tick();
                    if(j<2)require(working && !response_valid,"no partial result");
                end
            end
            value_check();step_enable=0;repeat(2)begin tick();value_check();require(!request_ready,"stalled output");end
            if(i%7==0)begin response_ready=1;tick();response_ready=0;require(!response_valid,"drain while paused");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=3;cut=cut+1)begin
            request_square_word=67'd1<<65;request_shift_count=16;request_sum_grs=0;request_b_grs=0;request_carry_in=0;
            request_valid=1;tick();request_valid=0;for(j=0;j<cut;j=j+1)tick();
            initialize=1;step_enable=0;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;repeat(5)begin tick();require(!working && !response_valid,"no canceled result");end
        end
        $display("PASS square X fields: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
