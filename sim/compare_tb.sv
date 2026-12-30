// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module compare_tb #(parameter bit ENABLE_F2XM1_PROMOTION=1'b0);
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_a=0,request_b=0;
    reg [1:0] request_tag_a=0,request_tag_b=0;
    reg request_examine=0,request_affine=0,request_invalid_mask=1,request_denormal_mask=1;
    wire request_ready,response_valid,working,response_unsupported;
    wire [3:0] response_condition,response_condition_mask;
    wire [5:0] response_exceptions;
    wire [6:0] response_cycles;
    reg [191:0] vectors[0:8191];
    reg [4095:0] vector_path;
    reg [3:0] expected_condition,expected_mask;
    reg [5:0] expected_flags;
    reg expected_unsupported;
    reg [6:0] expected_cycles;
    integer i,count,elapsed,checks=0;
    palim8087_compare #(.ENABLE_F2XM1_PROMOTION(ENABLE_F2XM1_PROMOTION)) dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d check %0d got CC %x mask %x flags %x expected %x %x %x",message,i,checks,response_condition,response_condition_mask,response_exceptions,expected_condition,expected_mask,expected_flags);end
    endtask
    task check_result;
        begin
            require(response_condition_mask===expected_mask,"defined condition fields");
            require((response_condition&expected_mask)===(expected_condition&expected_mask),"comparison/FXAM defined bits");
            require(response_exceptions===expected_flags && response_unsupported===expected_unsupported,"exception and coverage policy");
            require(response_cycles===expected_cycles && int'(response_cycles)==elapsed,"enabled work-edge count");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing fixtures");
        if(count>8192 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_a,request_b,request_tag_a,request_tag_b,request_examine,request_affine,
             request_invalid_mask,request_denormal_mask,expected_condition,expected_mask,
             expected_flags,expected_unsupported,expected_cycles}=vectors[i][189:0];
            if(request_tag_a==3)request_a='x;
            if(request_tag_b==3)request_b='x;
            request_valid=1;#1;require(request_ready,"request acceptance");tick();request_valid=0;elapsed=0;
            request_a=~request_a;request_b=~request_b;request_tag_a=3;request_tag_b=3;
            request_examine=~request_examine;request_affine=~request_affine;request_invalid_mask=~request_invalid_mask;request_denormal_mask=~request_denormal_mask;
            while(!response_valid)begin
                require(working && !request_ready,"active isolation");
                if(i%197==0 && elapsed==1)begin
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid,"paused normalization");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;if(elapsed>65)$fatal(1,"timeout");
            end
            check_result();
            if(i%101==0)begin
                request_valid=1;
                repeat(3)begin #1;require(!request_ready && response_valid,"held completion");tick();check_result();end
                request_valid=0;
            end
            response_ready=1;step_enable=0;tick();require(!response_valid,"paused response drain");step_enable=1;response_ready=0;
        end
        request_a=80'h40000000000000000001;request_b=80'h3fff8000000000000000;
        request_tag_a=0;request_tag_b=0;request_examine=0;request_denormal_mask=1;request_valid=1;
        tick();request_valid=0;repeat(3)tick();require(working,"active before initialize");
        initialize=1;tick();initialize=0;repeat(70)tick();require(!working && !response_valid,"initialize cancels normalization");
        $display("PASS compare: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
