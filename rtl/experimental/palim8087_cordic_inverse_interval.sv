// SPDX-License-Identifier: GPL-3.0-or-later
// Outward-rounded interval instrument, NOT the original 8087 datapath.
// Signed endpoints share an arbitrary common binary unit; no GRS reinterpretation.
`timescale 1ns/1ps
module palim8087_cordic_inverse_interval #(
    parameter integer WIDTH=192
)(
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire signed [WIDTH-1:0] request_x_lower,request_x_upper,
    input wire signed [WIDTH-1:0] request_y_lower,request_y_upper,
    input wire [15:0] request_decisions,
    output wire response_valid,
    input wire response_ready,
    output reg signed [WIDTH-1:0] response_x_lower,response_x_upper,
    output reg signed [WIDTH-1:0] response_y_lower,response_y_upper,
    output reg response_unsupported,
    output reg [4:0] response_cycles,
    output wire working
);
    reg active,pending;
    reg [3:0] index;
    reg [15:0] decisions;
    // One extra bit retains both endpoint sums and negation of the minimum.
    function automatic signed [WIDTH:0] floor_shift(input signed [WIDTH-1:0] value,input [3:0] distance);
        floor_shift=$signed({value[WIDTH-1],value}) >>> distance;
    endfunction
    function automatic signed [WIDTH:0] ceil_shift(input signed [WIDTH-1:0] value,input [3:0] distance);
        reg signed [WIDTH:0] wide;
        begin wide=$signed({value[WIDTH-1],value});ceil_shift=-((-wide) >>> distance);end
    endfunction
    wire signed [WIDTH:0] next_x_lower=$signed({response_x_lower[WIDTH-1],response_x_lower})-ceil_shift(response_y_upper,index);
    wire signed [WIDTH:0] next_x_upper=$signed({response_x_upper[WIDTH-1],response_x_upper})-floor_shift(response_y_lower,index);
    wire signed [WIDTH:0] next_y_lower=$signed({response_y_lower[WIDTH-1],response_y_lower})+floor_shift(response_x_lower,index);
    wire signed [WIDTH:0] next_y_upper=$signed({response_y_upper[WIDTH-1],response_y_upper})+ceil_shift(response_x_upper,index);
    wire overflowed=(next_x_lower[WIDTH]!=next_x_lower[WIDTH-1]) || (next_x_upper[WIDTH]!=next_x_upper[WIDTH-1]) ||
        (next_y_lower[WIDTH]!=next_y_lower[WIDTH-1]) || (next_y_upper[WIDTH]!=next_y_upper[WIDTH-1]);
    wire invalid_request=request_x_lower>request_x_upper || request_y_lower>request_y_upper;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x_lower<=invalid_request ? '0 : request_x_lower;
                response_x_upper<=invalid_request ? '0 : request_x_upper;
                response_y_lower<=invalid_request ? '0 : request_y_lower;
                response_y_upper<=invalid_request ? '0 : request_y_upper;
                decisions<=request_decisions;index<=15;response_cycles<=0;
                response_unsupported<=invalid_request;active<=!invalid_request;pending<=invalid_request;
            end else if(active && step_enable)begin
                response_cycles<=response_cycles+5'd1;
                if(decisions[4'(4'd15-index)])begin
                    if(overflowed)begin
                        response_x_lower<=0;response_x_upper<=0;response_y_lower<=0;response_y_upper<=0;
                        response_unsupported<=1;active<=0;pending<=1;
                    end else begin
                        // All four expressions use the OLD endpoints.
                        response_x_lower<=next_x_lower[WIDTH-1:0];response_x_upper<=next_x_upper[WIDTH-1:0];
                        response_y_lower<=next_y_lower[WIDTH-1:0];response_y_upper<=next_y_upper[WIDTH-1:0];
                    end
                end
                if(index==0)begin active<=0;pending<=1;end
                else index<=index-4'd1;
            end
        end
    end
endmodule
