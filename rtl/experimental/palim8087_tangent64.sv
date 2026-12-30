// SPDX-License-Identifier: GPL-3.0-or-later
// Frontend -> explicit initial/per-rotation X64 stores -> final Y64 store.
// Uniform RC is an experimental profile, NOT qualified original FPTAN policy.
`timescale 1ns/1ps
module palim8087_tangent64 (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_angle,
    input wire [1:0] request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_x,response_y,
    output reg response_unsupported,
    output reg [13:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,FRONT_START=3'd1,FRONT_WAIT=3'd2,TEMP_START=3'd3,TEMP_WAIT=3'd4,
        SCAN=3'd5,ROTATE_START=3'd6,ROTATE_WAIT=3'd7;
    reg [2:0] state;
    reg pending,final_y;
    reg [79:0] angle;
    reg [1:0] rounding;
    reg [67:0] x,y;
    reg signed [17:0] ex,ey;
    reg [15:0] decisions;
    reg [3:0] index;
    reg [13:0] elapsed;
    wire front_ready,front_valid,front_bad,unused_front_working;
    wire [67:0] front_x,front_y;wire signed [17:0] front_ex,front_ey;wire [15:0] front_q;
    wire [6:0] unused_front_cycles;
    wire temp_ready,temp_valid,temp_bad,unused_temp_working;wire [79:0] temp_data;
    wire [1:0] unused_temp_tag;wire [7:0] unused_temp_cycles;
    wire rotate_ready,rotate_valid,rotate_bad,rotate_negative,unused_rotate_working;
    wire [67:0] rotated_x,rotated_y;wire signed [17:0] rotated_ex,rotated_ey;
    wire [79:0] rotated_x_data;wire [8:0] unused_rotate_cycles;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_tangent_frontend frontend(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==FRONT_START),.request_ready(front_ready),.request_angle(angle),
        .response_valid(front_valid),.response_ready(state==FRONT_WAIT && step_enable),.response_x(front_x),.response_y(front_y),
        .response_x_exponent(front_ex),.response_y_exponent(front_ey),.response_decisions(front_q),
        .response_unsupported(front_bad),.response_cycles(unused_front_cycles),.working(unused_front_working));
    palim8087_temporary64 temporary(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==TEMP_START),.request_ready(temp_ready),.request_a(final_y ? y : x),.request_b(68'd0),
        .request_subtract(1'b0),.request_exponent(final_y ? ey : ex),.request_rounding(rounding),
        .response_valid(temp_valid),.response_ready(state==TEMP_WAIT && step_enable),.response_data(temp_data),
        .response_tag(unused_temp_tag),.response_unsupported(temp_bad),.response_cycles(unused_temp_cycles),.working(unused_temp_working));
    palim8087_cordic_rotate64_step rotate(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==ROTATE_START),.request_ready(rotate_ready),.request_x(x),.request_y(y),
        .request_x_exponent(ex),.request_y_exponent(ey),.request_index(index),.request_rounding(rounding),
        .response_valid(rotate_valid),.response_ready(state==ROTATE_WAIT && step_enable),.response_x(rotated_x),.response_y(rotated_y),
        .response_x_exponent(rotated_ex),.response_y_exponent(rotated_ey),.response_x_data(rotated_x_data),
        .response_x_negative(rotate_negative),.response_unsupported(rotate_bad),.response_cycles(unused_rotate_cycles),.working(unused_rotate_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                angle<=request_angle;rounding<=request_rounding;elapsed<=0;response_cycles<=0;
                response_x<=0;response_y<=0;response_unsupported<=0;state<=FRONT_START;
            end else if(working && step_enable)begin
                elapsed<=elapsed+14'd1;
                case(state)
                    FRONT_START:if(front_ready)state<=FRONT_WAIT;
                    FRONT_WAIT:if(front_valid)begin
                        if(front_bad)begin response_unsupported<=1;response_cycles<=elapsed+14'd1;state<=IDLE;pending<=1;end
                        else begin x<=front_x;y<=front_y;ex<=front_ex;ey<=front_ey;decisions<=front_q;index<=15;final_y<=0;state<=TEMP_START;end
                    end
                    TEMP_START:if(temp_ready)state<=TEMP_WAIT;
                    TEMP_WAIT:if(temp_valid)begin
                        if(temp_bad || temp_data[79])begin
                            response_x<=0;response_y<=0;response_unsupported<=1;response_cycles<=elapsed+14'd1;state<=IDLE;pending<=1;
                        end else if(final_y)begin response_y<=temp_data;response_cycles<=elapsed+14'd1;state<=IDLE;pending<=1;end
                        else begin
                            x<={1'b0,temp_data[63:0],3'd0};ex<=$signed({3'd0,temp_data[78:64]})-18'sd16383;response_x<=temp_data;
                            if(decisions==0)begin final_y<=1;state<=TEMP_START;end else state<=SCAN;
                        end
                    end
                    SCAN:begin
                        if(decisions[4'(4'd15-index)])state<=ROTATE_START;
                        else if(index==0)begin final_y<=1;state<=TEMP_START;end
                        else index<=index-4'd1;
                    end
                    ROTATE_START:if(rotate_ready)state<=ROTATE_WAIT;
                    ROTATE_WAIT:if(rotate_valid)begin
                        if(rotate_bad || rotate_negative)begin
                            response_x<=0;response_y<=0;response_unsupported<=1;response_cycles<=elapsed+14'd1;state<=IDLE;pending<=1;
                        end else begin
                            x<=rotated_x;y<=rotated_y;ex<=rotated_ex;ey<=rotated_ey;response_x<=rotated_x_data;
                            if(index==0)begin final_y<=1;state<=TEMP_START;end
                            else begin index<=index-4'd1;state<=SCAN;end
                        end
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
