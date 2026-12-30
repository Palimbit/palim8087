// SPDX-License-Identifier: GPL-3.0-or-later
// Conservative positive-coordinate reconstruction; NOT original chip rounding.
`timescale 1ns/1ps
module palim8087_cordic_inverse_grs (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_x,request_y,
    input wire signed [17:0] request_x_exponent,request_y_exponent,
    input wire [15:0] request_decisions,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_x,response_y,
    output reg signed [17:0] response_x_exponent,response_y_exponent,
    output reg response_unsupported,
    output reg [12:0] response_cycles,
    output wire working
);
    localparam IDLE=2'd0,SCAN=2'd1,START=2'd2,WAIT_STEP=2'd3;
    reg [1:0] state;
    reg pending;
    reg [3:0] index;
    reg [15:0] decisions;
    reg [12:0] elapsed;
    wire rotate_ready,rotate_valid,rotate_bad,rotate_negative,unused_rotate_working;
    wire [67:0] rotated_x,rotated_y;
    wire signed [17:0] rotated_ex,rotated_ey;
    wire [8:0] unused_rotate_cycles;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_cordic_rotate_step rotate(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==START),.request_ready(rotate_ready),.request_x(response_x),.request_y(response_y),
        .request_x_exponent(response_x_exponent),.request_y_exponent(response_y_exponent),.request_index(index),
        .response_valid(rotate_valid),.response_ready(state==WAIT_STEP && step_enable),.response_x(rotated_x),.response_y(rotated_y),
        .response_x_exponent(rotated_ex),.response_y_exponent(rotated_ey),.response_x_negative(rotate_negative),
        .response_unsupported(rotate_bad),.response_cycles(unused_rotate_cycles),.working(unused_rotate_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x<=request_x;response_y<=request_y;response_x_exponent<=request_x_exponent;response_y_exponent<=request_y_exponent;
                response_unsupported<=0;response_cycles<=0;elapsed<=0;index<=15;decisions<=request_decisions;
                pending<=request_decisions==0;if(request_decisions!=0)state<=SCAN;
            end else if(working && step_enable)begin
                elapsed<=elapsed+13'd1;
                case(state)
                    SCAN:begin
                        if(decisions[4'(4'd15-index)])state<=START;
                        else if(index==0)begin response_cycles<=elapsed+13'd1;state<=IDLE;pending<=1;end
                        else index<=index-4'd1;
                    end
                    START:if(rotate_ready)state<=WAIT_STEP;
                    WAIT_STEP:if(rotate_valid)begin
                        if(rotate_bad || rotate_negative)begin
                            response_x<=0;response_y<=0;response_x_exponent<=0;response_y_exponent<=0;
                            response_unsupported<=1;response_cycles<=elapsed+13'd1;state<=IDLE;pending<=1;
                        end else begin
                            response_x<=rotated_x;response_y<=rotated_y;response_x_exponent<=rotated_ex;response_y_exponent<=rotated_ey;
                            if(index==0)begin response_cycles<=elapsed+13'd1;state<=IDLE;pending<=1;end
                            else begin index<=index-4'd1;state<=SCAN;end
                        end
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
