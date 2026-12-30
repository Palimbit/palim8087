// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module store_convert_tb #(parameter bit FBSTP_FRACTIONAL=0);
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [2:0] request_format=0;
    reg [79:0] request_data=0;
    reg [1:0] request_tag=0,request_rounding=0;
    reg request_overflow_mask=1;
    reg request_underflow_mask=1;
    reg request_invalid_mask=1;
    wire request_ready,response_valid,working,response_unsupported,response_magnitude_increased;
    wire [79:0] response_data;
    wire [5:0] response_exceptions;
    wire [6:0] response_cycles;
    reg [191:0] vectors[0:59999];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [5:0] expected_flags;
    reg expected_unsupported,expected_increased;
    integer count,i,elapsed,checks=0,fmt;
    // The unit keeps its own rounder; the shared-rounder ports stay idle.
    wire [71:0] round_request;
    wire [67:0] round_response=68'd0;
    palim8087_store_convert #(.EXPERIMENTAL_FBSTP_FRACTIONAL(FBSTP_FRACTIONAL)) dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition!==1'b1)$fatal(1,"%0s vector %0d fmt %0d check %0d got=%020x expected=%020x flags=%02x expected=%02x",
                                      message,i,fmt,checks,response_data,expected_data,response_exceptions,expected_flags);
        end
    endtask
    task check_result;
        begin
            require(response_data===expected_data,"exact destination payload");
            require(response_exceptions===expected_flags,"original exception policy");
            require(response_unsupported===expected_unsupported,"coverage boundary");
            require(response_magnitude_increased===expected_increased,"rounding direction");
            require(int'(response_cycles)==(elapsed>127 ? 127 : elapsed),"enabled work-edge count");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing vectors/count");
        if(count<=0 || count>60000)$fatal(1,"vector count range");
        $readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_format,request_data,request_tag,request_rounding,request_overflow_mask,request_underflow_mask,request_invalid_mask,expected_data,
             expected_flags,expected_unsupported,expected_increased}=vectors[i][177:0];
            fmt=int'(request_format);request_valid=1;response_ready=0;#1;
            require(request_ready,"request acceptance");tick();request_valid=0;elapsed=0;
            request_format=7;request_data=~request_data;request_tag=3;request_rounding=3;
            request_invalid_mask=~request_invalid_mask;
            while(!response_valid)begin
                require(working && !request_ready,"input isolation");
                if(i%197==1 && elapsed==1)begin
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid,"paused conversion");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;if(elapsed>(FBSTP_FRACTIONAL ? 170 : 70))$fatal(1,"conversion timeout");
            end
            check_result();
            if(i%211==0)begin
                request_valid=1;
                repeat(3)begin #1;require(!request_ready && response_valid,"held result");tick();check_result();end
                request_valid=0;
            end
            response_ready=1;step_enable=0;tick();require(!response_valid,"drain while paused");
            step_enable=1;response_ready=0;
        end
        request_format=2;request_data=80'h3fff8000000000000001;request_tag=0;request_valid=1;
        tick();request_valid=0;require(working,"active before cancel");initialize=1;tick();initialize=0;
        repeat(70)tick();require(!working && !response_valid,"cancel flushes work");
        request_format=6;request_data=80'h403a8000000000000000;request_tag=0;request_valid=1;
        tick();request_valid=0;repeat(30)tick();require(working,"decimal work active before cancel");
        initialize=1;tick();initialize=0;repeat(70)tick();
        require(!working && !response_valid,"cancel flushes decimal work");
        if(FBSTP_FRACTIONAL)begin
            for(integer cancellation=0;cancellation<4;cancellation=cancellation+1)begin
                request_format=6;request_data=80'h4002b800000000000000;request_tag=0;request_valid=1;
                tick();request_valid=0;
                repeat(cancellation==3 ? 84 : cancellation==2 ? 30 : cancellation)tick();
                require(working && !response_valid,"fractional work active before INIT");
                initialize=1;tick();initialize=0;
                repeat(110)tick();
                require(!working && !response_valid,"INIT cancels each fractional stage");
            end
        end
        $display("PASS store conversion: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
