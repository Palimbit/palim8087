// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental PC3 software seed, NOT qualified native constants/controls.
`timescale 1ns/1ps
module palim8087_f2xm1_reciprocal_seed (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_data,
    input wire [1:0] request_precision,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_unsupported,response_ambiguous,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [3:0] IDLE=0,SQUARE_START=1,SQUARE_WAIT=2,HIGH_START=3,HIGH_WAIT=4,
        LOW_START=5,LOW_WAIT=6,DENOMINATORS=7,DIVIDE=8,PACK=9;
    // Own certified nearest67(log2(e)) and floor67(ln(2)/3), not ROM intake.
    localparam [66:0] A_WORD=67'h5c551d94ae0bf85de;
    localparam [66:0] B_LOWER=67'h764c0ffa8bdfa6728;
    reg [3:0] state;
    reg pending;
    reg [63:0] fraction;
    reg [14:0] exponent;
    reg [7:0] elapsed;
    reg [127:0] square,high_product;
    reg [194:0] low_product,high_endpoint;
    wire product_ready,product_valid,unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire [63:0] multiply_a=state==SQUARE_START ? fraction : state==HIGH_START ? square[127:64] : square[63:0];
    wire [63:0] multiply_b=state==SQUARE_START ? fraction : B_LOWER[66:3];
    wire multiply_start=state==SQUARE_START || state==HIGH_START || state==LOW_START;
    wire multiply_wait=state==SQUARE_WAIT || state==HIGH_WAIT || state==LOW_WAIT;
    reg [130:0] correction;
    integer bit_index;
    always_comb begin
        correction=0;
        for(bit_index=0;bit_index<3;bit_index=bit_index+1)
            if(B_LOWER[bit_index])correction=correction+({3'd0,square}<<bit_index);
    end
    wire [194:0] combined={high_product,67'd0}+{64'd0,product,3'd0}+{64'd0,correction};
    wire [15:0] distance_full=16'd16381-{1'b0,exponent};
    wire [15:0] comparison_full=16'd16516-{1'b0,exponent};
    wire [15:0] square_shift_full=16'd32897-({1'b0,exponent}<<1);
    wire [5:0] distance=distance_full[5:0];
    wire [7:0] comparison_shift=comparison_full[7:0];
    wire [8:0] square_shift=square_shift_full[8:0];
    wire [24:0] unused_shift_bits={distance_full[15:6],comparison_full[15:8],square_shift_full[15:9]};
    function automatic [66:0] denominator_word(input [194:0] value,input [63:0] sig,
        input [5:0] d,input [7:0] k,input [8:0] s);
        reg [63:0] mask,whole,tail,quadratic_whole,quadratic_top;
        reg sticky,borrow;
        begin
            mask=64'hffffffffffffffff>>(7'd64-{1'b0,d});
            whole=sig>>d;tail=sig&mask;
            quadratic_whole=64'(value>>s);quadratic_top=64'(value>>k)&mask;
            sticky=|(value&((195'd1<<k)-195'd1));
            borrow=tail<quadratic_top || (tail==quadratic_top && sticky);
            denominator_word=A_WORD-{3'd0,whole}+{3'd0,quadratic_whole}+{66'd0,borrow};
        end
    endfunction
    wire [66:0] first_denominator=denominator_word(low_product,fraction,distance,comparison_shift,square_shift);
    wire [66:0] second_denominator=denominator_word(high_endpoint,fraction,distance,comparison_shift,square_shift);
    wire first_below={fraction,3'd0}<first_denominator;
    wire second_below={fraction,3'd0}<second_denominator;
    wire [67:0] first_initial=first_below ? {fraction,4'd0} : {1'b0,fraction,3'd0};
    wire [67:0] second_initial=second_below ? {fraction,4'd0} : {1'b0,fraction,3'd0};
    reg [66:0] denominator_a,denominator_b,remainder_a,remainder_b;
    reg [65:0] quotient_a,quotient_b;
    reg below_a,below_b;
    reg [6:0] iteration;
    wire [67:0] shifted_a={remainder_a,1'b0},shifted_b={remainder_b,1'b0};
    wire take_a=shifted_a>={1'b0,denominator_a},take_b=shifted_b>={1'b0,denominator_b};
    wire [63:0] rounded_a,rounded_b;
    wire carry_a,carry_b;
    wire [5:0] unused_round_properties;
    wire [15:0] result_exponent_a={1'b0,exponent}-{15'd0,below_a}+{15'd0,carry_a};
    wire [15:0] result_exponent_b={1'b0,exponent}-{15'd0,below_b}+{15'd0,carry_b};
    wire [1:0] unused_exponent_bits={result_exponent_a[15],result_exponent_b[15]};
    wire [79:0] packet_a={1'b0,result_exponent_a[14:0],rounded_a};
    wire [79:0] packet_b={1'b0,result_exponent_b[14:0],rounded_b};
    palim8087_round round_a(
        .sign(1'b0),.significand_grs({quotient_a,|remainder_a}),.precision_control(2'd3),.rounding_control(2'd0),
        .significand(rounded_a),.carry(carry_a),.inexact(unused_round_properties[0]),
        .magnitude_increased(unused_round_properties[1]),.unsupported(unused_round_properties[2]));
    palim8087_round round_b(
        .sign(1'b0),.significand_grs({quotient_b,|remainder_b}),.precision_control(2'd3),.rounding_control(2'd0),
        .significand(rounded_b),.carry(carry_b),.inexact(unused_round_properties[3]),
        .magnitude_increased(unused_round_properties[4]),.unsupported(unused_round_properties[5]));
    palim8087_transcendental_product multiply(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(multiply_start),.request_ready(product_ready),.request_a(multiply_a),.request_b(multiply_b),
        .response_valid(product_valid),.response_ready(multiply_wait && step_enable),
        .response_product(product),.response_cycles(unused_product_cycles),.working(unused_product_working));
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_data<=0;response_unsupported<=0;response_ambiguous<=0;response_cycles<=0;elapsed<=0;
                if(request_precision!=3 || request_data[79] || !request_data[63] || request_data[78:64]<16320 || request_data[78:64]>16366)begin
                    response_unsupported<=1;pending<=1;
                end else begin
                    fraction<=request_data[63:0];exponent<=request_data[78:64];state<=SQUARE_START;pending<=0;
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    SQUARE_START:if(product_ready)state<=SQUARE_WAIT;
                    SQUARE_WAIT:if(product_valid)begin square<=product;state<=HIGH_START;end
                    HIGH_START:if(product_ready)state<=HIGH_WAIT;
                    HIGH_WAIT:if(product_valid)begin high_product<=product;state<=LOW_START;end
                    LOW_START:if(product_ready)state<=LOW_WAIT;
                    LOW_WAIT:if(product_valid)begin low_product<=combined;high_endpoint<=combined+{67'd0,square};state<=DENOMINATORS;end
                    DENOMINATORS:begin
                        denominator_a<=first_denominator;denominator_b<=second_denominator;
                        remainder_a<=67'(first_initial-{1'b0,first_denominator});remainder_b<=67'(second_initial-{1'b0,second_denominator});
                        below_a<=first_below;below_b<=second_below;quotient_a<=1;quotient_b<=1;iteration<=0;state<=DIVIDE;
                    end
                    DIVIDE:begin
                        remainder_a<=take_a ? 67'(shifted_a-{1'b0,denominator_a}) : shifted_a[66:0];
                        remainder_b<=take_b ? 67'(shifted_b-{1'b0,denominator_b}) : shifted_b[66:0];
                        quotient_a<={quotient_a[64:0],take_a};quotient_b<={quotient_b[64:0],take_b};
                        iteration<=iteration+7'd1;if(iteration==64)state<=PACK;
                    end
                    PACK:begin
                        response_data<=packet_a==packet_b ? packet_a : 80'd0;
                        response_unsupported<=packet_a!=packet_b;response_ambiguous<=packet_a!=packet_b;
                        response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
