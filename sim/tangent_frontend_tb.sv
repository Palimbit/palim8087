// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_frontend_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_angle=0;
    wire request_ready,response_valid,working,response_unsupported;
    wire [67:0] response_x,response_y;
    wire signed [17:0] response_x_exponent,response_y_exponent;
    wire [15:0] response_decisions;
    wire [6:0] response_cycles;
    reg [279:0] vectors[0:9999];reg [4095:0] vector_path;
    reg [275:0] recovery;
    reg recovery_found=0;
    reg [67:0] expected_x,expected_y;
    reg signed [17:0] expected_ex,expected_ey;
    reg [15:0] expected_decisions;
    reg [6:0] expected_cycles;
    reg expected_unsupported,had_reduce,had_pack,had_seed;
    integer count,i,checks=0,edges,j,cut;
    palim8087_tangent_frontend dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    task unpack(input [275:0] row);
        begin {request_angle,expected_x,expected_y,expected_ex,expected_ey,expected_decisions,expected_cycles,expected_unsupported}=row;end
    endtask
    task check_result;
        begin
            require(!working && response_unsupported==expected_unsupported && response_cycles==expected_cycles,"profile completion and cycles");
            require(response_x==expected_x && response_y==expected_y && response_x_exponent==expected_ex &&
                response_y_exponent==expected_ey && response_decisions==expected_decisions,"composed reduction/transfer/seed");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>10000)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        for(i=0;i<count;i=i+1)if(vectors[i][275:196]==80'h3ffe8000000000000000)begin recovery=vectors[i][275:0];recovery_found=1;end
        require(recovery_found,"recovery fixture exists");initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            unpack(vectors[i][275:0]);request_valid=1;response_ready=1;#1;require(request_ready,"capture/drain");tick();response_ready=0;
            request_angle=80'h7fffaaaaaaaaaaaaaaaa;edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"work owns transaction");
                if(edges==0 || (i%7==0 && (dut.reduce_valid || dut.pack_valid || dut.seed_valid)) || (edges==17 && i%13==0))begin
                    had_reduce=dut.reduce_valid;had_pack=dut.pack_valid;had_seed=dut.seed_valid;
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid && !request_ready,"paused parent");
                        require(dut.reduce_valid==had_reduce && dut.pack_valid==had_pack && dut.seed_valid==had_seed,"child replies held while paused");end
                    step_enable=1;
                end
                tick();edges=edges+1;require(edges<=124,"bounded frontend");
            end
            request_valid=0;check_result();require(edges==int'(expected_cycles),"enabled edges, not wall time");
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready,"held response");check_result();end
            if(i%11==0)begin response_ready=1;tick();response_ready=0;require(!response_valid && !working,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=124;cut=cut+1)begin
            unpack(recovery);request_valid=1;#1;require(request_ready,"cancel admission");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            step_enable=0;initialize=1;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(125)begin tick();require(!working && !response_valid && !dut.reduce_valid && !dut.pack_valid && !dut.seed_valid,"no late parent/child result");end
            unpack(recovery);request_valid=1;#1;require(request_ready,"fresh operation after cancel");tick();request_valid=0;
            edges=0;while(!response_valid)begin tick();edges=edges+1;require(edges<=124,"bounded recovery");end
            check_result();response_ready=1;tick();response_ready=0;
        end
        $display("PASS tangent frontend: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
