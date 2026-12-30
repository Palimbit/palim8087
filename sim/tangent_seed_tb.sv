// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_seed_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] request_residual=0;
    wire request_ready,response_valid,working,response_unsupported;
    wire [67:0] response_x,response_y;
    wire signed [17:0] response_x_exponent,response_y_exponent;
    wire [5:0] response_cycles;
    reg [255:0] vectors[0:9999];reg [1919:0] rounded[0:9999];
    reg [4095:0] vector_path,rounded_path;
    reg [67:0] expected_x,expected_y;
    reg signed [17:0] expected_ex,expected_ey;
    reg expected_unsupported;
    reg p_request_valid=0,p_response_ready=0;
    reg [67:0] p_magnitude=0;
    reg signed [17:0] p_exponent=0;
    reg [1:0] p_precision=3,p_rounding=0;
    wire p_ready,p_valid,p_unsupported;
    wire [79:0] p_data;
    wire [1:0] p_tag;
    wire unused_inexact,unused_increased,unused_working;
    wire [6:0] unused_cycles;
    integer count,i,checks=0,enabled_edges,j,cut,mode,pc_number,rc,waited;
    palim8087_tangent_seed dut(.*);
    palim8087_transcendental_pack packer(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(p_request_valid),.request_ready(p_ready),
        .request_magnitude(p_magnitude),.request_exponent(p_exponent),.request_sign(1'b0),
        .request_precision(p_precision),.request_rounding(p_rounding),.response_valid(p_valid),.response_ready(p_response_ready),
        .response_data(p_data),.response_tag(p_tag),.response_inexact(unused_inexact),.response_magnitude_increased(unused_increased),
        .response_unsupported(p_unsupported),.response_cycles(unused_cycles),.working(unused_working));
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    task pack_one(input [67:0] magnitude,input signed [17:0] exponent,input [79:0] expected);
        begin
            p_magnitude=magnitude;p_exponent=exponent;p_request_valid=1;#1;require(p_ready,"packer capture");tick();p_request_valid=0;
            waited=0;while(!p_valid)begin tick();waited=waited+1;require(waited<75,"packer bounded completion");end
            require(!p_unsupported && p_tag==0 && p_data==expected,"rational direct rounding matches composed coordinate");
            require(response_valid && response_x==expected_x && response_y==expected_y,"seed held during coordinate packing");
            p_response_ready=1;tick();p_response_ready=0;
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("rounded=%s",rounded_path) ||
           !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>10000)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(rounded_path,rounded,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_residual,expected_x,expected_y,expected_ex,expected_ey,expected_unsupported}=vectors[i][252:0];
            response_ready=1;request_valid=1;#1;require(request_ready,"capture or drain/capture");tick();response_ready=0;
            request_residual=80'h7fffaaaaaaaaaaaaaaaa;enabled_edges=0;
            while(!response_valid)begin
                require(working && !request_ready,"work owns transaction");
                if(enabled_edges==0 || (enabled_edges==12 && i%17==0) || (enabled_edges==34 && i%11==0))begin
                    step_enable=0;repeat(3)begin tick();require(working && !response_valid && !request_ready,"parent/child pause");end
                    step_enable=1;
                end
                tick();enabled_edges=enabled_edges+1;require(enabled_edges<=35,"bounded seed completion");
            end
            request_valid=0;
            require(!working && response_unsupported==expected_unsupported,"domain classification");
            require(response_cycles==(expected_unsupported ? 0 : 35) && enabled_edges==int'(response_cycles),"seed service edge count");
            require(response_x==expected_x && response_y==expected_y && response_x_exponent==expected_ex &&
                    response_y_exponent==expected_ey,"raw coordinate GRS and separate scales");
            if(!expected_unsupported)begin
                for(pc_number=0;pc_number<3;pc_number=pc_number+1)begin
                    p_precision=pc_number==0 ? 2'd0 : pc_number==1 ? 2'd2 : 2'd3;
                    for(rc=0;rc<4;rc=rc+1)begin
                        mode=pc_number*4+rc;p_rounding=2'(rc);
                        pack_one(response_x,response_x_exponent,rounded[i][1919-160*mode -: 80]);
                        pack_one(response_y,response_y_exponent,rounded[i][1839-160*mode -: 80]);
                    end
                end
            end
            step_enable=0;repeat(2)begin tick();require(response_valid && !request_ready && response_x==expected_x &&
                response_y==expected_y && response_x_exponent==expected_ex && response_y_exponent==expected_ey,"held seed response");end
            if(i%13==0)begin response_ready=1;tick();response_ready=0;require(!response_valid && !working,"paused drain");end
            step_enable=1;
        end
        response_ready=1;tick();response_ready=0;
        for(cut=0;cut<=35;cut=cut+1)begin
            request_residual=80'h3feeffffffffffffffff;request_valid=1;#1;require(request_ready,"cancel admission");tick();request_valid=0;
            for(j=0;j<cut;j=j+1)tick();
            step_enable=0;initialize=1;request_valid=1;response_ready=1;#1;require(!request_ready && !response_valid,"INIT priority");tick();
            initialize=0;request_valid=0;response_ready=0;step_enable=1;
            repeat(40)begin tick();require(!working && !response_valid && !p_valid,"no late parent/child result");end
            // A complete fresh operation must also work after every cancellation.
            request_residual=80'h3feb8000000000000000;request_valid=1;#1;require(request_ready,"recovery admission");tick();request_valid=0;
            waited=0;while(!response_valid)begin tick();waited=waited+1;require(waited<=35,"recovery bounded completion");end
            require(!response_unsupported && response_cycles==35 && response_x==((68'd3<<65)-(68'd1<<25)) &&
                response_y==(68'd3<<65) && response_x_exponent==0 && response_y_exponent==-18'sd20,"fresh square after cancel");
            response_ready=1;tick();response_ready=0;
        end
        $display("PASS tangent seed: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
