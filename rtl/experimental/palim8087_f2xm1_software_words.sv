// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental F2XM1 software profile calibrated against E8087.
`timescale 1ns/1ps
module palim8087_f2xm1_software_words #(parameter bit ENABLE_PC24 = 1'b0, ENABLE_PC53 = 1'b0) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_data,
    input wire request_pc24, request_pc53,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_unsupported,
    output reg [8:0] response_cycles,
    output wire working
);
    localparam [3:0] IDLE = 0, REDUCE_START = 1, REDUCE_WAIT = 2, NORMALIZE = 3,
        PREPARE_MULTIPLY = 4, MULTIPLY_SHORT = 5, MULTIPLY_FULL = 6,
        QUADRATIC_WINDOW = 7, DENOMINATOR = 8, DIVIDE_START = 9, DIVIDE = 10,
        RECONSTRUCT = 11, PACK = 12;
    localparam [66:0] LOG2E = 67'h5c551d94ae0bf85de;
    localparam [66:0] QUADRATIC_COEFFICIENT = 67'h764c0ffa8bdfa6728;

    reg [3:0] state;
    reg pending;
    reg [8:0] elapsed;
    reg [66:0] fraction;
    reg signed [8:0] residual_exponent, result_exponent;
    reg [3:0] first_index, factor;
    reg [15:1] decisions;
    reg [6:0] iteration;
    reg pc24, pc53;
    reg [5:0] quotient_iterations;

    wire zero_input = request_data[78:0] == 0;
    wire [14:0] input_exponent = request_data[78:64];
    wire admissible = zero_input || (!request_data[79] && request_data[63]
        && input_exponent >= 15'd16320 && input_exponent <= 15'd16382
        && (input_exponent != 15'd16382 || request_data[62:0] == 0));

    wire reduction_ready, reduction_valid, reduction_bad, unused_reduction_working;
    wire [67:0] reduced;
    wire [15:0] reduction_decisions;
    wire [4:0] unused_reduction_cycles;
    palim8087_exponential_reduce #(.EXPERIMENTAL_E8087_PROFILE(1)) reduction (
        .clk(clk), .initialize(initialize), .step_enable(step_enable),
        .request_valid(state == REDUCE_START), .request_ready(reduction_ready),
        .request_value({1'b0, fraction}), .request_first_index(first_index),
        .response_valid(reduction_valid), .response_ready(state == REDUCE_WAIT && step_enable),
        .response_value(reduced), .response_decisions(reduction_decisions),
        .response_unsupported(reduction_bad), .response_cycles(unused_reduction_cycles),
        .working(unused_reduction_working)
    );

    // Share the same serial adder for K * short(r) and its product with r.
    // The first product occupies at most 68 of the 135 accumulator bits.
    reg [67:0] multiplicand;
    reg [134:0] product;
    wire [68:0] product_sum = {1'b0, product[134:67]}
        + (product[0] ? {1'b0, multiplicand} : 69'd0);
    wire [134:0] product_next = {product_sum, product[66:1]};

    reg [49:0] quadratic_window;
    reg quadratic_sticky;
    reg [66:0] divisor;
    // The reduced residual is at most log2(1+2^-15), so its exponent
    // is at most -15. Only the upper fifty product bits can affect the
    // quotient window. The lower 85 contribute to its sticky bit.
    wire [6:0] linear_shift = 7'(9'sd1 - residual_exponent);
    wire [5:0] linear_extra = 6'(linear_shift - 7'd16);
    wire [5:0] window_extra = 6'(-residual_exponent - 9'sd15);
    wire [66:0] linear_mask = {67{1'b1}} >> (7'd67 - linear_shift);
    wire [66:0] linear_integer = {16'd0, fraction[66:16] >> linear_extra};
    wire [66:0] linear_tail = fraction & linear_mask;
    wire [66:0] quadratic_integer = {17'd0, quadratic_window >> linear_shift};
    wire [66:0] quadratic_tail = {17'd0, quadratic_window} & linear_mask;
    wire denominator_increment = (quadratic_tail > linear_tail)
        || ((quadratic_tail == linear_tail) && quadratic_sticky);

    reg [66:0] remainder;
    reg [65:0] quotient;
    wire ratio_below_one = fraction < divisor;
    wire [67:0] dividend = ratio_below_one ? {fraction, 1'b0} : {1'b0, fraction};
    wire [67:0] next_dividend = {remainder, 1'b0};
    wire quotient_bit = next_dividend >= {1'b0, divisor};
    wire signed [8:0] normalized_exponent = residual_exponent
        - (ratio_below_one ? 9'sd1 : 9'sd0);
    // PC24 keeps quotient bits at or above 2^(anchor-26). With factors
    // the anchor is -15; otherwise it is the input/residual exponent.
    wire signed [8:0] pc24_fractional_steps = decisions == 0
        ? 9'sd26 - (ratio_below_one ? 9'sd1 : 9'sd0)
        : normalized_exponent + 9'sd41;
    // The PC53 software result retains a different window and scale.
    wire signed [8:0] pc53_fractional_steps = decisions == 0
        ? 9'sd55 - (ratio_below_one ? 9'sd1 : 9'sd0)
        : normalized_exponent + 9'sd70;
    wire signed [8:0] fractional_steps = pc53 ? pc53_fractional_steps : pc24_fractional_steps;
    wire keep_quotient_bit = !(pc24 || pc53) || iteration < {1'b0, quotient_iterations};
    wire [14:0] pc53_unnormal_bias = 15'(16'sd16382 + 16'(residual_exponent));
    wire [63:0] pc53_unnormal_fraction = 64'(quotient >> (ratio_below_one ? 3'd5 : 3'd4));

    // floor67(1+y) has exponent zero. Align both terms to the exponent
    // of the selected factor before retaining the leading 66 bits.
    wire [7:0] factor_shift = 8'(-result_exponent - 9'sd1);
    wire [66:0] factor_operand = {1'b1, 66'(quotient >> factor_shift)};
    // Before an active factor i, the quotient exponent is at most -i,
    // so the left alignment is at most one position.
    wire signed [8:0] alignment = result_exponent + $signed({5'd0, factor}) + 9'sd1;
    wire [67:0] aligned_quotient = alignment[8]
        ? {2'b0, quotient} >> 8'(-alignment)
        : alignment[0] ? {1'b0, quotient, 1'b0} : {2'b0, quotient};
    wire [67:0] reconstructed = aligned_quotient + {1'b0, factor_operand};
    wire unused_reconstructed_lsb = reconstructed[0];
    wire [64:0] rounded = {1'b0, quotient[65:2]} + {64'd0, quotient[1]};
    wire [14:0] result_bias = 15'(16'sd16383 + 16'(result_exponent)
        + (rounded[64] ? 16'sd1 : 16'sd0));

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
                response_data <= zero_input ? request_data : 80'd0;
                response_unsupported <= !admissible;
                pending <= zero_input || !admissible;
                if (admissible && !zero_input) begin
                    fraction <= {request_data[63:0], 3'b0};
                    residual_exponent <= 9'($signed({1'b0, input_exponent}) - 16'sd16383);
                    first_index <= 4'(15'd16382 - input_exponent);
                    decisions <= 0;
                    pc24 <= ENABLE_PC24 && request_pc24;
                    pc53 <= ENABLE_PC53 && request_pc53;
                    state <= input_exponent >= 15'd16368 ? REDUCE_START : PREPARE_MULTIPLY;
                end
            end else if (working && step_enable) begin
                elapsed <= elapsed + 9'd1;
                case (state)
                    REDUCE_START: if (reduction_ready)
                        state <= REDUCE_WAIT;
                    REDUCE_WAIT: if (reduction_valid) begin
                        if (reduction_bad || reduced[0] || reduction_decisions[0]) begin
                            response_unsupported <= 1;
                            response_cycles <= elapsed + 9'd1;
                            pending <= 1;
                            state <= IDLE;
                        end else begin
                            fraction <= reduced[67:1];
                            decisions <= reduction_decisions[15:1];
                            residual_exponent <= -9'sd15;
                            state <= NORMALIZE;
                        end
                    end
                    NORMALIZE: begin
                        if (fraction[66] || fraction == 0)
                            state <= PREPARE_MULTIPLY;
                        else begin
                            fraction <= fraction << 1;
                            residual_exponent <= residual_exponent - 9'sd1;
                        end
                    end
                    PREPARE_MULTIPLY: begin
                        if (fraction == 0 || residual_exponent <= -9'sd66) begin
                            divisor <= LOG2E;
                            state <= DIVIDE_START;
                        end else begin
                            multiplicand <= {34'd0, QUADRATIC_COEFFICIENT[66:33]};
                            product <= {101'd0, fraction[66:33]};
                            iteration <= 0;
                            state <= MULTIPLY_SHORT;
                        end
                    end
                    MULTIPLY_SHORT: begin
                        product <= product_next;
                        iteration <= iteration + 7'd1;
                        if (iteration == 7'd33) begin
                            // The remaining 33 multiplier bits are zero. Read
                            // the completed 68-bit product at its current offset.
                            multiplicand <= product_next[100:33];
                            product <= {68'd0, fraction};
                            iteration <= 0;
                            state <= MULTIPLY_FULL;
                        end
                    end
                    MULTIPLY_FULL: begin
                        product <= product_next;
                        iteration <= iteration + 7'd1;
                        if (iteration == 7'd66)
                            state <= QUADRATIC_WINDOW;
                    end
                    QUADRATIC_WINDOW: begin
                        quadratic_window <= product[134:85] >> window_extra;
                        quadratic_sticky <= (|product[84:0])
                            || (|(product[134:85] << (6'd50 - window_extra)));
                        state <= DENOMINATOR;
                    end
                    DENOMINATOR: begin
                        divisor <= LOG2E - linear_integer + quadratic_integer
                            + {66'd0, denominator_increment};
                        state <= DIVIDE_START;
                    end
                    DIVIDE_START: begin
                        factor <= 4'd15;
                        if (fraction == 0 || ((pc24 || pc53) && fractional_steps < 9'sd0)) begin
                            quotient <= 0;
                            result_exponent <= -9'sd128;
                            state <= decisions == 0 ? PACK : RECONSTRUCT;
                        end else begin
                            remainder <= 67'(dividend - {1'b0, divisor});
                            quotient <= 66'd1;
                            iteration <= 0;
                            result_exponent <= normalized_exponent - (pc53 ? 9'sd3 : 9'sd0);
                            quotient_iterations <= fractional_steps[5:0];
                            state <= DIVIDE;
                        end
                    end
                    DIVIDE: begin
                        remainder <= quotient_bit
                            ? 67'(next_dividend - {1'b0, divisor})
                            : next_dividend[66:0];
                        quotient <= {quotient[64:0], quotient_bit && keep_quotient_bit};
                        iteration <= iteration + 7'd1;
                        if (iteration == 7'd64)
                            state <= decisions == 0 ? PACK : RECONSTRUCT;
                    end
                    RECONSTRUCT: begin
                        if (decisions[(5'd16 - {1'b0, factor})]) begin
                            quotient <= reconstructed[67] ? reconstructed[67:2] : reconstructed[66:1];
                            result_exponent <= -$signed({5'd0, factor})
                                + (reconstructed[67] ? 9'sd1 : 9'sd0);
                        end
                        factor <= factor - 4'd1;
                        if (factor == 4'd2)
                            state <= PACK;
                    end
                    PACK: begin
                        // E8087 saves an unnormal word with a valid tag when
                        // no factor was taken in its PC53 general path.
                        response_data <= pc53 && decisions == 0
                            ? {1'b0, pc53_unnormal_bias, pc53_unnormal_fraction}
                            : quotient == 0 ? 80'd0 : {
                            1'b0, result_bias,
                            rounded[64] ? 64'h8000000000000000 : rounded[63:0]};
                        response_cycles <= elapsed + 9'd1;
                        pending <= 1;
                        state <= IDLE;
                    end
                    default: state <= IDLE;
                endcase
            end
        end
    end
endmodule
