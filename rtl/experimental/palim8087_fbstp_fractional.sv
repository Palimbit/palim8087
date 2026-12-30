// SPDX-License-Identifier: GPL-3.0-or-later
// FBSTP as measured on an Intel D8087-2: add 1/2 whatever RC says, divide
// by 10^18 and read the digits back. Input is a canonical normal with
// magnitude in [0.5, 2^60); the parent handles other operand classes.
`timescale 1ns/1ps
module palim8087_fbstp_fractional (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [63:0] request_significand,
    input wire [5:0] request_integer_bits,
    input wire request_sign, request_invalid_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_invalid, response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    localparam [2:0] IDLE=0, ALIGN=1, BIAS=2, DIVIDE=3, DIGITS=4;
    localparam [59:0] DECIMAL_MODULUS=60'd1000000000000000000;

    reg [2:0] state;
    reg pending, sign, invalid_mask;
    reg [5:0] integer_bits;
    reg [63:0] fraction_bits;
    reg [59:0] remainder;
    reg [78:0] quotient;
    reg [67:0] digits;
    reg [6:0] iteration, elapsed;

    // Add exactly 1/2 in Q64. The high fractional bit is also the carry.
    wire [59:0] biased_integer=remainder+{59'd0,fraction_bits[63]};
    wire [60:0] dividend={remainder,fraction_bits[63]};
    wire divide_bit=dividend>={1'b0,DECIMAL_MODULUS};
    wire [59:0] remainder_after=60'(dividend-{1'b0,DECIMAL_MODULUS});
    wire [78:0] quotient_next={quotient[77:0],divide_bit};

    // The first multiply by ten is (q + floor(q/4))*8. The next
    // fraction has three trailing zeros, so later steps multiply exactly.
    wire [79:0] decimal_sum={1'b0,quotient}+{3'b0,quotient[78:2]};
    wire [71:0] next_digits={digits,decimal_sum[79:76]};

    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;

    always @(posedge clk) begin
        if(initialize)begin
            state<=IDLE;
            pending<=0;
        end else begin
            if(pending && response_ready)
                pending<=0;
            if(request_valid && request_ready)begin
                sign<=request_sign;
                invalid_mask<=request_invalid_mask;
                fraction_bits<=request_significand;
                integer_bits<=request_integer_bits;
                remainder<=0;
                response_data<=0;
                response_invalid<=0;
                response_unsupported<=0;
                response_cycles<=0;
                elapsed<=0;
                pending<=0;
                state<=ALIGN;
            end else if(working && step_enable)begin
                // Up to 159 edges: the count stops at 127.
                if(elapsed!=7'h7f)elapsed<=elapsed+7'd1;
                case(state)
                    // One integer bit moves into the remainder per step.
                    ALIGN: if(integer_bits==0)
                        state<=BIAS;
                    else begin
                        remainder<={remainder[58:0],fraction_bits[63]};
                        fraction_bits<={fraction_bits[62:0],1'b0};
                        integer_bits<=integer_bits-6'd1;
                    end
                    BIAS: begin
                        if(biased_integer>=DECIMAL_MODULUS)begin
                            response_invalid<=1;
                            response_data<=invalid_mask ? 80'hffff0000000000000000 : 80'd0;
                            response_cycles<=elapsed==7'h7f ? elapsed : elapsed+7'd1;
                            pending<=1;
                            state<=IDLE;
                        end else begin
                            remainder<=biased_integer;
                            fraction_bits<={~fraction_bits[63],fraction_bits[62:0]};
                            quotient<=0;
                            iteration<=0;
                            state<=DIVIDE;
                        end
                    end
                    DIVIDE: begin
                        remainder<=divide_bit ? remainder_after : dividend[59:0];
                        fraction_bits<={fraction_bits[62:0],1'b0};
                        quotient<=quotient_next;
                        // The chip keeps the truncated quotient even when
                        // the discarded residue is nearly a whole unit.
                        if(iteration==7'd78)begin
                            digits<=0;
                            iteration<=0;
                            state<=DIGITS;
                        end else
                            iteration<=iteration+7'd1;
                    end
                    DIGITS: begin
                        digits<=next_digits[67:0];
                        quotient<={decimal_sum[75:0],3'b000};
                        if(iteration==7'd17)begin
                            response_data<={sign,7'd0,next_digits};
                            response_cycles<=elapsed==7'h7f ? elapsed : elapsed+7'd1;
                            pending<=1;
                            state<=IDLE;
                        end else
                            iteration<=iteration+7'd1;
                    end
                    default: state<=IDLE;
                endcase
            end
        end
    end
endmodule
