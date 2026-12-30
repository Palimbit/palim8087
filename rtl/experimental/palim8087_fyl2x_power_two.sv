// SPDX-License-Identifier: GPL-3.0-or-later
// Bounded experimental FYL2X/FYL2XP1 profiles for powers of two and signed zeros.
`timescale 1ns/1ps
module palim8087_fyl2x_power_two #(
    parameter bit ENABLE_POWER_TWO = 1'b1,
    parameter bit ENABLE_ZERO_MULTIPLIER = 1'b0
) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_x, request_y,
    input wire request_log_one_plus,
    input wire [1:0] request_precision, request_rounding,
    input wire request_overflow_mask, request_underflow_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg [6:0] response_cycles,
    output wire working
);
    localparam [2:0] IDLE = 0, PRODUCT_START = 1, PRODUCT_WAIT = 2,
        NORMALIZE = 3, PACK = 4;
    localparam [63:0] INTEGER_BIT = 64'h8000000000000000;
    // Largest normal word strictly below 1-sqrt(1/2). Computed by the
    // exact inequality (2^65-significand)^2 > 2^129 at exponent -2.
    localparam [78:0] LOG_ONE_PLUS_LIMIT = 79'h3ffd95f619980c4336f7;
    reg [2:0] state;
    reg pending, sign, overflow_mask, guard_near_power, near_power_decreases;
    reg [1:0] precision, rounding;
    reg [6:0] elapsed;

    wire [14:0] x_bias = request_x[78:64];
    wire [14:0] y_bias = request_y[78:64];
    wire below_one = x_bias < 15'd16383;
    wire [14:0] power = below_one ? 15'd16383 - x_bias : x_bias - 15'd16383;
    wire x_normal = request_x[63] && x_bias != 0 && x_bias != 15'h7fff;
    wire power_two = request_x[63:0] == INTEGER_BIT;
    wire y_normal = request_y[63] && y_bias != 0 && y_bias != 15'h7fff;
    wire zero_multiplier = ENABLE_ZERO_MULTIPLIER && request_y[78:0] == 0
        && (request_log_one_plus ? request_x[78:0] <= LOG_ONE_PLUS_LIMIT : !request_x[79]);
    // For nonpowers, |log2(X)| exceeds this integer bound. If the
    // bound times the lower power-of-two bound for Y overflows, a
    // masked response depends only on sign and rounding direction.
    wire [14:0] log_magnitude_lower = power - {14'd0, below_one};
    wire [3:0] overflow_distance = 4'(15'd32767 - y_bias);
    wire guaranteed_overflow = request_overflow_mask && y_bias >= 15'd32754
        && (log_magnitude_lower >> overflow_distance) != 0;
    // The eight input words beside a power have |log2(X)-k| < 2^-59.
    // At |k| >= 32 the correction is smaller than one full significand unit.
    wire near_upper = &request_x[62:3];
    wire near_lower = request_x[62:4] == 0 && request_x[3:0] <= 4'd8 && !power_two;
    wire [14:0] neighbor_power = below_one ? power - {14'd0, near_upper} :
                                                          power + {14'd0, near_upper};
    wire near_power = request_precision == 2'd2 && (near_lower || near_upper)
        && neighbor_power >= 15'd32 && neighbor_power <= 15'd16383;
    wire check_near_power = near_power && !guaranteed_overflow;
    wire normal_multiplier = ENABLE_POWER_TWO && !request_log_one_plus
        && !request_x[79] && (power_two || guaranteed_overflow || near_power) && y_normal;
    wire zero_argument = ENABLE_ZERO_MULTIPLIER && request_log_one_plus &&
        request_x[78:0] == 0 && (y_normal || request_y[78:0] == 0);
    // |Y*log2(1+X)| is smaller than twice |X*Y| in this range.
    // Require less than half a subnormal unit in RC0 and less than
    // one unit in the other modes, in the selected precision.
    wire [15:0] input_bias_sum = {1'b0, x_bias} + {1'b0, y_bias};
    wire [15:0] nearest_tiny_limit = request_precision == 2'd0 ? 16'd16357 :
        request_precision == 2'd2 ? 16'd16328 : 16'd16317;
    wire [15:0] tiny_limit = nearest_tiny_limit + {15'd0, request_rounding != 0};
    wire tiny_offset = ENABLE_ZERO_MULTIPLIER && request_log_one_plus
        && request_underflow_mask && x_normal && y_normal && input_bias_sum <= tiny_limit;
    wire admitted = request_precision != 2'd1 && (zero_argument || tiny_offset ||
        (x_normal && (zero_multiplier || normal_multiplier)));
    wire zero_sign = request_y[79] ^ (request_log_one_plus ? request_x[79] : below_one);
    wire zero_precision = request_log_one_plus || !power_two || power == 0;
    wire directed_request = request_rounding[1] ^ request_rounding[0];
    wire tiny_round_away = directed_request && request_rounding[0] == zero_sign;
    wire [63:0] tiniest_subnormal = request_precision == 2'd0 ? 64'h0000010000000000 :
        request_precision == 2'd2 ? 64'h0000000000000800 : 64'd1;

    reg [63:0] significand;
    reg [14:0] power_magnitude;
    reg [77:0] product_word;
    reg [15:0] exponent;
    wire product_ready, product_valid, unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire [49:0] unused_product_upper = product[127:78];

    palim8087_transcendental_product multiply (
        .clk(clk), .initialize(initialize), .step_enable(step_enable),
        .request_valid(state == PRODUCT_START), .request_ready(product_ready),
        .request_a(significand), .request_b({49'd0, power_magnitude}),
        .response_valid(product_valid), .response_ready(state == PRODUCT_WAIT && step_enable),
        .response_product(product), .response_cycles(unused_product_cycles),
        .working(unused_product_working)
    );

    // E8087's power-of-two observations require a low tail even when
    // the product of the two exact operands has no discarded bits.
    wire [63:0] rounded;
    wire carry, unused_inexact, unused_increased, unused_round_bad;
    wire directed_rounding = rounding[1] ^ rounding[0];
    wire overflow_infinity = !directed_rounding || rounding[0] == sign;
    wire [10:0] pc53_tail = product_word[24:14];
    wire near_power_stable = rounding == 0 ? (pc53_tail < 11'd960 || pc53_tail > 11'd1088) :
                                              (pc53_tail > 11'd64 && pc53_tail < 11'd1984);
    // At an exact PC53 boundary the correction's sign determines the
    // result. Other inputs inside the guard still require the general log.
    wire exact_boundary = product_word[13:0] == 0 &&
        pc53_tail == (rounding == 0 ? 11'd1024 : 11'd0);
    wire round_from_below = guard_near_power && exact_boundary && near_power_decreases;
    wire use_predecessor = round_from_below && rounding != 0 &&
        (!directed_rounding || rounding[0] != sign);
    wire [52:0] retained = product_word[77:25];
    wire below_binade = use_predecessor && retained == {1'b1, 52'd0};
    wire [52:0] predecessor = below_binade ? {53{1'b1}} : retained - 53'd1;
    wire [63:0] result_significand = round_from_below ?
        {use_predecessor ? predecessor : retained, 11'd0} : rounded;

    wire [15:0] rounded_exponent = below_binade ? exponent - 16'd1 :
        exponent + {15'd0, carry && !round_from_below};
    wire overflow = rounded_exponent >= 16'd32767;
    wire [14:0] wrapped_exponent = rounded_exponent[14:0] - 15'd24576;

    palim8087_round rounder (
        .sign(sign), .significand_grs({product_word[77:12], 1'b1}),
        .precision_control(precision), .rounding_control(rounding),
        .significand(rounded), .carry(carry), .inexact(unused_inexact),
        .magnitude_increased(unused_increased), .unsupported(unused_round_bad)
    );

    assign working = state != IDLE;
    assign request_ready = !initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid = pending && !initialize;

    always @(posedge clk) begin
        if (initialize) begin
            state <= IDLE;
            pending <= 0;
        end else begin
            if (pending && response_ready)
                pending <= 0;
            if (request_valid && request_ready) begin
                elapsed <= 0;
                response_cycles <= 0;
                response_data <= 0;
                response_tag <= 3;
                response_exceptions <= 0;
                response_unsupported <= !admitted;
                pending <= !admitted || zero_argument || zero_multiplier || tiny_offset || power == 0;
                if (admitted && tiny_offset) begin
                    response_data <= {zero_sign, 15'd0, tiny_round_away ? tiniest_subnormal : 64'd0};
                    response_tag <= tiny_round_away ? 2'd2 : 2'd1;
                    response_exceptions <= {1'b1, !directed_request, 4'd0};
                end else if (admitted && (zero_argument || zero_multiplier)) begin
                    response_data <= {zero_sign, 79'd0};
                    response_tag <= 1;
                    response_exceptions <= {zero_precision && !zero_argument, 5'd0};
                end else if (admitted && power == 0) begin
                    response_data <= {request_y[79], 79'd0};
                    response_tag <= 1;
                    response_exceptions <= 6'd32;
                end else if (admitted) begin
                    significand <= request_y[63:0];
                    power_magnitude <= check_near_power ? neighbor_power : power;
                    guard_near_power <= check_near_power;
                    near_power_decreases <= near_upper ^ below_one;
                    sign <= request_y[79] ^ below_one;
                    precision <= request_precision;
                    rounding <= request_rounding;
                    overflow_mask <= request_overflow_mask;
                    exponent <= {1'b0, y_bias} + 16'd14;
                    state <= PRODUCT_START;
                end
            end else if (working && step_enable) begin
                elapsed <= elapsed + 7'd1;
                case (state)
                    PRODUCT_START: if (product_ready)
                        state <= PRODUCT_WAIT;
                    PRODUCT_WAIT: if (product_valid) begin
                        product_word <= product[77:0];
                        state <= NORMALIZE;
                    end
                    NORMALIZE: begin
                        if (product_word[77])
                            state <= PACK;
                        else begin
                            product_word <= product_word << 1;
                            exponent <= exponent - 16'd1;
                        end
                    end
                    PACK: begin
                        if (guard_near_power && ((!near_power_stable && !exact_boundary) ||
                            exponent >= 16'd32767 || overflow)) begin
                            response_unsupported <= 1;
                        end else begin
                            // E8087 sets O for unmasked overflow or masked
                            // nearest/chop. Directed masked results set P alone.
                            response_exceptions <= {1'b1, 1'b0,
                                overflow && (!overflow_mask || !directed_rounding), 3'b000};
                            if (overflow && overflow_mask) begin
                                response_data <= overflow_infinity ?
                                    {sign, 15'h7fff, INTEGER_BIT} :
                                    {sign, 15'h7ffe, 64'hffffffffffffffff};
                                response_tag <= overflow_infinity ? 2'd2 : 2'd0;
                            end else begin
                                response_data <= {sign,
                                    overflow ? wrapped_exponent : rounded_exponent[14:0], result_significand};
                                response_tag <= 0;
                            end
                        end
                        response_cycles <= elapsed + 7'd1;
                        pending <= 1;
                        state <= IDLE;
                    end
                    default: state <= IDLE;
                endcase
            end
        end
    end
endmodule
