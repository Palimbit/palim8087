// SPDX-License-Identifier: GPL-3.0-or-later
// Magnitude transfer: bit 0 is an OR tail, NOT a finite low-order digit.
// Serial service cadence is an implementation choice, not 8087 timing.
`timescale 1ns/1ps
module palim8087_grs_shift (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_word,
    input wire request_left,
    input wire [7:0] request_distance,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_word,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    reg active,pending,left;
    reg [6:0] remaining;
    wire ambiguous=request_left && request_distance!=0 && request_word[0];
    wire immediate=ambiguous || request_distance==0 || request_word==0;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_word<=ambiguous ? 68'd0 : request_word;
                response_unsupported<=ambiguous;response_cycles<=0;left<=request_left;
                remaining<=request_left ? (request_distance>68 ? 7'd68 : request_distance[6:0]) :
                    (request_distance>67 ? 7'd67 : request_distance[6:0]);
                active<=!immediate;pending<=immediate;
            end else if(active && step_enable)begin
                response_cycles<=response_cycles+7'd1;remaining<=remaining-7'd1;
                if(left)begin
                    if(response_word[67])begin
                        response_word<=0;response_unsupported<=1;active<=0;pending<=1;
                    end else response_word<=response_word<<1;
                end else response_word<={1'b0,response_word[67:2],response_word[1]|response_word[0]};
                if(remaining==1)begin active<=0;pending<=1;end
            end
        end
    end
endmodule
