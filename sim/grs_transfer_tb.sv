// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module grs_transfer_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
    reg [67:0] request_word=0;reg request_left=0;reg [7:0] request_distance=0;
    wire request_ready,response_valid,response_unsupported,working;
    wire [67:0] response_word;wire [6:0] response_cycles;
    reg pack_request=0,pack_drain=0;wire pack_ready,pack_valid,pack_bad,pack_inexact,pack_increased,pack_working;
    reg [67:0] magnitude;reg signed [17:0] anchor;
    reg sign;reg [1:0] pc,rc;wire [79:0] packed_data;wire [1:0] tag;wire [6:0] pack_cycles;
    reg [267:0] vectors[0:149999];reg [4095:0] vector_path;
    reg [67:0] shifted;reg [6:0] shift_edges,expected_pack_edges;reg shift_bad;
    reg [79:0] expected_data;reg [1:0] expected_tag;reg expected_inexact,expected_increased,expected_bad;
    integer count,i,edges,checks=0;
    palim8087_grs_shift shifter(.*);
    palim8087_transcendental_pack packer(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(pack_request),.request_ready(pack_ready),.request_sign(sign),.request_magnitude(magnitude),
        .request_exponent(anchor),.request_precision(pc),.request_rounding(rc),.response_valid(pack_valid),
        .response_ready(pack_drain),.response_data(packed_data),.response_tag(tag),.response_inexact(pack_inexact),
        .response_magnitude_increased(pack_increased),.response_unsupported(pack_bad),.response_cycles(pack_cycles),.working(pack_working));
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>150000)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_word,request_left,request_distance,anchor,sign,pc,rc,shifted,shift_edges,shift_bad,
             expected_data,expected_tag,expected_inexact,expected_increased,expected_bad,expected_pack_edges}=vectors[i];
            request_valid=1;#1;require(request_ready,"shift admission");tick();request_valid=0;edges=0;
            while(!response_valid)begin tick();edges=edges+1;require(edges<=68,"shift bound");end
            require(response_word==shifted && response_cycles==shift_edges && response_unsupported==shift_bad && edges==int'(shift_edges),"shift answer");
            if(!shift_bad)begin
                magnitude=response_word;pack_request=1;#1;require(pack_ready,"pack admission");tick();pack_request=0;
                response_ready=1;tick();response_ready=0;edges=1;
                // The extra edge drains only the shifter; it may also advance packing.
                while(!pack_valid)begin tick();edges=edges+1;require(edges<=67,"pack bound");end
                require(pack_cycles==expected_pack_edges,"pack service count");
                require(packed_data==expected_data && tag==expected_tag && pack_inexact==expected_inexact &&
                    pack_increased==expected_increased && pack_bad==expected_bad && !pack_working,"direct rational rounding and flags");
                step_enable=0;tick();require(pack_valid && packed_data==expected_data,"held composed result");step_enable=1;
                pack_drain=1;tick();pack_drain=0;
            end else begin response_ready=1;tick();response_ready=0;end
            require(!response_valid && !working && !pack_valid,"transaction drained");
        end
        $display("PASS grs transfer: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
