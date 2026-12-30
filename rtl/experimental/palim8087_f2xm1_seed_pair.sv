// SPDX-License-Identifier: GPL-3.0-or-later
// Own reciprocal N/D bundle; controls remain a rejected numerical hypothesis.
`timescale 1ns/1ps
module palim8087_f2xm1_seed_pair #(
    parameter EXPERIMENTAL_QUADRATIC32=0,
    parameter EXPERIMENTAL_SHORT_MULTIPLY34=0
) (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    input wire [15:0] request_decisions,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [68:0] response_numerator,
    output reg [66:0] response_denominator_lower,response_denominator_upper,
    output reg [15:0] response_decisions,
    output reg response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [3:0] IDLE=0,TRANSFER_START=1,TRANSFER_WAIT=2,SQUARE_START=3,SQUARE_WAIT=4,
        HIGH_START=5,HIGH_WAIT=6,LOW_START=7,LOW_WAIT=8,DENOMINATORS=9;
    localparam [66:0] A_WORD=67'h5c551d94ae0bf85de;
    localparam [66:0] B_LOWER=67'h764c0ffa8bdfa6728;
    reg [3:0] state;
    reg pending;
    reg [67:0] value;
    reg [63:0] fraction;
    reg [14:0] exponent;
    reg [7:0] elapsed;
    wire transfer_ready,transfer_valid,transfer_bad,unused_transfer_working;
    wire [79:0] transferred;
    wire [68:0] transferred_numerator;
    wire [6:0] unused_transfer_cycles;
    palim8087_f2xm1_residual_transfer transfer_unit(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==TRANSFER_START),.request_ready(transfer_ready),.request_value(value),
        .response_valid(transfer_valid),.response_ready(state==TRANSFER_WAIT && step_enable),
        .response_data(transferred),.response_numerator(transferred_numerator),
        .response_unsupported(transfer_bad),.response_cycles(unused_transfer_cycles),.working(unused_transfer_working));
    reg [127:0] square,high_product;
    reg [194:0] low_product,high_endpoint;
    wire product_ready,product_valid,unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire [63:0] square_operand=EXPERIMENTAL_SHORT_MULTIPLY34 ? {fraction[63:30],30'd0} : fraction;
    wire [66:0] coefficient=EXPERIMENTAL_SHORT_MULTIPLY34 ? (B_LOWER>>33)<<33 : B_LOWER;
    wire [63:0] multiply_a=state==SQUARE_START ? square_operand : state==HIGH_START ? square[127:64] : square[63:0];
    wire [63:0] multiply_b=state==SQUARE_START ? fraction : coefficient[66:3];
    wire multiply_start=state==SQUARE_START || state==HIGH_START || state==LOW_START;
    wire multiply_wait=state==SQUARE_WAIT || state==HIGH_WAIT || state==LOW_WAIT;
    // B_LOWER[2:0] is zero; upper endpoint differs by one complete square.
    wire [2:0] unused_constant_low=coefficient[2:0];
    wire [194:0] combined={high_product,67'd0}+{64'd0,product,3'd0};
    palim8087_transcendental_product multiply(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(multiply_start),.request_ready(product_ready),.request_a(multiply_a),.request_b(multiply_b),
        .response_valid(product_valid),.response_ready(multiply_wait && step_enable),
        .response_product(product),.response_cycles(unused_product_cycles),.working(unused_product_working));
    wire [15:0] distance_full=16'd16381-{1'b0,exponent};
    wire [15:0] comparison_full=16'd16516-{1'b0,exponent};
    wire [15:0] square_shift_full=16'd32897-({1'b0,exponent}<<1);
    wire [24:0] unused_shifts={distance_full[15:6],comparison_full[15:8],square_shift_full[15:9]};
    function automatic [194:0] quadratic_word(input [194:0] p);
        integer i,highest,drop;
        begin
            highest=0;
            for(i=0;i<195;i=i+1)if(p[i])highest=i;
            drop=highest>31 ? highest-31 : 0;
            quadratic_word=EXPERIMENTAL_QUADRATIC32 && !EXPERIMENTAL_SHORT_MULTIPLY34 ? (p>>drop)<<drop : p;
        end
    endfunction
    function automatic [66:0] denominator_word(input [194:0] p,input [63:0] sig,
        input [5:0] d,input [7:0] k,input [8:0] s);
        reg [63:0] mask,whole,tail,quadratic_whole,quadratic_top;
        reg sticky,borrow;
        begin
            mask=64'hffffffffffffffff>>(7'd64-{1'b0,d});
            whole=sig>>d;tail=sig&mask;
            quadratic_whole=64'(p>>s);quadratic_top=64'(p>>k)&mask;
            sticky=|(p&((195'd1<<k)-195'd1));
            borrow=tail<quadratic_top || (tail==quadratic_top && sticky);
            denominator_word=A_WORD-{3'd0,whole}+{3'd0,quadratic_whole}+{66'd0,borrow};
        end
    endfunction
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                value<=request_value;response_decisions<=request_decisions;
                response_data<=0;response_numerator<=0;response_denominator_lower<=0;response_denominator_upper<=0;
                response_unsupported<=0;response_cycles<=0;elapsed<=0;state<=TRANSFER_START;pending<=0;
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    TRANSFER_START:if(transfer_ready)state<=TRANSFER_WAIT;
                    TRANSFER_WAIT:if(transfer_valid)begin
                        response_data<=transferred;response_numerator<=transferred_numerator;
                        if(transfer_bad || transferred==0 || transferred[78:64]<=16317)begin
                            response_unsupported<=transfer_bad;
                            response_denominator_lower<=transfer_bad ? 67'd0 : A_WORD;
                            response_denominator_upper<=transfer_bad ? 67'd0 : A_WORD;
                            response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                        end else begin fraction<=transferred[63:0];exponent<=transferred[78:64];state<=SQUARE_START;end
                    end
                    SQUARE_START:if(product_ready)state<=SQUARE_WAIT;
                    SQUARE_WAIT:if(product_valid)begin square<=product;state<=HIGH_START;end
                    HIGH_START:if(product_ready)state<=HIGH_WAIT;
                    HIGH_WAIT:if(product_valid)begin high_product<=product;state<=LOW_START;end
                    LOW_START:if(product_ready)state<=LOW_WAIT;
                    LOW_WAIT:if(product_valid)begin
                        low_product<=combined;
                        high_endpoint<=EXPERIMENTAL_SHORT_MULTIPLY34 ? combined : combined+{67'd0,square};
                        state<=DENOMINATORS;
                    end
                    DENOMINATORS:begin
                        response_denominator_lower<=denominator_word(quadratic_word(low_product),fraction,distance_full[5:0],comparison_full[7:0],square_shift_full[8:0]);
                        response_denominator_upper<=denominator_word(quadratic_word(high_endpoint),fraction,distance_full[5:0],comparison_full[7:0],square_shift_full[8:0]);
                        response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
