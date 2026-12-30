// SPDX-License-Identifier: GPL-3.0-or-later
// Positive normal output-frame packing, using source-derived exponent assignment.
// Copies fraction fields: no IEEE rounding is performed or selected here.
// Original producer round controls and silicon conformance remain unqualified.
`timescale 1ns/1ps
module palim8087_tangent_finalize (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [63:0] request_x_fraction,
    input wire [67:0] request_y_word,
    input wire [14:0] request_input_exponent,
    input wire request_first_angle_used,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_x,response_y,
    output reg response_unsupported,
    output reg response_cycles,
    output wire working
);
    reg active,pending;
    reg [63:0] x_fraction;
    reg [67:0] y_word;
    wire [2:0] unused_discarded_tail=y_word[2:0];
    reg [14:0] input_exponent;
    reg first_angle_used;
    wire [15:0] y_exponent={1'b0,input_exponent}+{15'd0,first_angle_used}+{15'd0,y_word[67]};
    wire valid_x=x_fraction[63] || x_fraction[62];
    wire valid_y=y_word[67] || y_word[66];
    wire valid_frame=valid_x && valid_y && input_exponent!=0 && input_exponent!=15'h7fff &&
        y_exponent>=1 && y_exponent<=16'd32766;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                x_fraction<=request_x_fraction;y_word<=request_y_word;input_exponent<=request_input_exponent;first_angle_used<=request_first_angle_used;
                response_x<=0;response_y<=0;response_unsupported<=0;response_cycles<=0;active<=1;
            end else if(active && step_enable)begin
                if(valid_frame)begin
                    response_x<=x_fraction[63] ? {1'b0,15'h3fff,x_fraction} : {1'b0,15'h3ffe,x_fraction<<1};
                    response_y<=y_word[67] ? {1'b0,y_exponent[14:0],y_word[67:4]} : {1'b0,y_exponent[14:0],y_word[66:3]};
                end else response_unsupported<=1;
                response_cycles<=1;active<=0;pending<=1;
            end
        end
    end
endmodule
