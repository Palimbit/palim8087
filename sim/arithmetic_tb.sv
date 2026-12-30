// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module arithmetic_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [1:0] request_operation=0,request_precision=0,request_rounding=0;
    reg [5:0] request_masks=63;
    wire [1:0] request_range_masks=request_masks[4:3];
    reg [79:0] request_a=0,request_b=0;
    wire request_ready,response_valid,working,response_unsupported,response_magnitude_increased;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire [5:0] response_exceptions;
    wire response_even_underflow_midpoint,response_underflow_precarry;
    wire [8:0] response_cycles;
    reg [287:0] vectors[0:131071];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg [5:0] expected_flags;
    reg expected_unsupported,expected_increased;
    integer count,i,elapsed,checks=0,stall,minimum[0:3],maximum[0:3],op;
    wire [2:0] response_grs;
    wire [2:0] response_divide_tail;
    wire request_fpatan_raw_divide=1'b0;
    wire request_keep_precision=1'b0;
    // The unit keeps its own rounder; the shared-rounder ports stay idle.
    wire [71:0] round_request;
    wire [67:0] round_response=68'd0;
    palim8087_arithmetic dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition!==1'b1)$fatal(1,"%0s vector %0d op %0d check %0d got=%020x expected=%020x",
                                      message,i,op,checks,response_data,expected_data);
        end
    endtask
    task check_result;
        begin
            require(response_data===expected_data,"exact rational rounded payload");
            require(response_tag===expected_tag,"tag");
            require(response_exceptions===expected_flags,"exceptions");
            require(response_unsupported===expected_unsupported,"explicit coverage boundary");
            require(response_magnitude_increased===expected_increased,"rounding direction");
            require(int'(response_cycles)==elapsed,"enabled work-edge count");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing vectors/count");
        if(count<=0 || count>131072)$fatal(1,"vector count range");
        $readmemh(vector_path,vectors,0,count-1);
        for(stall=0;stall<4;stall=stall+1)begin minimum[stall]=1000;maximum[stall]=-1;end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_operation,request_a,request_b,request_precision,request_rounding,request_masks,
             expected_data,expected_tag,expected_flags,expected_unsupported,expected_increased}=vectors[i][261:0];
            op=int'(request_operation);request_valid=1;response_ready=0;#1;
            require(request_ready,"request acceptance");tick();request_valid=0;elapsed=0;
            request_operation=3;request_a=~request_a;request_b=~request_b;request_precision=1;request_rounding=3;
            while(!response_valid)begin
                require(working && !request_ready,"isolation during execution");
                if((i%197)==1 && elapsed==1)begin
                    step_enable=0;
                    repeat(3)begin tick();require(working && !response_valid,"paused state stable");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;
                if(elapsed>400)$fatal(1,"arithmetic timeout vector %0d",i);
            end
            check_result();
            if(elapsed<minimum[op])minimum[op]=elapsed;
            if(elapsed>maximum[op])maximum[op]=elapsed;
            if((i%211)==0)begin
                request_valid=1;
                repeat(3)begin #1;require(!request_ready && response_valid,"backpressure");tick();check_result();end
                request_valid=0;
            end
            response_ready=1;step_enable=0;tick();require(!response_valid,"drain while paused");
            step_enable=1;response_ready=0;
        end
        // Cancel each different execution path and a held completion.
        for(op=0;op<4;op=op+1)begin
            request_operation=2'(op);request_a=80'h3fff8000000000000001;
            request_b=80'h3fc08000000000000001;request_precision=3;request_rounding=0;request_valid=1;
            tick();request_valid=0;elapsed=0;
            while((op<2 && dut.state!=dut.ALIGN) || (op==2 && dut.state!=dut.MULTIPLY) || (op==3 && dut.state!=dut.DIVIDE))begin
                tick();elapsed=elapsed+1;if(elapsed>400)$fatal(1,"cancel phase timeout");
            end
            require(working,"active arithmetic after preparation before initialize");
            initialize=1;request_valid=1;tick();initialize=0;request_valid=0;
            require(!working && !response_valid,"cancel active");
            repeat(160)tick();require(!response_valid,"no cancelled completion");
        end
        request_operation=0;request_a=0;request_b=0;request_valid=1;tick();request_valid=0;
        while(!response_valid)tick();initialize=1;tick();initialize=0;
        require(!response_valid,"cancel held completion");
        for(op=0;op<4;op=op+1)$display("LATENCY operation=%0d min=%0d max=%0d",op,minimum[op],maximum[op]);
        $display("PASS arithmetic: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
