// SPDX-License-Identifier: GPL-3.0-or-later
// Data-only software coefficient envelope, NOT native 8087 constants/controls.
// PC3, signed zeros or tiny positive normals biased 2..16318. No flags/ISA.
`timescale 1ns/1ps
module palim8087_f2xm1_tiny_envelope (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_data,
    input wire [1:0] request_precision,request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_unsupported,response_ambiguous,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [1:0] IDLE=0,PRODUCT_START=1,PRODUCT_WAIT=2,PACK=3;
    // Generated from own mathematical floor72(ln2), then shifted to the
    // BELOW-ln2 envelope fitted to software. Not a bound on true ln2.
    localparam [71:0] COEFFICIENT_UPPER=72'hb17217f7d1cf79abc9;
    localparam [71:0] COEFFICIENT_LOWER=COEFFICIENT_UPPER-72'd1;
    reg [1:0] state,rounding;
    reg pending;
    reg [63:0] fraction;
    reg [14:0] saved_exponent;
    reg [7:0] elapsed;
    reg [135:0] low_product,high_product;
    wire product_ready,product_valid,unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    reg [71:0] correction;
    integer bit_index;
    always_comb begin
        correction=0;
        for(bit_index=0;bit_index<8;bit_index=bit_index+1)
            if(COEFFICIENT_LOWER[bit_index])correction=correction+({8'd0,fraction}<<bit_index);
    end
    wire [135:0] combined_low={product,8'd0}+{64'd0,correction};
    wire [135:0] combined_high=combined_low+{72'd0,fraction};
    function automatic [66:0] fields(input [135:0] word_value);
        if(word_value[135])fields={word_value[135:70],word_value[69] || (|word_value[68:0])};
        else fields={word_value[134:69],word_value[68] || (|word_value[67:0])};
    endfunction
    wire [63:0] low_fraction,high_fraction;
    wire low_carry,high_carry;
    wire [5:0] unused_round_properties;
    wire [15:0] low_exponent={1'b0,saved_exponent}-(low_product[135] ? 16'd0 : 16'd1)+{15'd0,low_carry};
    wire [15:0] high_exponent={1'b0,saved_exponent}-(high_product[135] ? 16'd0 : 16'd1)+{15'd0,high_carry};
    wire [1:0] unused_exponent_bits={low_exponent[15],high_exponent[15]};
    wire [79:0] low_packet={1'b0,low_exponent[14:0],low_fraction};
    wire [79:0] high_packet={1'b0,high_exponent[14:0],high_fraction};
    palim8087_round low_round(
        .sign(1'b0),.significand_grs(fields(low_product)),.precision_control(2'd3),.rounding_control(rounding),
        .significand(low_fraction),.carry(low_carry),.inexact(unused_round_properties[0]),
        .magnitude_increased(unused_round_properties[1]),.unsupported(unused_round_properties[2]));
    palim8087_round high_round(
        .sign(1'b0),.significand_grs(fields(high_product)),.precision_control(2'd3),.rounding_control(rounding),
        .significand(high_fraction),.carry(high_carry),.inexact(unused_round_properties[3]),
        .magnitude_increased(unused_round_properties[4]),.unsupported(unused_round_properties[5]));
    palim8087_transcendental_product multiply(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==PRODUCT_START),.request_ready(product_ready),
        .request_a(fraction),.request_b(COEFFICIENT_UPPER[71:8]),
        .response_valid(product_valid),.response_ready(state==PRODUCT_WAIT && step_enable),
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
                if(request_precision!=3)begin response_unsupported<=1;pending<=1;end
                else if(request_data[78:0]==0)begin response_data<=request_data;pending<=1;end
                else if(request_data[79] || !request_data[63] || request_data[78:64]<2 || request_data[78:64]>16318)begin
                    response_unsupported<=1;pending<=1;
                end else begin
                    fraction<=request_data[63:0];saved_exponent<=request_data[78:64];rounding<=request_rounding;
                    state<=PRODUCT_START;pending<=0;
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    PRODUCT_START:if(product_ready)state<=PRODUCT_WAIT;
                    PRODUCT_WAIT:if(product_valid)begin low_product<=combined_low;high_product<=combined_high;state<=PACK;end
                    PACK:begin
                        response_data<=low_packet==high_packet ? low_packet : 80'd0;
                        response_unsupported<=low_packet!=high_packet;
                        response_ambiguous<=low_packet!=high_packet;
                        response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
