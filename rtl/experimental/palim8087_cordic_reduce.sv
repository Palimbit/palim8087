// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental exact integer-word reduction. Low bits are literal, NOT OR tails.
`timescale 1ns/1ps
module palim8087_cordic_reduce (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    input wire [3:0] request_first_index,
    output wire response_valid,
    input wire response_ready,
    output wire [67:0] response_value,
    output wire [15:0] response_decisions,
    output reg response_unsupported,
    output wire [4:0] response_cycles,
    output wire working
);
    reg active,pending;
    reg [3:0] index;
    reg [67:0] residual;
    reg [15:0] decisions;
    reg [4:0] elapsed;
    wire [67:0] threshold={1'b0,angle_word(index)};
    wire take=residual>threshold;
    wire [67:0] remaining=take ? residual-threshold : residual;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign response_value=residual;
    assign response_decisions=decisions;
    assign response_cycles=elapsed;
    // BEGIN GENERATED MATHEMATICAL CONSTANTS
    function automatic [66:0] angle_word(input [3:0] address);
        case(address)
            4'd0:angle_word=67'h6487ed5110b4611a6;
            4'd1:angle_word=67'h76b19c1586ed3da2b;
            4'd2:angle_word=67'h7d6dd7e4b203758ab;
            4'd3:angle_word=67'h7f56ea6ab0bdb7196;
            4'd4:angle_word=67'h7fd56edcb3f7a71b6;
            4'd5:angle_word=67'h7ff556eea5d892a13;
            4'd6:angle_word=67'h7ffd556eedca6addf;
            4'd7:angle_word=67'h7fff5556eeea5cb40;
            4'd8:angle_word=67'h7fffd5556eeedca5d;
            4'd9:angle_word=67'h7ffff55556eeeea5c;
            4'd10:angle_word=67'h7ffffd55556eeeedc;
            4'd11:angle_word=67'h7fffff555556eeeee;
            4'd12:angle_word=67'h7fffffd555556eeee;
            4'd13:angle_word=67'h7ffffff5555556eee;
            4'd14:angle_word=67'h7ffffffd5555556ee;
            4'd15:angle_word=67'h7fffffff55555556e;
        endcase
    endfunction
    // END GENERATED MATHEMATICAL CONSTANTS
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                residual<=request_value[67] ? 68'd0 : request_value;decisions<=0;elapsed<=0;
                index<=request_first_index;response_unsupported<=request_value[67];
                active<=!request_value[67];pending<=request_value[67];
            end else if(active && step_enable)begin
                elapsed<=elapsed+5'd1;decisions[4'(4'd15-index)]<=take;
                if(index==15)begin residual<=remaining;active<=0;pending<=1;end
                else begin residual<=remaining<<1;index<=index+4'd1;end
            end
        end
    end
endmodule
