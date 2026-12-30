// SPDX-License-Identifier: GPL-3.0-or-later
// Exact Padé seed -> 68-bit coordinates with OR tails; NOT a chip rounding profile.
`timescale 1ns/1ps
module palim8087_tangent_seed (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_residual,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_x,response_y,
    output reg signed [17:0] response_x_exponent,response_y_exponent,
    output reg response_unsupported,
    output reg [5:0] response_cycles,
    output wire working
);
    localparam IDLE=2'd0,START=2'd1,WAIT_PRODUCT=2'd2;
    reg [1:0] state;
    reg pending;
    reg [63:0] significand;
    reg signed [17:0] exponent;
    wire product_ready,product_valid;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire unused_product_working;
    wire [7:0] distance=8'(18'sd61-(exponent<<<1));
    wire [67:0] quotient=68'(product>>distance);
    wire discarded=|(product & ((128'd1<<distance)-128'd1));
    // x*2^66 = 3*2^65 - product/2^distance. A nonzero tail BORROWS
    // before sticky is encoded: subtracting only floor(product/2^d) loses it.
    wire [67:0] x_floor=(68'd3<<65)-quotient-{67'd0,discarded};
    wire [65:0] triple={2'd0,significand}+{1'b0,significand,1'b0};
    wire request_supported=!request_residual[79] && request_residual[63] &&
        request_residual[78:64]>=15'd16301 && request_residual[78:64]<=15'd16367;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_transcendental_product square(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==START),.request_ready(product_ready),.request_a(significand),.request_b(significand),
        .response_valid(product_valid),.response_ready(state==WAIT_PRODUCT && step_enable),
        .response_product(product),.response_cycles(unused_product_cycles),.working(unused_product_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x<=0;response_y<=0;response_x_exponent<=0;response_y_exponent<=0;
                response_cycles<=0;response_unsupported<=!request_supported;
                significand<=request_residual[63:0];
                exponent<=$signed({3'd0,request_residual[78:64]})-18'sd16383;
                pending<=!request_supported;
                if(request_supported)state<=START;
            end else if(working && step_enable)begin
                case(state)
                    START:if(product_ready)state<=WAIT_PRODUCT;
                    WAIT_PRODUCT:if(product_valid)begin
                        response_x<=x_floor | {67'd0,discarded};
                        response_y<={triple,2'b00};
                        response_x_exponent<=0;response_y_exponent<=exponent;
                        response_cycles<=35;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
