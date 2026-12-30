// SPDX-License-Identifier: GPL-3.0-or-later
// Random equivalence of the serial FPATAN of palim8087_logarithm with palim8087_fpatan_pc64_general
// (rotation and d14 off), with pauses on both sides of the handshake.
`timescale 1ns/1ps
module fpatan_serial_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg [66:0] q67;reg [5:0] gap;reg shift,vectoring,equal;reg [3:0] raw_gap;reg [63:0] a,b;
    wire ready_old,ready_new,valid_old,valid_new,working_old,working_new;
    wire [79:0] data_old,data_new;
    integer i,count,seed,kind,timeout,checks=0;
    palim8087_fpatan_pc64_general #(.ENABLE_ROTATION(1'b0),.ENABLE_D14(1'b0),.ENABLE_VECTORING(1'b1),.ENABLE_EQUAL(1'b1)) old_unit(
        .clk,.initialize,.step_enable,.request_valid(request_valid && ready_old),.request_ready(ready_old),
        .request_q67(q67),.request_gap(gap),.request_shift(shift),.request_rotation(vectoring),.request_gap14(1'b0),
        .request_vectoring(vectoring),.request_equal(equal),.request_raw_gap(raw_gap),.request_a(a),.request_b(b),
        .response_valid(valid_old),.response_ready(response_ready),.response_data(data_old),.working(working_old));
    palim8087_logarithm #(.ENABLE_ARCTANGENT(1'b1),.ENABLE_VECTORING(1'b1),.ENABLE_EQUAL(1'b1)) new_unit(
        .clk,.initialize,.step_enable,.request_valid(1'b0),.request_ready(),
        .request_x({16'd0,a}),.request_y({16'd0,b}),.request_one_plus(1'b0),.request_exponential(1'b0),
        .request_tangent(1'b0),.request_precision(2'd3),.request_rounding(2'd0),
        .request_overflow_mask(1'b1),.request_underflow_mask(1'b1),.response_valid(),.response_ready(1'b0),
        .response_data(),.response_second(),.response_tag(),.response_exceptions(),
        .response_magnitude_increased(),.response_unsupported(),
        .arctangent_valid(request_valid && ready_new),.arctangent_ready(ready_new),
        .arctangent_q67(q67),.arctangent_gap(gap),.arctangent_shift(shift),
        .arctangent_vectoring(vectoring),.arctangent_equal(equal),.arctangent_raw_gap(raw_gap),
        .arctangent_response_valid(valid_new),.arctangent_response_ready(response_ready),
        .arctangent_data(data_new),.arctangent_working(working_new));
    reg got_old,got_new;reg [79:0] r_old,r_new;
    initial begin
        if(!$value$plusargs("count=%d",count))count=20000;
        if(!$value$plusargs("seed=%d",seed))seed=1;
        repeat(2)@(posedge clk);#1 initialize=0;
        for(i=0;i<count;i=i+1)begin
            kind=$urandom(seed)%16;seed=seed+1;
            equal=kind==0;vectoring=kind>=1 && kind<=6;
            q67={$urandom,$urandom,$urandom};gap=16+$urandom%17;shift=$urandom%2;
            a={1'b1,$urandom,$urandom};b={1'b1,$urandom,$urandom};
            if(i%5==0)b=a-($urandom%5);
            if(i%7==0)q67[66:40]=0;
            if(i%11==0)q67[2:0]=$urandom;
            if(vectoring)begin
                raw_gap=$urandom%16;shift=b<a;
                if(raw_gap==0 && !shift)raw_gap=1;
                if(raw_gap==15 && shift)raw_gap=14;
            end else if(gap==15 || $urandom%9==0)begin gap=15;shift=1;end
            request_valid=1;got_old=0;got_new=0;timeout=0;
            while(!got_old || !got_new)begin
                step_enable=($urandom%13)!=0;response_ready=($urandom%3)!=0;#1;
                // A response is taken at the edge where it is valid, ready and enabled.
                if(valid_old && response_ready && step_enable && !got_old)begin got_old=1;r_old=data_old;end
                if(valid_new && response_ready && step_enable && !got_new)begin got_new=1;r_new=data_new;end
                @(posedge clk);#1;
                if(!ready_old && !ready_new)request_valid=0;
                timeout=timeout+1;if(timeout>4000)$fatal(1,"timeout case %0d kind %0d old %0d/%0d new %0d/%0d",i,kind,old_unit.state,got_old,new_unit.state,got_new);
            end
            request_valid=0;response_ready=0;repeat(2)@(posedge clk);#1;
            checks=checks+1;
            if(r_old!==r_new)$fatal(1,"case %0d kind %0d q67=%017x gap=%0d shift=%0d raw=%0d a=%016x b=%016x old=%020x new=%020x",
                i,kind,q67,gap,shift,raw_gap,a,b,r_old,r_new);
        end
        $display("PASS fpatan serial equivalence: %0d cases",checks);$finish;
    end
endmodule
