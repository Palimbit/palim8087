// SPDX-License-Identifier: GPL-3.0-or-later
// palim8087_arithmetic against an earlier revision renamed
// palim8087_arithmetic_old, with pauses on both sides of the handshake and
// the request inputs scrambled after acceptance. Every response field is
// compared but the cycle count. The GRS bits are compared when the earlier
// unit rounded, the divide tail when it divided.
// Vector, from the top bit: operation, A, B, PC, RC, keep precision,
// range masks (U, O), FPATAN raw divide.
`timescale 1ns/1ps
module arithmetic_equivalence_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg [1:0] request_operation,request_precision,request_rounding,request_range_masks;
    reg request_fpatan_raw_divide,request_keep_precision;
    reg [79:0] request_a,request_b;
    reg [169:0] vectors[0:262143];
    wire ready_old,ready_new,valid_old,valid_new,working_old,working_new;
    wire [79:0] data_old,data_new;
    wire [1:0] tag_old,tag_new;
    wire [5:0] flags_old,flags_new;
    wire mid_old,mid_new,uns_old,uns_new,inc_old,inc_new,pre_old,pre_new;
    wire [2:0] grs_old,grs_new,tail_old,tail_new;
    wire [8:0] cycles_old,cycles_new;
    integer i,count,timeout,longest=0,checks=0,s;
    integer visits[0:15];reg [15:0] seen;
    reg got_old,got_new,rounded,divided;
    reg [79:0] r_data_old,r_data_new;reg [1:0] r_tag_old,r_tag_new;reg [5:0] r_flags_old,r_flags_new;
    reg [6:0] r_bits_old,r_bits_new;reg [2:0] r_grs_old,r_grs_new,r_tail_old,r_tail_new;
    palim8087_arithmetic_old #(.EXPERIMENTAL_DIVIDE_U_C1(1'b1)) old_unit(.clk,.initialize,.step_enable,
        .request_valid(request_valid && ready_old),.request_ready(ready_old),.request_operation,.request_fpatan_raw_divide,
        .request_a,.request_b,.request_precision,.request_rounding,.request_keep_precision,.request_range_masks,
        .response_valid(valid_old),.response_ready(response_ready),.response_data(data_old),.response_tag(tag_old),
        .response_exceptions(flags_old),.response_even_underflow_midpoint(mid_old),.response_unsupported(uns_old),
        .response_magnitude_increased(inc_old),.response_underflow_precarry(pre_old),.response_grs(grs_old),
        .response_divide_tail(tail_old),.response_cycles(cycles_old),.working(working_old));
    palim8087_arithmetic #(.EXPERIMENTAL_DIVIDE_U_C1(1'b1)) new_unit(.clk,.initialize,.step_enable,
        .request_valid(request_valid && ready_new),.request_ready(ready_new),.request_operation,.request_fpatan_raw_divide,
        .request_a,.request_b,.request_precision,.request_rounding,.request_keep_precision,.request_range_masks,
        .response_valid(valid_new),.response_ready(response_ready),.response_data(data_new),.response_tag(tag_new),
        .response_exceptions(flags_new),.response_even_underflow_midpoint(mid_new),.response_unsupported(uns_new),
        .response_magnitude_increased(inc_new),.response_underflow_precarry(pre_new),.response_grs(grs_new),
        .response_divide_tail(tail_new),.response_cycles(cycles_new),.working(working_new));
    initial begin
        string path;
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"+vectors required");
        if(!$value$plusargs("count=%d",count))$fatal(1,"+count required");
        $readmemh(path,vectors);
        for(s=0;s<16;s=s+1)visits[s]=0;
        repeat(2)@(posedge clk);#1 initialize=0;
        for(i=0;i<count;i=i+1)begin
            {request_operation,request_a,request_b,request_precision,request_rounding,request_keep_precision,
             request_range_masks,request_fpatan_raw_divide}=vectors[i];
            request_valid=1;got_old=0;got_new=0;timeout=0;rounded=0;divided=0;seen=0;
            while(!got_old || !got_new)begin
                step_enable=($urandom%9)!=0;response_ready=($urandom%3)!=0;#1;
                if(valid_old && response_ready && !got_old)begin
                    got_old=1;r_data_old=data_old;r_tag_old=tag_old;r_flags_old=flags_old;
                    r_bits_old={mid_old,uns_old,inc_old,pre_old,3'd0};r_grs_old=grs_old;r_tail_old=tail_old;
                end
                if(valid_new && response_ready && !got_new)begin
                    got_new=1;r_data_new=data_new;r_tag_new=tag_new;r_flags_new=flags_new;
                    r_bits_new={mid_new,uns_new,inc_new,pre_new,3'd0};r_grs_new=grs_new;r_tail_new=tail_new;
                end
                @(posedge clk);#1;
                seen[new_unit.state]=1;
                if(old_unit.state==4'd6)rounded=1;
                if(old_unit.state==4'd5)divided=1;
                if(old_unit.state!=0 && new_unit.state!=0 && request_valid)begin
                    request_valid=0;
                    request_operation=~request_operation;request_a=~request_a;request_b=~request_b;
                    request_precision=~request_precision;request_rounding=~request_rounding;
                    request_keep_precision=~request_keep_precision;request_range_masks=~request_range_masks;
                    request_fpatan_raw_divide=~request_fpatan_raw_divide;
                end
                timeout=timeout+1;if(timeout>4000)$fatal(1,"timeout case %0d old %0d/%0d new %0d/%0d",i,old_unit.state,got_old,new_unit.state,got_new);
            end
            request_valid=0;response_ready=0;@(posedge clk);#1;
            if(cycles_new>longest)longest=cycles_new;
            for(s=0;s<16;s=s+1)visits[s]=visits[s]+seen[s];
            checks=checks+1;
            if({r_data_old,r_tag_old,r_flags_old,r_bits_old}!=={r_data_new,r_tag_new,r_flags_new,r_bits_new} ||
               (rounded && !r_bits_old[5] && r_grs_old!==r_grs_new) || (divided && r_tail_old!==r_tail_new))
                $fatal(1,"case %0d %0x: old %020x t%0d f%02x b%02x g%0d d%0d new %020x t%0d f%02x b%02x g%0d d%0d (rounded %0d divided %0d)",
                    i,vectors[i],r_data_old,r_tag_old,r_flags_old,r_bits_old,r_grs_old,r_tail_old,
                    r_data_new,r_tag_new,r_flags_new,r_bits_new,r_grs_new,r_tail_new,rounded,divided);
        end
        $display("PASS arithmetic equivalence: %0d vectors, longest %0d enabled cycles; vectors reaching align %0d, multiply %0d, divide %0d, denormalize %0d, restore %0d",
            checks,longest,visits[5],visits[8],visits[9],visits[11],visits[13]);$finish;
    end
endmodule
