// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module load_convert_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [2:0] request_format=0;
    reg [79:0] request_data=0;
    wire request_ready,response_valid,working,response_unsupported;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire [5:0] response_exceptions;
    wire [6:0] response_cycles;
    reg [191:0] vectors [0:99999];
    reg [4095:0] vector_path;
    reg [79:0] expected_data;
    reg [1:0] expected_tag;
    reg [5:0] expected_flags;
    reg expected_unsupported;
    reg [6:0] expected_cycles;
    reg [2:0] fmt;
    reg [79:0] raw;
    integer count,i,elapsed,checks=0,stall,minimum[0:7],maximum[0:7];
    palim8087_load_convert dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition!==1'b1)$fatal(1,"%0s vector %0d fmt %0d raw %016x check %0d",message,i,fmt,raw,checks);
        end
    endtask
    task check_result;
        begin
            require(response_data===expected_data,"exact temporary real");
            require(response_tag===expected_tag,"8087 tag including valid unnormal");
            require(response_exceptions===expected_flags,"exception classification");
            require(response_unsupported===expected_unsupported,"unsupported is explicit");
            require(response_cycles===expected_cycles,"enabled-edge latency");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"missing vectors/count");
        if(count<=0 || count>100000)$fatal(1,"vector count range");
        $readmemh(vector_path,vectors,0,count-1);
        for(stall=0;stall<8;stall=stall+1)begin minimum[stall]=1000;maximum[stall]=-1;end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1) begin
            {fmt,raw,expected_data,expected_tag,expected_flags,expected_unsupported,expected_cycles}=vectors[i][178:0];
            request_format=fmt;request_data=raw;request_valid=1;response_ready=0;#1;
            require(request_ready,"request acceptance");tick();request_valid=0;elapsed=0;
            // All input bits may change as soon as a request is accepted.
            request_format=7;request_data=~raw;
            while(!response_valid) begin
                require(working && !request_ready,"working request isolation");
                if((i%4096)==1 && elapsed==2) begin
                    step_enable=0;
                    for(stall=0;stall<3;stall=stall+1)begin tick();require(working && !response_valid,"stopped work stays stopped");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;
                if(elapsed>90)$fatal(1,"conversion timeout");
            end
            require(elapsed===int'(expected_cycles),"latency counted independently");
            check_result();
            if(elapsed<minimum[fmt])minimum[fmt]=elapsed;
            if(elapsed>maximum[fmt])maximum[fmt]=elapsed;
            // Backpressure must preserve every result field against new inputs.
            if((i%257)==0) begin
                request_valid=1;
                for(stall=0;stall<3;stall=stall+1)begin
                    #1;require(!request_ready && response_valid,"held result blocks new request");tick();check_result();
                end
                request_valid=0;
            end
            response_ready=1;
            if((i%509)==0)step_enable=0;
            tick();require(!response_valid,"response consumed once, even if stopped");
            step_enable=1;response_ready=0;
        end
        // Initialization cancels active normalization and refuses a colliding
        // request; the cancelled result may never reappear later.
        request_format=2;request_data=1;request_valid=1;tick();request_valid=0;
        require(working,"normalization active before cancel");tick();
        initialize=1;request_valid=1;tick();initialize=0;request_valid=0;
        require(!working && !response_valid,"cancel clears active/pending");
        repeat(70)tick();require(!response_valid,"no stale result after cancel");
        // Also cancel a completed result held under backpressure.
        request_format=0;request_data=0;request_valid=1;tick();request_valid=0;
        require(response_valid,"held zero result");initialize=1;tick();initialize=0;
        require(!response_valid,"cancel held result");
        for(stall=0;stall<8;stall=stall+1)
            $display("LATENCY format=%0d min=%0d max=%0d",stall,minimum[stall],maximum[stall]);
        $display("PASS load conversion: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
