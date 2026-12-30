// SPDX-License-Identifier: GPL-3.0-or-later
// Opt-in E8087 1.3 logarithms with normalized FYL2X and tiny FYL2XP1 products.
`timescale 1ns/1ps
module palim8087_log_pc53 #(
    parameter [3:0] ENABLED_PRECISIONS = 4'b0100,
    parameter bit ENABLE_TINY_FULL = 1'b0,
    parameter bit ENABLE_FACTORS = 1'b0
) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_x, request_y,
    input wire request_one_plus, request_underflow_mask, request_overflow_mask,
    input wire [1:0] request_precision, request_rounding,
    output wire supported,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg response_underflow, response_overflow, response_magnitude_increased
);
    localparam [4:0] IDLE=0, RECIP_INIT=1, DIVIDE=2, RECIP_VALUE=3,
        SQUARE_START=4, SQUARE_WAIT=5, NUMERATOR=6, DIVISOR=7, LOG_INIT=8,
        SCALE_START=9, SCALE_WAIT=10, PRODUCT_START=11, PRODUCT_WAIT=12, ROUND=13, DENORMALIZE=14, PACK_TINY=15,
        FACTOR_INIT=16, REDUCE=17, REBUILD=18, INTEGER_PREPARE=19, INTEGER_ALIGN=20, INTEGER_SUM=21, PACK_OVERFLOW=22;
    localparam [63:0] SCALE = 64'h8a7fac5f0511f48d;

    wire [14:0] x_bias=request_x[78:64], y_bias=request_y[78:64];
    wire below_one=x_bias==15'd16382;
    localparam bit FACTORS=ENABLE_FACTORS && ENABLE_TINY_FULL;
    localparam integer D=FACTORS ? 63 : 49;
    // The grids below and above 1 differ by one bit. The square-root
    // cutoffs are tested on the original significand, before subtraction.
    localparam [63:0] SQRT2_FLOOR=64'hb504f333f9de6484;
    localparam [63:0] LOG1P_LIMIT=64'h95f619980c4336f7;
    wire [D-1:0] difference=below_one ? {D{1'b0}}-request_x[D-1:0] : {1'b0,request_x[D-2:0]};
    wire below_window=FACTORS ? request_x[63:0]>SQRT2_FLOOR : (&request_x[63:D]);
    // The last word below sqrt(2) already needs the other reduction.
    wire above_window=FACTORS ? request_x[63:0]<SQRT2_FLOOR : request_x[62:D-1]==0;
    wire neighbor_nonzero=FACTORS ? below_one || request_x[62:0]!=0 : difference!=0;
    wire log_near_one=!request_x[79] && neighbor_nonzero &&
        ((below_one && below_window) || (x_bias==15'd16383 && above_window));

    function automatic [5:0] leading_zeros(input [63:0] value);
        reg z32,z16,z8,z4,z2;
        reg [31:0] p32;
        reg [15:0] p16;
        reg [7:0] p8;
        reg [3:0] p4;
        reg [1:0] p2;
        begin
            z32=value[63:32]==0;
            p32=z32 ? value[31:0] : value[63:32];
            z16=p32[31:16]==0;
            p16=z16 ? p32[15:0] : p32[31:16];
            z8=p16[15:8]==0;
            p8=z8 ? p16[7:0] : p16[15:8];
            z4=p8[7:4]==0;
            p4=z4 ? p8[3:0] : p8[7:4];
            z2=p4[3:2]==0;
            p2=z2 ? p4[1:0] : p4[3:2];
            leading_zeros=p2==0 ? 6'd63 : {z32,z16,z8,z4,z2,~p2[1]};
        end
    endfunction
    wire fold_x=request_x[63:0]>=SQRT2_FLOOR;
    wire signed [15:0] exp_integer=$signed({1'b0,x_bias})-16'sd16383+$signed({15'd0,fold_x});
    wire integer_negative=exp_integer[15];
    wire [14:0] integer_abs=integer_negative ? 15'(-exp_integer) : exp_integer[14:0];
    wire general_candidate=FACTORS && !request_one_plus && !request_x[79] &&
        x_bias!=0 && x_bias!=15'h7fff && request_x[62:0]!=0;
    wire general_log=general_candidate;
    wire normalized_below=general_log ? fold_x : below_one;
    wire [D-1:0] normalized_difference=normalized_below ?
        {D{1'b0}}-request_x[D-1:0] : {1'b0,request_x[D-2:0]};
    wire [5:0] difference_leading=leading_zeros({{(64-D){1'b0}},normalized_difference});
    wire signed [16:0] x_exponent=request_one_plus ?
        $signed({2'b00,x_bias})-17'sd16383 :
        -$signed({11'd0,difference_leading})-$signed({16'd0,normalized_below});
    wire signed [16:0] product_exponent=$signed({2'b00,y_bias})+x_exponent;
    wire negative=request_one_plus ? request_x[79] : normalized_below;
    wire y_normal=request_y[63] && y_bias!=0 && y_bias!=15'h7fff;
    // An exponent below -78 has no surviving aligned square or divisor
    // correction. The positive reciprocal still sees a jammed denominator.
    // Only FYL2XP1 reaches this range with canonical normal inputs.
    wire tiny_full=ENABLE_TINY_FULL && request_one_plus && x_exponent>=-17'sd16382 && x_exponent<-17'sd78;
    wire use_factors=FACTORS && x_exponent>=-17'sd15 && x_exponent<=-17'sd2 &&
        (!request_one_plus || x_exponent<-17'sd2 || request_x[63:0]<=LOG1P_LIMIT);
    // For normalized FYL2X the representable offset always fits one
    // of the existing seed ranges. Keep its long alignment calculation
    // out of the acceptance mux in the numeric sequencer.
    wire factored_p1=x_bias!=0 && (x_bias<=15'd16380 ||
        (x_bias==15'd16381 && request_x[63:0]<=LOG1P_LIMIT));
    wire normalized_admission=FACTORS && (request_one_plus ? factored_p1 : general_candidate);
    wire original_admission=!FACTORS && (request_one_plus || log_near_one) &&
        (use_factors || tiny_full || (x_exponent>=-17'sd78 && x_exponent<=-17'sd16 &&
                       (ENABLE_TINY_FULL || product_exponent>=17'sd2) && product_exponent<=17'sd32763));
    assign supported=request_precision!=2'd1 && ENABLED_PRECISIONS[request_precision] &&
        y_normal && request_x[63] && (normalized_admission || original_admission);

    reg [4:0] state;
    reg factoring, add_integer, subtract_fraction;
    reg [14:0] integer_word, saved_y_bias;
    reg [3:0] integer_power;
    reg [66:0] integer_aligned;
    wire [5:0] integer_lz=leading_zeros({49'd0,integer_word});
    reg [3:0] factor_index, first_factor;
    reg [15:2] factors;
    reg [67:0] residue;
    // At k the binary point is 67+k. Subtracting the unit step
    // removes bit 67. Only the first crossing can keep the extra bit.
    wire [67:0] reduced=residue+(residue >> factor_index);
    wire accept_factor=reduced[67];
    wire keep_extra=first_factor==0 && !residue[67] && factor_index!=15;
    wire [66:0] next_residue=accept_factor ?
        {reduced[66:1],reduced[0] && keep_extra} : residue[66:0];

    // Generated by verification/log_factor_fixed.py from the rational
    // F2XM1 table and its measured E8087 corrections, not a chip ROM.
    function automatic [66:0] log_term(input [3:0] k);
        case(k)
            4'd2:log_term=67'h5269e12f346e2bf93;
            4'd3:log_term=67'h570068e7ef5a1e7e9;
            4'd4:log_term=67'h598fdbeb244c59f34;
            4'd5:log_term=67'h5aeb4dd63bf61cc4e;
            4'd6:log_term=67'h5b9e5a170b48a629c;
            4'd7:log_term=67'h5bf942dbbc2145fe4;
            4'd8:log_term=67'h5c2711b5eab1dd2b8;
            4'd9:log_term=67'h5c3e0ffc29d59318f;
            4'd10:log_term=67'h5c4994dd0fd1507ec;
            4'd11:log_term=67'h5c4f58bde55f0c2be;
            4'd12:log_term=67'h5c523b0a86ff22385;
            4'd13:log_term=67'h5c53ac47e94d8dd53;
            4'd14:log_term=67'h5c5464ec5f4d74ca4;
            4'd15:log_term=67'h5c54c1400b92b919c;
            default:log_term=0;
        endcase
    endfunction
    reg pending, sign, reciprocal, underflow_mask, overflow_mask, precarry;
    reg [1:0] precision, rounding;
    reg [6:0] distance;
    reg signed [16:0] exponent;
    reg [66:0] magnitude;
    reg [63:0] y_significand;
    reg [66:0] numerator, divisor, remainder;
    reg [66:0] quotient;
    reg [6:0] division_steps, iterations;
    wire [66:0] aligned_quotient=quotient << (7'd66-division_steps);
    reg [67:0] coefficient;
    wire [67:0] sum_term=coefficient+(factors[factor_index] ? {1'b0,log_term(factor_index)} : 68'd0);
    // The integer sets the scale. The low bit of the aligned fraction
    // represents every bit lost in the shift, including ones below guard.
    // The aligned integer has its leading bit at 66; the product
    // interprets the coefficient with 65 fractional bits.
    wire signed [16:0] integer_scale=$signed({2'd0,saved_y_bias})+
        $signed({13'd0,integer_power})-17'sd1;
    wire signed [16:0] align_distance=integer_scale-exponent;
    wire [6:0] align_shift=align_distance>=17'sd68 ? 7'd68 : align_distance[6:0];
    wire [67:0] aligned_fraction=coefficient >> align_shift;
    wire align_sticky=|(coefficient << (7'd68-align_shift));
    wire [67:0] integer_result=subtract_fraction ?
        {1'b0,integer_aligned}-coefficient : {1'b0,integer_aligned}+coefficient;
    reg [135:0] square;
    reg [130:63] final_product;

    // Magnitude has a common Q66 binary point in all three modes.
    wire [66:0] offset_aligned=magnitude >> distance;
    wire offset_sticky=(distance>=7'd67) || (|(magnitude << (7'd67-distance)));
    wire [66:0] first_divisor={1'b1,offset_aligned[65:1],offset_aligned[0] | offset_sticky};
    wire [66:0] divide_numerator=state==RECIP_INIT ? magnitude : numerator;
    wire [66:0] divide_denominator=state==RECIP_INIT ? first_divisor : divisor;
    wire first_bit=divide_numerator>=divide_denominator;
    // Since the remainder is smaller than the divisor, the signed
    // difference lies strictly between -2^67 and 2^67.
    wire [67:0] trial={remainder,1'b0}-{1'b0,divisor};
    wire take=!trial[67];
    wire [66:0] next_remainder=take ? trial[66:0] : {remainder[65:0],1'b0};

    wire [7:0] square_shift={1'b0,distance}+8'd67;
    wire [66:0] squared_aligned=67'(square >> square_shift);
    wire [66:0] base_denominator={2'b11,65'd0}-offset_aligned;
    wire [66:0] correction=numerator >> distance;
    wire [66:0] half_correction={1'b0,correction[66:1]}+{66'd0,correction[0]};

    wire multiply_ready,multiply_valid,unused_working;
    wire [5:0] unused_cycles;
    wire [135:0] multiplied;
    wire multiply_request=state==SQUARE_START || state==SCALE_START || state==PRODUCT_START;
    wire multiply_response=(state==SQUARE_WAIT || state==SCALE_WAIT || state==PRODUCT_WAIT) && step_enable;
    palim8087_transcendental_product #(.WIDTH(68)) multiply(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(multiply_request),.request_ready(multiply_ready),
        .request_a(state==SQUARE_START ? {1'b0,magnitude} :
                   state==SCALE_START ? {1'b0,aligned_quotient} : {4'd0,y_significand}),
        .request_b(state==SQUARE_START ? {1'b0,magnitude} :
                   state==SCALE_START ? {4'd0,SCALE} : coefficient),
        .response_valid(multiply_valid),.response_ready(multiply_response),
        .response_product(multiplied),.response_cycles(unused_cycles),.working(unused_working)
    );

    wire [1:0] lead=final_product[130] ? 2'd2 : {1'b0,final_product[129]};
    // The logarithm path retains a nonzero discarded fraction even at
    // an exact boundary of the product of the two stored operands.
    wire [66:0] grs=lead==2'd2 ? {final_product[130:65],1'b1} :
        lead==2'd1 ? {final_product[129:64],1'b1} : {final_product[128:63],1'b1};
    wire [63:0] rounded;
    wire carry,unused_inexact,round_increment,unused_unsupported;
    wire signed [16:0] product_scale=exponent+$signed({15'd0,lead});
    wire signed [16:0] rounded_exponent=product_scale+$signed({16'd0,carry});
    wire [14:0] adjusted_exponent=rounded_exponent[14:0]+15'h6000;
    wire retained_lsb=precision==0 ? grs[43] : precision==2 ? grs[14] : grs[3];
    wire directed=rounding[0]^rounding[1];
    wire overflow_to_infinity=!directed || rounding[0]==sign;
    palim8087_round rounder(
        .sign(sign),.significand_grs(grs),.precision_control(precision),.rounding_control(rounding),
        .significand(rounded),.carry(carry),.inexact(unused_inexact),
        .magnitude_increased(round_increment),.unsupported(unused_unsupported)
    );

    assign request_ready=!initialize && step_enable && state==IDLE && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk) begin
        if(initialize)begin
            state<=IDLE;
            pending<=0;response_magnitude_increased<=0;
        end else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready && supported)begin
                magnitude<=request_one_plus ? {request_x[63:0],3'b000} :
                    ({{(64-D){1'b0}},normalized_difference,3'b000} << difference_leading);
                distance<=tiny_full ? 7'd70 : 7'(-x_exponent); // saturate discarded fields, not the product exponent
                factoring<=use_factors;
                add_integer<=general_log && integer_abs!=0;
                subtract_fraction<=integer_negative ^ negative;
                saved_y_bias<=y_bias;
                integer_word<=integer_abs;
                exponent<=use_factors ? $signed({2'd0,y_bias})-17'sd16 : product_exponent;
                underflow_mask<=request_underflow_mask;
                overflow_mask<=request_overflow_mask;
                y_significand<=request_y[63:0];
                precision<=request_precision;
                rounding<=request_rounding;
                case(request_precision)
                    2'd0:division_steps<=7'd26;
                    2'd2:division_steps<=7'd58;
                    default:division_steps<=7'd66;
                endcase
                sign<=request_y[79]^(general_log ? below_one || x_bias<15'd16382 : negative);
                pending<=0;
                state<=negative ? (use_factors ? FACTOR_INIT : SQUARE_START) : RECIP_INIT;
            end else if(step_enable)begin
                case(state)
                    RECIP_INIT,LOG_INIT:begin
                        reciprocal<=state==RECIP_INIT;
                        divisor<=divide_denominator;
                        remainder<=first_bit ? divide_numerator-divide_denominator : divide_numerator;
                        quotient<={66'd0,first_bit};
                        iterations<=division_steps;
                        state<=DIVIDE;
                    end
                    DIVIDE:begin
                        quotient<={quotient[65:0],take};
                        remainder<=next_remainder;
                        iterations<=iterations-7'd1;
                        if(iterations==7'd1)state<=reciprocal ? RECIP_VALUE : SCALE_START;
                    end
                    RECIP_VALUE:begin
                        if(aligned_quotient[66]) magnitude<=aligned_quotient;
                        else begin
                            magnitude<={aligned_quotient[65:0],1'b0};
                            distance<=distance+7'd1;
                            if(!factoring)exponent<=exponent-17'sd1;
                        end
                        state<=factoring ? FACTOR_INIT : SQUARE_START;
                    end
                    FACTOR_INIT:begin
                        // For exponent -2 the folded input is below 1/3;
                        // factor 1 cannot be taken. Enter at scale 2.
                        residue<=distance==7'd2 ? {magnitude,1'b0} : {1'b0,magnitude};
                        factor_index<=distance==7'd2 ? 4'd2 : distance[3:0]-4'd1;
                        factors<=0;
                        first_factor<=0;
                        state<=REDUCE;
                    end
                    REDUCE:begin
                        factors[factor_index]<=accept_factor;
                        if(accept_factor && first_factor==0)first_factor<=factor_index;
                        if(factor_index==15)begin
                            // Evaluate the terminal quotient at -16 without
                            // normalizing away leading zeros of the residue.
                            magnitude<=next_residue;
                            distance<=7'd16;
                            state<=SQUARE_START;
                        end else begin
                            residue<={next_residue,1'b0};
                            factor_index<=factor_index+1'b1;
                        end
                    end
                    SQUARE_START:if(multiply_ready)state<=SQUARE_WAIT;
                    SQUARE_WAIT:if(multiply_valid)begin
                        square<=multiplied;
                        state<=NUMERATOR;
                    end
                    NUMERATOR:begin
                        // Form 2*m minus the already truncated square correction.
                        numerator<=magnitude-squared_aligned;
                        divisor<=base_denominator;
                        state<=DIVISOR;
                    end
                    DIVISOR:begin
                        // The alignment keeps one extra bit before the Q65 subtraction.
                        divisor<=divisor-half_correction;
                        state<=LOG_INIT;
                    end
                    SCALE_START:if(multiply_ready)state<=SCALE_WAIT;
                    SCALE_WAIT:if(multiply_valid)begin
                        coefficient<={1'b0,multiplied[129:63]};
                        state<=factoring && first_factor!=0 ? REBUILD :
                               add_integer ? INTEGER_PREPARE : PRODUCT_START;
                    end
                    REBUILD:begin
                        if(factor_index==first_factor)begin
                            // Keep the carry and the low bit through Y.
                            coefficient<=sum_term;
                            state<=add_integer ? INTEGER_PREPARE : PRODUCT_START;
                        end else begin
                            coefficient<={1'b0,sum_term[67:1]};
                            factor_index<=factor_index-1'b1;
                            exponent<=exponent+17'sd1;
                        end
                    end
                    INTEGER_PREPARE:begin
                        integer_power<=4'(6'd63-integer_lz);
                        integer_aligned<={49'd0,integer_word,3'd0} << integer_lz;
                        state<=INTEGER_ALIGN;
                    end
                    INTEGER_ALIGN:begin
                        coefficient<={aligned_fraction[67:1],aligned_fraction[0] | align_sticky};
                        exponent<=integer_scale;
                        state<=INTEGER_SUM;
                    end
                    INTEGER_SUM:begin
                        if(integer_result[67] || integer_result[66])coefficient<=integer_result;
                        else begin
                            coefficient<={integer_result[66:0],1'b0};
                            exponent<=exponent-17'sd1;
                        end
                        state<=PRODUCT_START;
                    end
                    PRODUCT_START:if(multiply_ready)state<=PRODUCT_WAIT;
                    PRODUCT_WAIT:if(multiply_valid)begin
                        if(FACTORS && multiplied[131])begin
                            final_product<=multiplied[131:64];
                            exponent<=exponent+17'sd1;
                        end else final_product<=multiplied[130:63];
                        state<=ROUND;
                    end
                    ROUND:begin
                        // Decide tininess *after* normal rounding. A carry may
                        // already have promoted the result to exponent one.
                        if(FACTORS && rounded_exponent>=17'sd32767)begin
                            state<=PACK_OVERFLOW;
                        end else if(ENABLE_TINY_FULL && rounded_exponent<=0 && underflow_mask)begin
                            // After 65 shifts even the PC64 guard is zero.
                            iterations<=product_scale<=-17'sd64 ? 7'd65 : 7'd1-product_scale[6:0];
                            precarry<=round_increment;
                            state<=DENORMALIZE;
                        end else begin
                            response_overflow<=0;
                            response_underflow<=ENABLE_TINY_FULL && rounded_exponent<=0;
                            response_data<={sign,ENABLE_TINY_FULL && rounded_exponent<=0 ?
                                adjusted_exponent : rounded_exponent[14:0],rounded};
                            response_tag<=0;
                            response_magnitude_increased<=round_increment;
                            pending<=1;
                            state<=IDLE;
                        end
                    end
                    PACK_OVERFLOW:begin
                        response_underflow<=0;
                        response_overflow<=!overflow_mask || !directed;
                        response_magnitude_increased<=round_increment;
                        if(!overflow_mask)begin
                            response_data<={sign,15'(rounded_exponent[14:0]-15'h6000),rounded};
                            response_tag<=0;
                        end else if(overflow_to_infinity)begin
                            response_data<={sign,15'h7fff,64'h8000000000000000};
                            response_tag<=2;
                        end else begin
                            response_data<={sign,15'h7ffe,64'hffffffffffffffff};
                            response_tag<=0;
                        end
                        pending<=1;
                        state<=IDLE;
                    end
                    DENORMALIZE:begin
                        // Reuse the product register. Shift the unrounded
                        // significand, retaining the logarithm's sticky tail.
                        final_product<={3'd0,grs[66:2]};
                        precarry<=precarry && retained_lsb;
                        iterations<=iterations-7'd1;
                        if(iterations==1)state<=PACK_TINY;
                    end
                    PACK_TINY:begin
                        response_data<={sign,15'd0,rounded};
                        response_tag<=rounded==0 ? 2'd1 : 2'd2;
                        response_underflow<=!directed;
                        response_overflow<=0;
                        response_magnitude_increased<=round_increment && !precarry;
                        pending<=1;
                        state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
