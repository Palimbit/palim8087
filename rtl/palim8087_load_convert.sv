// SPDX-License-Identifier: GPL-3.0-or-later
// Exact signed integer and finite short/long-real -> temporary-real conversion.
// Internal enabled-edge latency is not an original 8087 instruction schedule.
`timescale 1ns/1ps
module palim8087_load_convert (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [2:0] request_format,
    input wire [79:0] request_data,
    output wire response_valid,
    input wire response_ready,
    output wire [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output reg working
);
    reg result_sign;
    reg [14:0] exponent;
    reg [63:0] significand;
    reg pending;
    reg negating,negate_carry;
    reg [1:0] negate_limb;
    reg [6:0] elapsed;
    reg bcd_working;
    reg [71:0] bcd_digits;
    reg [4:0] bcd_position;
    wire [63:0] bcd_sum=(significand<<3)+(significand<<1)+{60'd0,bcd_digits[71:68]};
    reg [63:0] integer_value;
    wire [63:0] integer16={{48{request_data[15]}},request_data[15:0]};
    wire [63:0] integer32={{32{request_data[31]}},request_data[31:0]};
    wire [16:0] negate_sum={1'b0,~significand[15:0]}+{16'd0,negate_carry};
    wire [7:0] short_exponent=request_data[30:23];
    wire [22:0] short_fraction=request_data[22:0];
    wire [10:0] long_exponent=request_data[62:52];
    wire [51:0] long_fraction=request_data[51:0];
    assign request_ready=step_enable && !initialize && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign response_data={result_sign,exponent,significand};
    always_comb begin
        case(request_format)
            3'd0: integer_value=integer16;
            3'd1: integer_value=integer32;
            default: integer_value=request_data[63:0];
        endcase
    end
    always @(posedge clk) begin
        if(initialize) begin
            working<=0;
            pending<=0;
            elapsed<=0;
            negating<=0;
            bcd_working<=0;
        end else begin
            // Responses may drain while step_enable blocks new work.
            if(pending && response_ready) pending<=0;
            if(request_valid && request_ready) begin
                working<=0;
                pending<=0;
                elapsed<=0;
                negating<=0;
                bcd_working<=0;
                response_cycles<=0;
                response_tag<=2'b00;
                response_exceptions<=0;
                response_unsupported<=0;
                result_sign<=0;exponent<=0;significand<=0;
                case(request_format)
                    3'd0,3'd1,3'd2: begin
                        if(integer_value==0) begin
                            response_tag<=2'b01;pending<=1;
                        end else begin
                            result_sign<=integer_value[63];
                            exponent<=15'd16446; // bias + 63; shift towards bit 63
                            significand<=integer_value;
                            if(request_format==0) begin
                                exponent<=15'd16398;significand<={integer_value[15:0],48'd0};
                            end else if(request_format==1) begin
                                exponent<=15'd16414;significand<={integer_value[31:0],32'd0};
                            end
                            if(integer_value[63]) begin negating<=1;negate_limb<=0;negate_carry<=1;end
                            working<=1;
                        end
                    end
                    3'd3: begin
                        pending<=1;
                        if(short_exponent==8'hff) begin
                            result_sign<=request_data[31];exponent<=15'h7fff;
                            significand<={1'b1,short_fraction,40'd0};response_tag<=2;
                            if(short_fraction!=0)response_exceptions<=1;
                        end else begin
                            result_sign<=request_data[31];
                            if(short_exponent==0 && short_fraction==0) response_tag<=2'b01;
                            else begin
                                exponent<=short_exponent==0 ? 15'd16257 : 15'd16256+{7'd0,short_exponent};
                                significand<={short_exponent!=0,short_fraction,40'd0};
                                if(short_exponent==0) response_exceptions<=6'b000010;
                            end
                        end
                    end
                    3'd4: begin
                        pending<=1;
                        if(long_exponent==11'h7ff) begin
                            result_sign<=request_data[63];exponent<=15'h7fff;
                            significand<={1'b1,long_fraction,11'd0};response_tag<=2;
                            if(long_fraction!=0)response_exceptions<=1;
                        end else begin
                            result_sign<=request_data[63];
                            if(long_exponent==0 && long_fraction==0) response_tag<=2'b01;
                            else begin
                                exponent<=long_exponent==0 ? 15'd15361 : 15'd15360+{4'd0,long_exponent};
                                significand<={long_exponent!=0,long_fraction,11'd0};
                                if(long_exponent==0) response_exceptions<=6'b000010;
                            end
                        end
                    end
                    3'd5:begin
                        pending<=1;result_sign<=request_data[79];exponent<=request_data[78:64];
                        significand<=request_data[63:0];
                        if(request_data[78:0]==0)response_tag<=1;
                        else if(request_data[78:64]==0 || request_data[78:64]==15'h7fff)response_tag<=2;
                        if(request_data[78:64]==15'h7fff && request_data[63:0]!=64'h8000000000000000)response_exceptions<=1;
                    end
                    3'd6:begin
                        // All 18 valid decimal digits fit exactly in 60 bits.
                        // The seven unused bits in the sign byte are ignored.
                        result_sign<=request_data[79];bcd_digits<=request_data[71:0];
                        bcd_position<=0;bcd_working<=1;working<=1;exponent<=15'd16446;
                    end
                    default: begin
                        pending<=1;response_unsupported<=1;response_tag<=2'b11;
                    end
                endcase
            end else if(working && step_enable) begin
                elapsed<=elapsed+7'd1;
                if(bcd_working)begin
                    if(bcd_digits[71:68]>9)begin
                        // Intel defines A-F digit inputs as undefined. Report
                        // an explicit coverage boundary, not a fabricated I.
                        bcd_working<=0;working<=0;pending<=1;response_unsupported<=1;response_tag<=3;
                        result_sign<=0;exponent<=0;significand<=0;response_cycles<=elapsed+7'd1;
                    end else begin
                        significand<=bcd_sum;bcd_digits<=bcd_digits<<4;
                        if(bcd_position==17)begin
                            bcd_working<=0;
                            if(bcd_sum==0)begin
                                working<=0;pending<=1;response_tag<=1;exponent<=0;response_cycles<=elapsed+7'd1;
                            end
                        end else bcd_position<=bcd_position+5'd1;
                    end
                end else if(negating) begin
                    // Four least-significant-first 16-bit steps compute the
                    // exact magnitude modulo 2^64, including -2^63.
                    significand<={negate_sum[15:0],significand[63:16]};
                    negate_carry<=negate_sum[16];
                    if(negate_limb==3)negating<=0;
                    else negate_limb<=negate_limb+2'd1;
                end else if(significand[63]) begin
                    working<=0;pending<=1;response_cycles<=elapsed+7'd1;
                end else begin
                    significand<={significand[62:0],1'b0};
                    exponent<=exponent-15'd1;
                end
            end
        end
    end
endmodule
