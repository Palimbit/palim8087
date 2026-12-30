// SPDX-License-Identifier: GPL-3.0-or-later
// One mathematical inverse rotation, positive input magnitudes, separate anchors.
// Explicit-RC X stores to 64 bits; hypothesis, not original transfer control.
`timescale 1ns/1ps
module palim8087_cordic_rotate64_step (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_x,request_y,
    input wire signed [17:0] request_x_exponent,request_y_exponent,
    input wire [3:0] request_index,
    input wire [1:0] request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_x,response_y,
    output reg [79:0] response_x_data,
    output reg signed [17:0] response_x_exponent,response_y_exponent,
    output reg response_x_negative,response_unsupported,
    output reg [8:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,SHIFT_START=3'd1,SHIFT_WAIT=3'd2,ADD_START=3'd3,ADD_WAIT=3'd4;
    reg [2:0] state;
    reg [1:0] phase;
    reg pending;
    reg [1:0] rounding;
    reg [67:0] original_x,original_y,first_operand,second_operand;
    reg [7:0] distance0,distance1,distance2,distance3;
    reg [8:0] elapsed;
    wire signed [19:0] ex={{2{request_x_exponent[17]}},request_x_exponent};
    wire signed [19:0] ey={{2{request_y_exponent[17]}},request_y_exponent};
    wire signed [19:0] index_value=$signed({16'd0,request_index});
    wire signed [19:0] x_anchor=ex>ey-index_value ? ex : ey-index_value;
    wire signed [19:0] y_anchor=ey>ex-index_value ? ey : ex-index_value;
    function automatic [7:0] capped(input signed [19:0] distance);
        capped=distance>=20'sd67 ? 8'd67 : distance[7:0];
    endfunction
    wire shift_ready,shift_valid,shift_bad,unused_shift_working;
    wire [67:0] shifted;
    wire [6:0] unused_shift_cycles;
    wire add_ready,add_valid,add_bad,add_negative,unused_add_working;
    wire raw_ready,raw_valid,raw_bad,raw_negative,temp_ready,temp_valid,temp_bad;
    wire [79:0] temp_data;
    wire [1:0] unused_temp_tag;
    wire [7:0] unused_temp_cycles;
    wire unused_temp_working;
    assign add_ready=phase==1 ? temp_ready : raw_ready;
    assign add_valid=phase==1 ? temp_valid : raw_valid;
    assign add_bad=phase==1 ? temp_bad : raw_bad;
    assign add_negative=phase==1 ? temp_data[79] : raw_negative;
    wire [67:0] added;
    wire [1:0] unused_add_cycles;
    wire [67:0] shift_input=(phase==0 || phase==3) ? original_x : original_y;
    wire [7:0] distance=phase==0 ? distance0 : phase==1 ? distance1 : phase==2 ? distance2 : distance3;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_grs_shift shifter(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==SHIFT_START),.request_ready(shift_ready),.request_word(shift_input),
        .request_left(1'b0),.request_distance(distance),.response_valid(shift_valid),
        .response_ready(state==SHIFT_WAIT && step_enable),.response_word(shifted),.response_unsupported(shift_bad),
        .response_cycles(unused_shift_cycles),.working(unused_shift_working));
    palim8087_grs_add adder(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==ADD_START && phase==3),.request_ready(raw_ready),.request_a(first_operand),.request_b(second_operand),
        .request_subtract(1'b0),.response_valid(raw_valid),.response_ready(state==ADD_WAIT && phase==3 && step_enable),
        .response_word(added),.response_negative(raw_negative),.response_unsupported(raw_bad),
        .response_cycles(unused_add_cycles),.working(unused_add_working));
    palim8087_temporary64 temporary(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==ADD_START && phase==1),.request_ready(temp_ready),.request_a(first_operand),.request_b(second_operand),
        .request_subtract(1'b1),.request_exponent(response_x_exponent),.request_rounding(rounding),
        .response_valid(temp_valid),.response_ready(state==ADD_WAIT && phase==1 && step_enable),.response_data(temp_data),
        .response_tag(unused_temp_tag),.response_unsupported(temp_bad),.response_cycles(unused_temp_cycles),.working(unused_temp_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                original_x<=request_x;original_y<=request_y;phase<=0;elapsed<=0;rounding<=request_rounding;response_x_data<=0;
                response_x<=0;response_y<=0;response_x_negative<=0;response_unsupported<=0;response_cycles<=0;
                response_x_exponent<=x_anchor[17:0];response_y_exponent<=y_anchor[17:0];
                distance0<=capped(x_anchor-ex);distance1<=capped(x_anchor-ey+index_value);
                distance2<=capped(y_anchor-ey);distance3<=capped(y_anchor-ex+index_value);
                state<=SHIFT_START;
            end else if(working && step_enable)begin
                elapsed<=elapsed+9'd1;
                case(state)
                    SHIFT_START:if(shift_ready)state<=SHIFT_WAIT;
                    SHIFT_WAIT:if(shift_valid)begin
                        if(shift_bad)begin
                            response_x<=0;response_y<=0;response_x_data<=0;response_x_negative<=0;response_unsupported<=1;
                            response_cycles<=elapsed+9'd1;state<=IDLE;pending<=1;
                        end else if(phase==0 || phase==2)begin first_operand<=shifted;phase<=phase+2'd1;state<=SHIFT_START;end
                        else begin second_operand<=shifted;state<=ADD_START;end
                    end
                    ADD_START:if(add_ready)state<=ADD_WAIT;
                    ADD_WAIT:if(add_valid)begin
                        if(add_bad)begin
                            response_x<=0;response_y<=0;response_x_data<=0;response_x_negative<=0;response_unsupported<=1;
                            response_cycles<=elapsed+9'd1;state<=IDLE;pending<=1;
                        end else if(phase==1)begin
                            response_x<={1'b0,temp_data[63:0],3'd0};response_x_negative<=add_negative;response_x_data<=temp_data;
                            response_x_exponent<=$signed({3'd0,temp_data[78:64]})-18'sd16383;phase<=2;state<=SHIFT_START;
                        end else begin
                            response_y<=added;response_cycles<=elapsed+9'd1;state<=IDLE;pending<=1;
                        end
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
