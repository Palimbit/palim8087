// SPDX-License-Identifier: GPL-3.0-or-later
// Vector: {tangent,x,y,control,exponential,one_plus,word,tag,exceptions,c1}. Reports every mismatch.
// FPTAN vectors carry the expected X in place of Y and compare only the pair.
`timescale 1ns/1ps
module logarithm_tb;
    reg clk=0,initialize=1,request_valid=0,step_enable=1;
    always #5 clk=~clk;
    reg [267:0] vectors[0:1048575];
    reg [267:0] v;
    wire tangent=v[267];
    wire [79:0] x=v[266:187],y=v[186:107];
    wire [15:0] control=v[106:91];
    wire ready,valid,increased,unsupported;
    wire [79:0] data,second;wire [1:0] tag;wire [5:0] exceptions;
    reg [1023:0] path;
    integer count,i,cycles,longest=0,failures=0,stall;
    palim8087_logarithm dut(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(request_valid),.request_ready(ready),.request_x(x),.request_y(y),.request_one_plus(v[89]),.request_exponential(v[90]),.request_tangent(tangent),
        .request_precision(control[9:8]),.request_rounding(control[11:10]),
        .request_overflow_mask(control[3]),.request_underflow_mask(control[4]),
        .response_valid(valid),.response_ready(valid && step_enable),.response_data(data),.response_second(second),.response_tag(tag),
        .response_exceptions(exceptions),.response_magnitude_increased(increased),.response_unsupported(unsupported));
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"arguments");
        if(!$value$plusargs("stall=%d",stall))stall=0;
        $readmemh(path,vectors);v=0;
        repeat(3)@(negedge clk);initialize=0;
        for(i=0;i<count;i=i+1)begin
            v=vectors[i];request_valid=1;step_enable=1;
            @(negedge clk);request_valid=0;cycles=1;
            while(!(valid && step_enable))begin
                step_enable=stall==0 || $random%2==0;
                @(negedge clk);cycles=cycles+1;
                if(cycles>4000)$fatal(1,"timeout %0d",i);
                if(valid)step_enable=1;
            end
            #1;
            if(stall==0 && cycles>longest)longest=cycles;
            if((tangent ? {data,second}!=={v[88:9],y} : {data,tag,exceptions,increased}!==v[88:0]) || unsupported)begin
                failures=failures+1;
                if(failures<=20)$display("BAD %0d t=%b x=%h y=%h cw=%h e=%b p1=%b got %h %h %0d %h %b want %h %0d %h %b u=%b",i,tangent,x,y,control,v[90],v[89],
                    data,second,tag,exceptions,increased,v[88:9],v[8:7],v[6:1],v[0],unsupported);
            end
            @(negedge clk);
        end
        $display("DONE count=%0d failures=%0d longest=%0d",count,failures,longest);$finish;
    end
endmodule
