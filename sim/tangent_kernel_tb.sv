// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_kernel_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_angle=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [79:0] response_x,response_y;
    wire [15:0] response_pseudoquotient;
    wire [8:0] response_cycles;
    reg [287:0] vectors[0:4095];
    reg [223:0] packing_vectors[0:2047];
    reg [4095:0] vector_path,packing_path;
    reg [79:0] expected_x,expected_y;
    reg [15:0] expected_pseudoquotient;
    reg expected_unsupported;
    reg [128:0] packing_input;
    reg [79:0] packing_expected;
    reg [287:0] chain_vector;
    reg [2:0] paused_state;
    integer count,packing_count,i,j,checks=0,elapsed,timeout;
    palim8087_tangent_kernel dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d check %0d state %0d x=%020x y=%020x",message,i,checks,dut.state,response_x,response_y);end
    endtask
    task check_result;
        begin
            require(response_x===expected_x && response_y===expected_y,"exact mathematical-profile coordinate encodings");
            require(response_pseudoquotient===expected_pseudoquotient,"CORDIC pseudoquotient order");
            require(response_unsupported===expected_unsupported,"numerical input coverage");
            require(int'(response_cycles)==elapsed,"enabled service-edge count");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("packing=%s",packing_path) || !$value$plusargs("packing_count=%d",packing_count))$fatal(1,"missing fixtures");
        if(count<1 || count>4096 || packing_count<1 || packing_count>2048)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(packing_path,packing_vectors,0,packing_count-1);
        initialize=1;tick();initialize=0;chain_vector=0;
        for(i=0;i<packing_count;i=i+1)begin
            {packing_input,packing_expected}=packing_vectors[i][208:0];
            require(dut.encode_nearest(packing_input)===packing_expected,"independent packing ties, sticky, carry and normalization");
        end
        for(i=0;i<count;i=i+1)begin
            {request_angle,expected_x,expected_y,expected_pseudoquotient,expected_unsupported}=vectors[i][256:0];
            if(request_angle==80'h3ffe8000000000000000)chain_vector=vectors[i];
            request_valid=1;#1;require(request_ready,"request acceptance");tick();request_valid=0;
            request_angle=~request_angle;elapsed=0;
            while(!response_valid)begin
                require(working && !request_ready,"working/input isolation");
                if(i%17==0 && elapsed==8)begin
                    paused_state=dut.state;step_enable=0;
                    repeat(3)begin tick();require(working && !response_valid && dut.state==paused_state,"paused numerical work");end
                    step_enable=1;
                end
                tick();elapsed=elapsed+1;if(elapsed>350)$fatal(1,"numerical timeout");
            end
            check_result();
            if(i%23==0)begin
                request_valid=1;
                repeat(3)begin tick();require(response_valid && !request_ready && !working,"held reply rejects replay");check_result();end
                request_valid=0;
            end
            response_ready=1;step_enable=0;tick();require(!response_valid && !working,"drain while paused");
            response_ready=0;step_enable=1;
        end
        // Drain an immediate tiny result and accept a long request on one edge.
        request_angle=80'h00018000000000000000;request_valid=1;tick();request_valid=0;
        require(response_valid && response_y==request_angle,"tiny request before chained acceptance");
        {request_angle,expected_x,expected_y,expected_pseudoquotient,expected_unsupported}=chain_vector[256:0];
        require(request_angle==80'h3ffe8000000000000000,"chain fixture present");
        response_ready=1;request_valid=1;#1;require(request_ready,"simultaneous drain and acceptance");
        tick();response_ready=0;request_valid=0;require(working && !response_valid,"old reply consumed before new work");elapsed=0;
        while(!response_valid)begin tick();elapsed=elapsed+1;if(elapsed>350)$fatal(1,"chain timeout");end
        check_result();response_ready=1;tick();response_ready=0;
        // Cancel every work stage, including the edge before publication.
        for(j=1;j<=5;j=j+1)begin
            request_angle=80'h3ffe8000000000000000;request_valid=1;tick();request_valid=0;timeout=0;
            while(dut.state!=3'(j))begin tick();timeout=timeout+1;if(timeout>350)$fatal(1,"cancel-stage timeout");end
            initialize=1;tick();initialize=0;
            repeat(350)tick();require(!response_valid && !working,"initialization flushes each stage without late reply");
        end
        request_angle=80'h00018000000000000000;request_valid=1;tick();request_valid=0;
        require(response_valid,"held reply before initialization");initialize=1;tick();initialize=0;
        require(!response_valid && !working,"initialization withdraws held reply");
        $display("PASS tangent kernel: %0d checks, %0d inputs, %0d packing cases",checks,count,packing_count);$finish;
    end
endmodule
