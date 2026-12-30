// SPDX-License-Identifier: GPL-3.0-or-later
// Exact unsigned significand product. No floating rounding, flags or chip clocks.
`timescale 1ns/1ps
// WIDTH is even so the last radix-four digit contains two bits.
module palim8087_transcendental_product #(
    parameter integer WIDTH = 64
) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [WIDTH-1:0] request_a,request_b,
    output wire response_valid,
    input wire response_ready,
    output wire [2*WIDTH-1:0] response_product,
    output wire [5:0] response_cycles,
    output wire working
);
    localparam IDLE=2'd0,PREPARE=2'd1,MULTIPLY=2'd2;
    reg [1:0] state;
    reg pending;
    localparam integer INDEX_BITS = $clog2(WIDTH / 2);
    reg [INDEX_BITS-1:0] digit_index;
    reg [WIDTH-1:0] multiplicand;
    reg [WIDTH+1:0] triple;
    reg [2*WIDTH-1:0] accumulator;
    reg [WIDTH+1:0] digit_product;
    always_comb begin
        case(accumulator[1:0])
            2'd0:digit_product=0;
            2'd1:digit_product={2'd0,multiplicand};
            2'd2:digit_product={1'b0,multiplicand,1'b0};
            default:digit_product=triple;
        endcase
    end
    // Share the adder between preparing 3*A and radix-four accumulation.
    wire [WIDTH+1:0] adder_left=state==PREPARE ? {2'd0,multiplicand} : {2'd0,accumulator[2*WIDTH-1:WIDTH]};
    wire [WIDTH+1:0] adder_right=state==PREPARE ? {1'b0,multiplicand,1'b0} : digit_product;
    wire [WIDTH+1:0] sum=adder_left+adder_right;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign response_product=accumulator;
    assign response_cycles=6'(WIDTH / 2 + 1);
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                multiplicand<=request_a;accumulator<={{WIDTH{1'b0}},request_b};
                digit_index<=0;pending<=0;state<=PREPARE;
            end else if(working && step_enable)begin
                case(state)
                    PREPARE:begin triple<=sum;state<=MULTIPLY;end
                    MULTIPLY:begin
                        accumulator<={sum,accumulator[WIDTH-1:2]};
                        if(digit_index==INDEX_BITS'(WIDTH / 2 - 1))begin state<=IDLE;pending<=1;end
                        else digit_index<=digit_index+1'b1;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
