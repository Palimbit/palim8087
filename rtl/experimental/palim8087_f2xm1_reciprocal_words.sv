// SPDX-License-Identifier: GPL-3.0-or-later
// Exact explicit word pipeline. Numerical profile still rejected; not ISA F2XM1.
`timescale 1ns/1ps
module palim8087_f2xm1_reciprocal_words #(
    parameter EXPERIMENTAL_QUADRATIC32=0,
    parameter EXPERIMENTAL_SHORT_MULTIPLY34=0
) (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    input wire [3:0] request_first_index,
    output wire response_valid,
    input wire response_ready,
    output reg [86:0] response_numerator_lower,response_numerator_upper,
    output reg [66:0] response_denominator_lower,response_denominator_upper,
    output reg response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [2:0] IDLE=0,REDUCE_START=1,REDUCE_WAIT=2,PAIR_START=3,PAIR_WAIT=4,INVERSE_START=5,INVERSE_WAIT=6;
    reg [2:0] state;
    reg pending;
    reg [67:0] value,residual;
    reg [3:0] first;
    reg [15:0] decisions;
    reg [68:0] numerator;
    reg [7:0] elapsed;
    wire red_ready,red_valid,red_bad,unused_red_work;
    wire [67:0] red_residual;
    wire [15:0] red_decisions;
    wire [4:0] unused_red_cycles;
    palim8087_exponential_reduce reduction(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==REDUCE_START),.request_ready(red_ready),.request_value(value),.request_first_index(first),
        .response_valid(red_valid),.response_ready(state==REDUCE_WAIT && step_enable),
        .response_value(red_residual),.response_decisions(red_decisions),.response_unsupported(red_bad),
        .response_cycles(unused_red_cycles),.working(unused_red_work));
    wire pair_ready,pair_valid,pair_bad,unused_pair_work;
    wire [79:0] unused_pair_data;
    wire [68:0] pair_numerator;
    wire [66:0] pair_lower,pair_upper;
    wire [15:0] pair_decisions;
    wire [7:0] unused_pair_cycles;
    palim8087_f2xm1_seed_pair #(.EXPERIMENTAL_QUADRATIC32(EXPERIMENTAL_QUADRATIC32),
        .EXPERIMENTAL_SHORT_MULTIPLY34(EXPERIMENTAL_SHORT_MULTIPLY34)) seed_pair(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==PAIR_START),.request_ready(pair_ready),.request_value(residual),.request_decisions(decisions),
        .response_valid(pair_valid),.response_ready(state==PAIR_WAIT && step_enable),
        .response_data(unused_pair_data),.response_numerator(pair_numerator),
        .response_denominator_lower(pair_lower),.response_denominator_upper(pair_upper),
        .response_decisions(pair_decisions),.response_unsupported(pair_bad),
        .response_cycles(unused_pair_cycles),.working(unused_pair_work));
    wire lower_ready,upper_ready,lower_valid,upper_valid,lower_bad,upper_bad;
    wire unused_lower_work,unused_upper_work;
    wire [86:0] lower_result,upper_result;
    wire [4:0] unused_lower_cycles,unused_upper_cycles;
    wire inverse_request=state==INVERSE_START && lower_ready && upper_ready;
    palim8087_f2xm1_reconstruct_words lower_inverse(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(inverse_request),.request_ready(lower_ready),
        .request_numerator({14'd0,numerator}),.request_denominator(response_denominator_lower),.request_decisions(decisions),
        .response_valid(lower_valid),.response_ready(state==INVERSE_WAIT && step_enable && upper_valid),
        .response_numerator(lower_result),.response_unsupported(lower_bad),.response_cycles(unused_lower_cycles),.working(unused_lower_work));
    palim8087_f2xm1_reconstruct_words upper_inverse(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(inverse_request),.request_ready(upper_ready),
        .request_numerator({14'd0,numerator}),.request_denominator(response_denominator_upper),.request_decisions(decisions),
        .response_valid(upper_valid),.response_ready(state==INVERSE_WAIT && step_enable && lower_valid),
        .response_numerator(upper_result),.response_unsupported(upper_bad),.response_cycles(unused_upper_cycles),.working(unused_upper_work));
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                value<=request_value;first<=request_first_index;elapsed<=0;pending<=0;state<=REDUCE_START;
                response_numerator_lower<=0;response_numerator_upper<=0;
                response_denominator_lower<=0;response_denominator_upper<=0;response_unsupported<=0;response_cycles<=0;
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    REDUCE_START:if(red_ready)state<=REDUCE_WAIT;
                    REDUCE_WAIT:if(red_valid)begin
                        if(red_bad)begin response_unsupported<=1;response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;end
                        else begin residual<=red_residual;decisions<=red_decisions;state<=PAIR_START;end
                    end
                    PAIR_START:if(pair_ready)state<=PAIR_WAIT;
                    PAIR_WAIT:if(pair_valid)begin
                        if(pair_bad)begin response_unsupported<=1;response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;end
                        else begin
                            numerator<=pair_numerator;response_denominator_lower<=pair_lower;response_denominator_upper<=pair_upper;
                            decisions<=pair_decisions;state<=INVERSE_START;
                        end
                    end
                    INVERSE_START:if(lower_ready && upper_ready)state<=INVERSE_WAIT;
                    INVERSE_WAIT:if(lower_valid && upper_valid)begin
                        response_numerator_lower<=lower_result;response_numerator_upper<=upper_result;
                        response_unsupported<=lower_bad || upper_bad;response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
