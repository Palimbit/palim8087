// SPDX-License-Identifier: GPL-3.0-or-later
// Mathematical word reduction -> literal fraction copy -> explicit field seed.
// Experimental: low-field policy is requested, not decoded from original CW.
`timescale 1ns/1ps
module palim8087_tangent_field_frontend (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_angle,
    input wire [2:0] request_sum_grs,request_b_grs,
    input wire request_carry_in,request_keep_product_grs,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_x,response_y,
    output wire signed [17:0] response_x_exponent,response_y_exponent,
    output reg [63:0] response_residual_fraction,
    output reg [2:0] response_product_grs,response_x_grs,
    output reg [15:0] response_decisions,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,REDUCE_START=3'd1,REDUCE_WAIT=3'd2,
        PRODUCT_START=3'd3,PRODUCT_WAIT=3'd4,FIELDS_START=3'd5,FIELDS_WAIT=3'd6;
    reg [2:0] state;
    reg pending;
    reg [67:0] input_word;
    reg [3:0] first_index;
    reg [63:0] fraction;
    reg [66:0] product_word;
    reg [2:0] configured_sum_grs,b_grs;
    reg carry_in,keep_product_grs;
    reg [6:0] elapsed;
    wire reduce_ready,reduce_valid,reduce_bad,unused_reduce_working;
    wire [67:0] reduced;
    wire [2:0] unused_residual_low_fields=reduced[2:0];
    wire [15:0] decisions;
    wire [4:0] unused_reduce_cycles;
    wire product_ready,product_valid,unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire fields_ready,fields_valid,fields_bad,unused_fields_working;
    wire [63:0] fields_x,unused_fields_q;
    wire [2:0] fields_grs,unused_fields_product_grs;
    wire [65:0] triple={2'd0,fraction}+{1'b0,fraction,1'b0};
    wire supported=!request_angle[79] && request_angle[63] && request_angle[78:64]>=16367 &&
        request_angle[78:64]<=16382 && request_angle<=80'h3ffec90fdaa22168c234;
    assign response_x_exponent=18'sd0;
    assign response_y_exponent=-18'sd16;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_cordic_reduce reducer(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==REDUCE_START),.request_ready(reduce_ready),
        .request_value(input_word),.request_first_index(first_index),
        .response_valid(reduce_valid),.response_ready(state==REDUCE_WAIT && step_enable),
        .response_value(reduced),.response_decisions(decisions),.response_unsupported(reduce_bad),
        .response_cycles(unused_reduce_cycles),.working(unused_reduce_working));
    palim8087_transcendental_product square(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==PRODUCT_START),.request_ready(product_ready),
        .request_a(fraction),.request_b(fraction),.response_valid(product_valid),
        .response_ready(state==PRODUCT_WAIT && step_enable),.response_product(product),
        .response_cycles(unused_product_cycles),.working(unused_product_working));
    palim8087_square_x_fields x_fields(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==FIELDS_START),.request_ready(fields_ready),
        .request_square_word(product_word),.request_shift_count(6'd16),
        .request_sum_grs(keep_product_grs ? product_word[2:0] : configured_sum_grs),
        .request_b_grs(b_grs),.request_carry_in(carry_in),
        .response_valid(fields_valid),.response_ready(state==FIELDS_WAIT && step_enable),
        .response_scaled_square(unused_fields_q),.response_x_fraction(fields_x),
        .response_x_grs(fields_grs),.response_square_grs(unused_fields_product_grs),
        .response_unsupported(fields_bad),.working(unused_fields_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x<=0;response_y<=0;response_residual_fraction<=0;
                response_product_grs<=0;response_x_grs<=0;response_decisions<=0;
                response_cycles<=0;elapsed<=0;response_unsupported<=!supported;
                configured_sum_grs<=request_sum_grs;b_grs<=request_b_grs;
                carry_in<=request_carry_in;keep_product_grs<=request_keep_product_grs;
                input_word<={1'b0,request_angle[63:0],3'd0};
                first_index<=4'(15'd16382-request_angle[78:64]);
                pending<=!supported;if(supported)state<=REDUCE_START;
            end else if(working && step_enable)begin
                elapsed<=elapsed+7'd1;
                case(state)
                    REDUCE_START:if(reduce_ready)state<=REDUCE_WAIT;
                    REDUCE_WAIT:if(reduce_valid)begin
                        if(reduce_bad || reduced[67])begin
                            response_unsupported<=1;response_cycles<=elapsed+7'd1;pending<=1;state<=IDLE;
                        end else begin
                            // Fraction field copy: no leading-bit insertion, normalization or rounding.
                            fraction<=reduced[66:3];response_residual_fraction<=reduced[66:3];
                            response_decisions<=decisions;state<=PRODUCT_START;
                        end
                    end
                    PRODUCT_START:if(product_ready)state<=PRODUCT_WAIT;
                    PRODUCT_WAIT:if(product_valid)begin
                        product_word<={product[127:62],|product[61:0]};
                        response_product_grs<={product[63:62],|product[61:0]};state<=FIELDS_START;
                    end
                    FIELDS_START:if(fields_ready)state<=FIELDS_WAIT;
                    FIELDS_WAIT:if(fields_valid)begin
                        response_x<={1'b0,fields_x,3'b000};response_x_grs<=fields_grs;
                        response_y<={triple,2'b00};response_unsupported<=fields_bad;
                        response_cycles<=elapsed+7'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
