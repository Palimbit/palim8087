// SPDX-License-Identifier: GPL-3.0-or-later
// Two independent quotient latencies, retained until both results are ready.
`timescale 1ns/1ps
module palim8087_f2xm1_quotient_pair (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [86:0] request_numerator_lower,request_numerator_upper,
    input wire [66:0] request_denominator_lower,request_denominator_upper,
    input wire [1:0] request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data_lower,response_data_upper,
    output reg response_inexact_lower,response_inexact_upper,response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [1:0] IDLE=0,START=1,WAIT_RESULTS=2;
    reg [1:0] state,rounding;
    reg pending;
    reg [86:0] nlo,nhi;
    reg [66:0] dlo,dhi;
    reg [7:0] elapsed;
    wire lo_ready,hi_ready,lo_valid,hi_valid,lo_bad,hi_bad,lo_inexact,hi_inexact;
    wire unused_lo_work,unused_hi_work;
    wire [79:0] lo_data,hi_data;
    wire [7:0] unused_lo_cycles,unused_hi_cycles;
    wire launch=state==START && lo_ready && hi_ready;
    palim8087_f2xm1_quotient lower(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(launch),.request_ready(lo_ready),
        .request_numerator(nlo),.request_denominator(dlo),.request_rounding(rounding),
        .response_valid(lo_valid),.response_ready(state==WAIT_RESULTS && step_enable && hi_valid),
        .response_data(lo_data),.response_inexact(lo_inexact),.response_unsupported(lo_bad),
        .response_cycles(unused_lo_cycles),.working(unused_lo_work));
    palim8087_f2xm1_quotient upper(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(launch),.request_ready(hi_ready),
        .request_numerator(nhi),.request_denominator(dhi),.request_rounding(rounding),
        .response_valid(hi_valid),.response_ready(state==WAIT_RESULTS && step_enable && lo_valid),
        .response_data(hi_data),.response_inexact(hi_inexact),.response_unsupported(hi_bad),
        .response_cycles(unused_hi_cycles),.working(unused_hi_work));
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                nlo<=request_numerator_lower;nhi<=request_numerator_upper;
                dlo<=request_denominator_lower;dhi<=request_denominator_upper;rounding<=request_rounding;
                pending<=0;elapsed<=0;state<=START;
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                if(state==START && lo_ready && hi_ready)state<=WAIT_RESULTS;
                else if(state==WAIT_RESULTS && lo_valid && hi_valid)begin
                    response_data_lower<=lo_data;response_data_upper<=hi_data;
                    response_inexact_lower<=lo_inexact;response_inexact_upper<=hi_inexact;response_unsupported<=lo_bad || hi_bad;
                    response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                end
            end
        end
    end
endmodule
