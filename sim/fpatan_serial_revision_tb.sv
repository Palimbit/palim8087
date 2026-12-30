// SPDX-License-Identifier: GPL-3.0-or-later
// The serial FPATAN of palim8087_logarithm against the former module
// palim8087_fpatan_serial (taken from git and renamed
// palim8087_fpatan_serial_old by tools/check_fpatan_serial_revision.py).
// Half the requests follow the sequencer's ranges, half are raw random words,
// so every state sees operands the capture never reached. Both units must
// give the same 80-bit word.
`timescale 1ns/1ps
module fpatan_serial_revision_tb #(parameter bit VECTORING=1'b1, parameter bit EQUAL=1'b1);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg [66:0] q67;reg [5:0] gap;reg shift,vectoring,equal;reg [3:0] raw_gap;reg [63:0] a,b;
    wire ready_old,ready_new,valid_old,valid_new,working_old,working_new;
    wire [79:0] data_old,data_new;
    integer i,count,seed,kind,timeout,cycles,longest=0,lower_grid=0;
    palim8087_fpatan_serial_old #(.ENABLE_VECTORING(VECTORING),.ENABLE_EQUAL(EQUAL)) old_unit(
        .clk,.initialize,.step_enable,.request_valid(request_valid && ready_old),.request_ready(ready_old),
        .request_q67(q67),.request_gap(gap),.request_shift(shift),
        .request_vectoring(vectoring),.request_equal(equal),.request_raw_gap(raw_gap),.request_a(a),.request_b(b),
        .response_valid(valid_old),.response_ready(response_ready),.response_data(data_old),.working(working_old));
    palim8087_logarithm #(.ENABLE_ARCTANGENT(1'b1),.ENABLE_VECTORING(VECTORING),.ENABLE_EQUAL(EQUAL)) new_unit(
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
            q67={$urandom,$urandom,$urandom};gap=$urandom;shift=$urandom%2;raw_gap=$urandom;
            a={$urandom,$urandom};b={$urandom,$urandom};
            if(i%2==0)begin
                // The sequencer's ranges, as in fpatan_serial_tb.sv.
                gap=16+$urandom%17;a[63]=1;b[63]=1;
                if(i%5==0)b=a-($urandom%5);
                if(i%7==0)q67[66:40]=0;
                if(vectoring)begin
                    raw_gap=$urandom%16;shift=b<a;
                    if(raw_gap==0 && !shift)raw_gap=1;
                    if(raw_gap==15 && shift)raw_gap=14;
                end else if(gap==15 || $urandom%9==0)begin gap=15;shift=1;end
            end
            // Short quotients reach the lower grid of the residue.
            if(i%3==1)q67=q67>>($urandom%67);
            if(i%9==4)q67[65:38]=0;
            if(i%5==2)q67={1'($urandom),28'd0,38'({$urandom,$urandom}>>($urandom%64))};
            request_valid=1;got_old=0;got_new=0;timeout=0;cycles=0;
            // Both units are idle and empty here, so both take the request now.
            if(!ready_old || !ready_new)begin $display("FAIL case %0d: a unit is not ready",i);$fatal(1);end
            @(posedge clk);#1 request_valid=0;
            response_ready=0;
            while(!(got_old && got_new))begin
                @(posedge clk);#1;cycles=cycles+1;
                if(valid_old && !got_old)begin got_old=1;r_old=data_old;end
                if(valid_new && !got_new)begin got_new=1;r_new=data_new;end
                timeout=timeout+1;
                if(timeout>4000)begin $display("FAIL timeout case %0d old %0d new %0d",i,got_old,got_new);$fatal(1);end
            end
            if(cycles>longest)longest=cycles;
            if(!equal && !(VECTORING && vectoring) && old_unit.lower)lower_grid=lower_grid+1;
            if(r_old!==r_new)begin
                $display("FAIL case %0d: eq %0d vec %0d q67 %h gap %0d shift %0d raw_gap %0d a %h b %h old %h new %h",
                    i,equal,vectoring,q67,gap,shift,raw_gap,a,b,r_old,r_new);
                $fatal(1);
            end
            if($urandom%3==0)repeat($urandom%3)@(posedge clk);
            response_ready=1;@(posedge clk);#1;response_ready=0;
            @(posedge clk);#1;
        end
        $display("PASS fpatan serial revision: %0d cases, %0d on the lower grid, longest %0d cycles",count,lower_grid,longest);
        $finish;
    end
endmodule
