// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental word reduction -> explicit RNE64 transfer -> rational seed.
// No original-chip round-control, ISA exceptions or architectural FPTAN claims.
`timescale 1ns/1ps
module palim8087_tangent_frontend (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_angle,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_x,response_y,
    output reg signed [17:0] response_x_exponent,response_y_exponent,
    output reg [15:0] response_decisions,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,REDUCE_START=3'd1,REDUCE_WAIT=3'd2,PACK_START=3'd3,
        PACK_WAIT=3'd4,SEED_START=3'd5,SEED_WAIT=3'd6;
    reg [2:0] state;
    reg pending;
    reg [67:0] input_word,packing_word;
    reg [3:0] first_index;
    reg [79:0] residual80;
    reg [6:0] elapsed;
    wire reduce_ready,reduce_valid,reduce_unsupported;
    wire [67:0] reduced;
    wire [15:0] decisions;
    wire [4:0] unused_reduce_cycles;
    wire unused_reduce_working;
    wire pack_ready,pack_valid,pack_unsupported;
    wire [79:0] packed_residual;
    wire [1:0] unused_pack_tag;
    wire unused_pack_inexact,unused_pack_increased,unused_pack_working;
    wire [6:0] unused_pack_cycles;
    wire seed_ready,seed_valid,seed_unsupported;
    wire [67:0] seed_x,seed_y;
    wire signed [17:0] seed_ex,seed_ey;
    wire [5:0] unused_seed_cycles;
    wire unused_seed_working;
    wire supported=!request_angle[79] && request_angle[63] && request_angle[78:64]>=16367 &&
        request_angle[78:64]<=16382 && request_angle<=80'h3ffec90fdaa22168c234;
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_cordic_reduce reducer(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(state==REDUCE_START),.request_ready(reduce_ready),
        .request_value(input_word),.request_first_index(first_index),.response_valid(reduce_valid),
        .response_ready(state==REDUCE_WAIT && step_enable),.response_value(reduced),.response_decisions(decisions),
        .response_unsupported(reduce_unsupported),.response_cycles(unused_reduce_cycles),.working(unused_reduce_working));
    // The reducer emits a finite integer word. Move its literal LSB above S,
    // then change the anchor by -1. Never reinterpret a literal one as an OR tail.
    palim8087_transcendental_pack residual_packer(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(state==PACK_START),.request_ready(pack_ready),
        .request_magnitude(packing_word),.request_exponent(-18'sd17),.request_sign(1'b0),
        .request_precision(2'd3),.request_rounding(2'd0),.response_valid(pack_valid),
        .response_ready(state==PACK_WAIT && step_enable),.response_data(packed_residual),.response_tag(unused_pack_tag),
        .response_inexact(unused_pack_inexact),.response_magnitude_increased(unused_pack_increased),
        .response_unsupported(pack_unsupported),.response_cycles(unused_pack_cycles),.working(unused_pack_working));
    palim8087_tangent_seed seed(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(state==SEED_START),.request_ready(seed_ready),
        .request_residual(residual80),.response_valid(seed_valid),.response_ready(state==SEED_WAIT && step_enable),
        .response_x(seed_x),.response_y(seed_y),.response_x_exponent(seed_ex),.response_y_exponent(seed_ey),
        .response_unsupported(seed_unsupported),.response_cycles(unused_seed_cycles),.working(unused_seed_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x<=0;response_y<=0;response_x_exponent<=0;response_y_exponent<=0;
                response_decisions<=0;response_cycles<=0;elapsed<=0;response_unsupported<=!supported;
                input_word<={1'b0,request_angle[63:0],3'd0};first_index<=4'(15'd16382-request_angle[78:64]);
                pending<=!supported;if(supported)state<=REDUCE_START;
            end else if(working && step_enable)begin
                elapsed<=elapsed+7'd1;
                case(state)
                    REDUCE_START:if(reduce_ready)state<=REDUCE_WAIT;
                    REDUCE_WAIT:if(reduce_valid)begin
                        if(reduce_unsupported)begin response_unsupported<=1;pending<=1;state<=IDLE;response_cycles<=elapsed+7'd1;end
                        else begin packing_word<=reduced<<1;response_decisions<=decisions;state<=PACK_START;end
                    end
                    PACK_START:if(pack_ready)state<=PACK_WAIT;
                    PACK_WAIT:if(pack_valid)begin
                        if(pack_unsupported)begin response_unsupported<=1;pending<=1;state<=IDLE;response_cycles<=elapsed+7'd1;end
                        else begin residual80<=packed_residual;state<=SEED_START;end
                    end
                    SEED_START:if(seed_ready)state<=SEED_WAIT;
                    SEED_WAIT:if(seed_valid)begin
                        response_x<=seed_x;response_y<=seed_y;response_x_exponent<=seed_ex;response_y_exponent<=seed_ey;
                        response_unsupported<=seed_unsupported;response_cycles<=elapsed+7'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
