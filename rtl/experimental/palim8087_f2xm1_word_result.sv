// SPDX-License-Identifier: GPL-3.0-or-later
// Complete explicit word computation; numerical profile remains rejected.
`timescale 1ns/1ps
module palim8087_f2xm1_word_result #(
    parameter EXPERIMENTAL_QUADRATIC32=0,
    parameter EXPERIMENTAL_SHORT_MULTIPLY34=0
) (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    input wire [3:0] request_first_index,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data_lower,response_data_upper,
    output reg response_inexact_lower,response_inexact_upper,response_unsupported,
    output reg [8:0] response_cycles,
    output wire working
);
    localparam [2:0] IDLE=0,WORDS_START=1,WORDS_WAIT=2,QUOTIENT_START=3,QUOTIENT_WAIT=4;
    reg [2:0] state;
    reg pending;
    reg [67:0] value;
    reg [3:0] first;
    reg [86:0] nlo,nhi;
    reg [66:0] dlo,dhi;
    reg [8:0] elapsed;
    wire words_ready,words_valid,words_bad,unused_words_work;
    wire [86:0] words_nlo,words_nhi;
    wire [66:0] words_dlo,words_dhi;
    wire [7:0] unused_words_cycles;
    palim8087_f2xm1_reciprocal_words #(.EXPERIMENTAL_QUADRATIC32(EXPERIMENTAL_QUADRATIC32),
        .EXPERIMENTAL_SHORT_MULTIPLY34(EXPERIMENTAL_SHORT_MULTIPLY34)) words(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==WORDS_START),.request_ready(words_ready),.request_value(value),.request_first_index(first),
        .response_valid(words_valid),.response_ready(state==WORDS_WAIT && step_enable),
        .response_numerator_lower(words_nlo),.response_numerator_upper(words_nhi),
        .response_denominator_lower(words_dlo),.response_denominator_upper(words_dhi),
        .response_unsupported(words_bad),.response_cycles(unused_words_cycles),.working(unused_words_work));
    wire quotient_ready,quotient_valid,quotient_bad,lo_inexact,hi_inexact,unused_quotient_work;
    wire [79:0] lo_data,hi_data;
    wire [7:0] unused_quotient_cycles;
    palim8087_f2xm1_quotient_pair quotients(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==QUOTIENT_START),.request_ready(quotient_ready),
        .request_numerator_lower(nlo),.request_numerator_upper(nhi),.request_denominator_lower(dlo),.request_denominator_upper(dhi),
        .request_rounding(2'd0),.response_valid(quotient_valid),.response_ready(state==QUOTIENT_WAIT && step_enable),
        .response_data_lower(lo_data),.response_data_upper(hi_data),.response_inexact_lower(lo_inexact),.response_inexact_upper(hi_inexact),
        .response_unsupported(quotient_bad),.response_cycles(unused_quotient_cycles),.working(unused_quotient_work));
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                value<=request_value;first<=request_first_index;elapsed<=0;pending<=0;state<=WORDS_START;
                response_data_lower<=0;response_data_upper<=0;response_inexact_lower<=0;response_inexact_upper<=0;
                response_unsupported<=0;response_cycles<=0;
            end else if(working && step_enable)begin
                elapsed<=elapsed+9'd1;
                case(state)
                    WORDS_START:if(words_ready)state<=WORDS_WAIT;
                    WORDS_WAIT:if(words_valid)begin
                        if(words_bad)begin response_unsupported<=1;response_cycles<=elapsed+9'd1;pending<=1;state<=IDLE;end
                        else begin nlo<=words_nlo;nhi<=words_nhi;dlo<=words_dlo;dhi<=words_dhi;state<=QUOTIENT_START;end
                    end
                    QUOTIENT_START:if(quotient_ready)state<=QUOTIENT_WAIT;
                    QUOTIENT_WAIT:if(quotient_valid)begin
                        response_data_lower<=lo_data;response_data_upper<=hi_data;
                        response_inexact_lower<=lo_inexact;response_inexact_upper<=hi_inexact;response_unsupported<=quotient_bad;
                        response_cycles<=elapsed+9'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
