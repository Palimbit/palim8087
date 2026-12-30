// SPDX-License-Identifier: GPL-3.0-or-later
// palim8087_scale_round against verification/scale_round_reference.py, with
// pauses on both sides of the handshake. Each vector, from the top bit:
// scale, A, B, tag A, tag B, control word; then data, tag, flags, write, C1,
// unsupported. Data and tag are compared only when written.
`timescale 1ns/1ps
module scale_round_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg [287:0] vectors[0:65535];
    reg [287:0] v;
    reg scale;reg [79:0] a,b,want_data;reg [1:0] tag_a,tag_b,want_tag;reg [15:0] control;
    reg [5:0] want_flags;reg want_write,want_c1,want_unsupported;
    wire ready,valid,write,c1,unsupported;
    wire [79:0] data;wire [1:0] tag;wire [5:0] flags;
    integer i,count,timeout,cycles,longest=0,checks=0;
    reg got;reg [79:0] r_data;reg [1:0] r_tag;reg [5:0] r_flags;reg r_write,r_c1,r_unsupported;
    palim8087_scale_round dut(.clk,.initialize,.step_enable,.request_valid(request_valid && ready),.request_ready(ready),
        .request_scale(scale),.request_a(a),.request_b(b),.request_tag_a(tag_a),.request_tag_b(tag_b),
        .request_masks(control[5:0]),.request_precision(control[9:8]),.request_rounding(control[11:10]),
        .response_valid(valid),.response_ready(response_ready),.response_data(data),.response_tag(tag),
        .response_exceptions(flags),.response_write(write),.response_c1(c1),.response_unsupported(unsupported));
    task check(input ok,input string what);
        begin checks=checks+1;
            if(ok!==1'b1)$fatal(1,"case %0d %s: scale=%0d a=%020x b=%020x tags=%0d/%0d cw=%04x got %020x t%0d f%02x w%0d c%0d u%0d want %020x t%0d f%02x w%0d c%0d u%0d",
                i,what,scale,a,b,tag_a,tag_b,control,r_data,r_tag,r_flags,r_write,r_c1,r_unsupported,
                want_data,want_tag,want_flags,want_write,want_c1,want_unsupported);
        end
    endtask
    initial begin
        string path;
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"+vectors required");
        if(!$value$plusargs("count=%d",count))$fatal(1,"+count required");
        $readmemh(path,vectors);
        repeat(2)@(posedge clk);#1 initialize=0;
        for(i=0;i<count;i=i+1)begin
            v=vectors[i];
            {scale,a,b,tag_a,tag_b,control}=v[287:107];
            {want_data,want_tag,want_flags,want_write,want_c1,want_unsupported}=v[90:0];
            request_valid=1;got=0;timeout=0;cycles=0;
            while(!got)begin
                step_enable=($urandom%11)!=0;response_ready=($urandom%3)!=0;#1;
                if(valid && response_ready && !got)begin
                    got=1;r_data=data;r_tag=tag;r_flags=flags;r_write=write;r_c1=c1;r_unsupported=unsupported;
                end
                @(posedge clk);#1;
                if(dut.state!=0)request_valid=0;
                if(step_enable)cycles=cycles+1;
                timeout=timeout+1;if(timeout>2000)$fatal(1,"timeout case %0d state %0d",i,dut.state);
            end
            request_valid=0;response_ready=0;@(posedge clk);#1;
            if(cycles>longest)longest=cycles;
            check(r_unsupported===want_unsupported,"unsupported");
            if(!want_unsupported)begin
                check(r_write===want_write,"write");
                check(r_flags===want_flags,"flags");
                check(r_c1===want_c1,"C1");
                if(want_write)begin check(r_data===want_data,"data");check(r_tag===want_tag,"tag");end
            end
        end
        $display("PASS scale_round: %0d vectors, %0d checks, longest %0d enabled cycles",count,checks,longest);$finish;
    end
endmodule
