// SPDX-License-Identifier: GPL-3.0-or-later
// Explicit field contract, NOT decoded 8087 controls or interval arithmetic.
`timescale 1ns/1ps
module palim8087_square_x_fields (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [66:0] request_square_word,
    input wire [5:0] request_shift_count,
    input wire [2:0] request_sum_grs,request_b_grs,
    input wire request_carry_in,
    output wire response_valid,
    input wire response_ready,
    output reg [63:0] response_scaled_square,response_x_fraction,
    output reg [2:0] response_x_grs,response_square_grs,
    output reg response_unsupported,
    output wire working
);
    localparam IDLE=2'd0,SHIFT_FIRST=2'd1,SHIFT_SECOND=2'd2,SUBTRACT=2'd3;
    reg [1:0] state;
    reg pending;
    reg [63:0] fraction;
    reg [5:0] shift_count;
    reg [2:0] sum_grs,b_grs;
    reg carry_in;
    wire [66:0] left_operand={64'hc000000000000000,sum_grs};
    wire [66:0] right_operand={fraction,b_grs};
    wire [66:0] difference=left_operand+(~right_operand)+{66'd0,carry_in};
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                fraction<=request_square_word[66:3];shift_count<=request_shift_count;
                sum_grs<=request_sum_grs;b_grs<=request_b_grs;carry_in<=request_carry_in;
                response_square_grs<=request_square_word[2:0];
                response_scaled_square<=0;response_x_fraction<=0;response_x_grs<=0;
                response_unsupported<=request_shift_count<16;
                pending<=request_shift_count<16;
                if(request_shift_count>=16)state<=SHIFT_FIRST;
            end else if(working && step_enable)begin
                case(state)
                    SHIFT_FIRST:begin fraction<=fraction>>shift_count;state<=SHIFT_SECOND;end
                    SHIFT_SECOND:begin fraction<=fraction>>shift_count;state<=SUBTRACT;end
                    SUBTRACT:begin
                        response_scaled_square<=fraction;
                        response_x_fraction<=difference[66:3];response_x_grs<=difference[2:0];
                        state<=IDLE;pending<=1;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
