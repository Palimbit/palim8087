// SPDX-License-Identifier: GPL-3.0-or-later
// Finite arithmetic: S-70 normal-dominant and exact PC24/53/64 unnormal +/- zero.
// Three working registers serve every operation, and every shift moves one
// place per enabled edge: operand normalization, alignment, the multiply and
// divide steps, gradual underflow and the raw-scale restore of unnormals.
// X holds the magnitude, the partial product's high half or the remainder;
// Y the second operand or the multiplicand/divisor; Q the multiplier and
// product low half or the quotient.
// No host floating-point or vendor FP IP.
// This port is NOT an 8087 CPU interface or historical instruction scheduler.
`timescale 1ns/1ps
module palim8087_arithmetic #(parameter bit EXPERIMENTAL_DIVIDE_U_C1=1'b0, parameter bit SHARED_ROUND=1'b0) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [1:0] request_operation, // 0 add, 1 subtract, 2 multiply, 3 divide
    input wire request_fpatan_raw_divide, // only the guarded FPATAN raw-J profile
    input wire [79:0] request_a, request_b,
    input wire [1:0] request_precision, request_rounding,
    input wire request_keep_precision, // gradual underflow at the PC width
    input wire [1:0] request_range_masks, // bit 0 O, bit 1 U
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg [5:0] response_exceptions,
    output reg response_even_underflow_midpoint,
    output reg response_unsupported,
    output reg response_magnitude_increased,
    output wire response_underflow_precarry,
    // Valid for a normal finite rounded response; sticky is already jammed.
    output wire [2:0] response_grs,
    // For normal finite division only: quotient tail before sticky jamming.
    output wire [2:0] response_divide_tail,
    output reg [8:0] response_cycles,
    output wire [71:0] round_request,
    input wire [67:0] round_response,
    output wire working
);
    localparam IDLE=4'd0,CLASSIFY=4'd1,PRENORMALIZE=4'd2,SELECT=4'd3,SETUP=4'd4,ALIGN=4'd5,ADD=4'd6,
               NORMALIZE=4'd7,MULTIPLY=4'd8,DIVIDE=4'd9,RANGE_CHECK=4'd10,DENORMALIZE=4'd11,ROUND=4'd12,RESTORE=4'd13;
    reg [3:0] state;
    reg keep_precision;
    reg pending, result_sign, subtract_magnitude,underflowed,overflow_mask,underflow_mask;
    reg preserve_unnormal;
    // In the observed FPATAN temporary, rounding the normalized quotient can
    // already carry across the later U grid. Track just that carry through
    // the serial shift, without changing the ordinary arithmetic word.
    reg u_precarry;
    assign response_underflow_precarry=EXPERIMENTAL_DIVIDE_U_C1 && underflowed && u_precarry;
    reg [14:0] dominant_raw_exponent;
    reg [5:0] range_flags;
    reg [1:0] precision_mode, rounding_mode;
    reg signed [17:0] exponent;
    reg [67:0] x,y;
    reg [65:0] q;
    reg [6:0] count;
    assign response_grs=x[2:0];
    assign response_divide_tail=q[2:0];
    reg [8:0] elapsed;
    // Snapshot before any normalization/comparison. Each preparation state
    // advances only on an enabled service edge; these are not native clocks.
    reg [79:0] operand_a_raw,operand_b_raw;
    reg [1:0] operation_mode;
    reg fpatan_raw_divide;
    reg a_zero,b_zero,a_normal,b_normal,a_unnormal,b_unnormal;
    reg a_denormal,b_denormal;
    reg signed [17:0] a_exponent,b_exponent;
    reg a_strictly_larger,b_strictly_larger,a_larger;
    reg restore_lost;
    wire [63:0] a_significand=x[66:3],b_significand=y[66:3];
    wire prepared_a_larger=!a_zero && (b_zero || a_exponent>b_exponent ||
        (a_exponent==b_exponent && a_significand>b_significand));
    wire prepared_b_larger=!b_zero && (a_zero || b_exponent>a_exponent ||
        (a_exponent==b_exponent && b_significand>a_significand));
    wire normal_dominant_add=operation_mode<2 &&
        ((a_normal && b_unnormal && a_strictly_larger) || (b_normal && a_unnormal && b_strictly_larger));
    // P87NEXT case 3284 and the E8087 holdout: canonical raw temporary
    // denormal, normal dominant by more than 67 bits. Stickiness suffices.
    // Stay away from the minimum/maximum exponent and all pseudo-denormals.
    // Unmasked D is intercepted before this finite datapath by special_policy.
    wire separated_denormal_add=operation_mode<2 &&
        ((a_normal && b_denormal && operand_a_raw[78:64]>=15'd70 && operand_a_raw[78:64]<=15'd32765) ||
         (b_normal && a_denormal && operand_b_raw[78:64]>=15'd70 && operand_b_raw[78:64]<=15'd32765));
    // S-17/S-18 and S-70/S-71: preserve the dominant operand's
    // normalization when no precision bit is discarded. Reduced-PC copies
    // require every unused low fraction bit zero; tiny values stay excluded.
    wire [39:0] zero_copy_significand=a_unnormal ? operand_a_raw[39:0] : operand_b_raw[39:0];
    wire reduced_exact_zero_precision=(precision_mode==2'd0 && zero_copy_significand[39:0]==0) ||
                                      (precision_mode==2'd2 && zero_copy_significand[10:0]==0);
    wire unnormal_zero_add=operation_mode<2 && (precision_mode==2'd3 || reduced_exact_zero_precision) &&
        ((a_unnormal && a_exponent>=1 && b_zero) || (b_unnormal && b_exponent>=1 && a_zero));
    // S-70 dominant normalization, bounded to exact raw-PC-grid results.
    // Keep all inexact, tiny, tie and normalization-carry questions excluded.
    wire unnormal_dominant_add=operation_mode<2 &&
        ((a_unnormal && a_strictly_larger && (b_normal || b_unnormal)) ||
         (b_unnormal && b_strictly_larger && (a_normal || a_unnormal)));
    wire [17:0] alignment_gap=$unsigned(a_larger ? a_exponent-b_exponent : b_exponent-a_exponent);
    wire b_sign=operand_b_raw[79] ^ (operation_mode==1);
    // Multiply: x[63:0] is the product's high half, q[63:0] the low half and
    // the remaining multiplier bits, y[66:3] the multiplicand.
    wire [64:0] multiply_sum={1'b0,x[63:0]}+(q[0] ? {1'b0,y[66:3]} : 65'd0);
    // Divide: x[65:0] is the remainder, y[66:3] the divisor, q the quotient.
    wire [65:0] divisor={2'b0,y[66:3]};
    wire quotient_bit=x[65:0]>=divisor;
    wire [65:0] remainder_subtract=x[65:0]-(quotient_bit ? divisor : 66'd0);
    wire [66:0] quotient_next={q,quotient_bit};
    wire retained_lsb=precision_mode==2'd0 ? x[43] : precision_mode==2'd2 ? x[14] : x[3];
    wire midpoint_tail=precision_mode==2'd0 ? x[42:0]=={1'b1,42'd0} :
        precision_mode==2'd2 ? x[13:0]=={1'b1,13'd0} : x[2:0]==3'b100;
    wire [63:0] rounded_significand;
    wire round_carry, round_inexact, round_increased, round_unsupported;
    wire signed [17:0] rounded_exponent=exponent+$signed({17'd0,round_carry});
    reg signed [17:0] raw_restore_distance;
    reg raw_restore_valid;
    wire [63:0] raw_restored=x[66:3];
    wire raw_precision_exact=precision_mode==3 || (precision_mode==0 && raw_restored[39:0]==0) ||
        (precision_mode==2 && raw_restored[10:0]==0);
    wire overflow_infinity=rounding_mode==0 || rounding_mode==3 ||
                         (rounding_mode==1 && result_sign) || (rounding_mode==2 && !result_sign);
    wire a_zero_now=operand_a_raw[78:0]==0,b_zero_now=operand_b_raw[78:0]==0;
    wire a_denormal_now=operand_a_raw[78:63]==0 && |operand_a_raw[62:0];
    wire b_denormal_now=operand_b_raw[78:63]==0 && |operand_b_raw[62:0];
    assign request_ready=state==IDLE && step_enable && !initialize && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign working=state!=IDLE;
    palim8087_round_port #(.SHARED(SHARED_ROUND)) round_result(
        .sign(result_sign),.significand_grs(x[66:0]),
        .precision_control(precision_mode),.rounding_control(rounding_mode),
        .significand(rounded_significand),.carry(round_carry),.inexact(round_inexact),
        .magnitude_increased(round_increased),.unsupported(round_unsupported),
        .shared_request(round_request),.shared_response(round_response));
    task respond;
        begin state<=IDLE;pending<=1;response_cycles<=elapsed+9'd1;end
    endtask
    always @(posedge clk) begin
        if(pending && response_ready)pending<=0;
        if(request_valid && request_ready) begin
            pending<=0;elapsed<=0;response_cycles<=0;
            response_data<=0;response_tag<=2'b11;response_exceptions<=0;response_even_underflow_midpoint<=0;
            response_unsupported<=0;response_magnitude_increased<=0;u_precarry<=0;
            precision_mode<=request_precision;rounding_mode<=request_rounding;
            operand_a_raw<=request_a;operand_b_raw<=request_b;operation_mode<=request_operation;
            keep_precision<=request_keep_precision;
            fpatan_raw_divide<=request_fpatan_raw_divide && request_operation==2'd3;
            overflow_mask<=request_range_masks[0];underflow_mask<=request_range_masks[1];range_flags<=0;underflowed<=0;
            state<=CLASSIFY;
        end

        // The active instruction owns the scratch datapath. In IDLE only
        // the request handshake above can start one. A cancelled execution
        // edge may update scratch, but cannot make it visible or advance the
        // sequencer. Each new instruction overwrites scratch before use.
        if(step_enable) begin
            if(state!=IDLE) elapsed<=elapsed+9'd1;
            case(state)
                CLASSIFY:begin
                    a_zero<=a_zero_now;b_zero<=b_zero_now;
                    a_normal<=((operand_a_raw[78:64]!=0 && operand_a_raw[78:64]!=15'h7fff) || fpatan_raw_divide) && operand_a_raw[63];
                    b_normal<=((operand_b_raw[78:64]!=0 && operand_b_raw[78:64]!=15'h7fff) || fpatan_raw_divide) && operand_b_raw[63];
                    a_unnormal<=operand_a_raw[78:64]!=0 && operand_a_raw[78:64]!=15'h7fff && operand_a_raw[63:0]!=0 && !operand_a_raw[63];
                    b_unnormal<=operand_b_raw[78:64]!=0 && operand_b_raw[78:64]!=15'h7fff && operand_b_raw[63:0]!=0 && !operand_b_raw[63];
                    a_denormal<=a_denormal_now;b_denormal<=b_denormal_now;
                    // Signed working exponents below the format range do
                    // not independently raise an arithmetic U exception.
                    a_exponent<=a_zero_now ? 18'sd0 : $signed({3'd0,operand_a_raw[78:65],operand_a_raw[64] | a_denormal_now});
                    b_exponent<=b_zero_now ? 18'sd0 : $signed({3'd0,operand_b_raw[78:65],operand_b_raw[64] | b_denormal_now});
                    x<={1'b0,operand_a_raw[63:0],3'd0};y<={1'b0,operand_b_raw[63:0],3'd0};count<=0;
                    state<=PRENORMALIZE;
                end
                // At most 63 places, as many as a zero significand takes.
                PRENORMALIZE: if(count!=7'd63 && (!x[66] || !y[66]))begin
                    if(!x[66])begin x<={1'b0,x[65:3],4'd0};if(!a_zero)a_exponent<=a_exponent-18'sd1;end
                    if(!y[66])begin y<={1'b0,y[65:3],4'd0};if(!b_zero)b_exponent<=b_exponent-18'sd1;end
                    count<=count+7'd1;
                end else state<=SELECT;
                SELECT:begin
                    a_strictly_larger<=prepared_a_larger;b_strictly_larger<=prepared_b_larger;
                    a_larger<=prepared_a_larger || (!prepared_b_larger && !a_zero);
                    state<=SETUP;
                end
                SETUP:begin
                    preserve_unnormal<=unnormal_dominant_add;
                    dominant_raw_exponent<=a_larger ? operand_a_raw[78:64] : operand_b_raw[78:64];
                    if(unnormal_zero_add)begin
                        respond();response_tag<=0;
                        response_data<=a_unnormal ? operand_a_raw : {b_sign,operand_b_raw[78:0]};
                    end else if((((!a_zero && !a_normal) || (!b_zero && !b_normal)) && !normal_dominant_add && !unnormal_dominant_add && !separated_denormal_add) ||
                       precision_mode==1 || (operation_mode==3 && b_zero)) begin
                        // Other unnormal domains, specials and zero-divide await the original
                        // exception-policy wrapper; never publish a guessed value.
                        respond();response_unsupported<=1;
                    end else if(operation_mode<2) begin
                        if(separated_denormal_add)range_flags<=6'd2;
                        result_sign<=a_larger ? operand_a_raw[79] : b_sign;
                        subtract_magnitude<=operand_a_raw[79]!=b_sign;
                        if(!a_larger)begin x<=y;y<=x;end
                        exponent<=a_larger ? a_exponent : b_exponent;
                        count<=alignment_gap[6:0];
                        // Collapse very large exponent gaps in bounded time. The
                        // sticky bit preserves every discarded nonzero magnitude.
                        if(alignment_gap>18'd67) begin
                            y<=a_larger ? {67'd0,!b_zero} : {67'd0,!a_zero};
                            count<=0;
                        end
                        state<=ALIGN;
                    end else begin
                        result_sign<=operand_a_raw[79]^operand_b_raw[79];
                        count<=0;
                        // Multiply and divide admit only zero or J-set
                        // operands, so x and y still hold the raw significands.
                        if(a_zero || b_zero) begin
                            x<=0;exponent<=0;state<=ROUND;
                        end else if(operation_mode==2) begin
                            exponent<=$signed({3'd0,operand_a_raw[78:64]})+
                                      $signed({3'd0,operand_b_raw[78:64]})-18'sd16383;
                            y<=x;q<={2'd0,y[66:3]};x<=0;state<=MULTIPLY;
                        end else begin
                            exponent<=$signed({3'd0,operand_a_raw[78:64]})-
                                      $signed({3'd0,operand_b_raw[78:64]})+18'sd16383;
                            x<={4'd0,x[66:3]};q<=0;
                            if(x[66:3]<y[66:3]) begin
                                x<={3'd0,x[66:3],1'b0};
                                exponent<=$signed({3'd0,operand_a_raw[78:64]})-
                                          $signed({3'd0,operand_b_raw[78:64]})+18'sd16382;
                            end
                            state<=DIVIDE;
                        end
                    end
                end
                ALIGN: if(count!=0) begin
                    y<={1'b0,y[67:2],y[1]|y[0]};count<=count-7'd1;
                end else state<=ADD;
                ADD: begin
                    x<=subtract_magnitude ? x-y : x+y;
                    state<=NORMALIZE;
                end
                NORMALIZE: begin
                    if(x==0) begin
                        // Exact cancellation is negative only for round
                        // down; identical zero signs retain their sign.
                        if(subtract_magnitude)result_sign<=rounding_mode==1;
                        exponent<=0;state<=ROUND;
                    end else if(x[67]) begin
                        x<={1'b0,x[67:2],x[1]|x[0]};
                        exponent<=exponent+18'sd1;state<=RANGE_CHECK;
                    end else if(!x[66]) begin
                        x<=x<<1;exponent<=exponent-18'sd1;
                    end else state<=RANGE_CHECK;
                end
                MULTIPLY: begin
                    x[63:0]<=multiply_sum[64:1];q[63:0]<={multiply_sum[0],q[63:1]};
                    if(count==63) begin
                        if(multiply_sum[64]) begin
                            x<={1'b0,multiply_sum,q[63],|q[62:1]};
                            exponent<=exponent+18'sd1;
                        end else x<={1'b0,multiply_sum[63:0],q[63:62],|q[61:1]};
                        state<=RANGE_CHECK;
                    end else count<=count+7'd1;
                end
                DIVIDE: begin
                    x[65:0]<={remainder_subtract[64:0],1'b0};q<=quotient_next[65:0];
                    if(count==66) begin
                        x<={1'b0,quotient_next[66:1],quotient_next[0]|(|remainder_subtract)};
                        state<=RANGE_CHECK;
                    end else count<=count+7'd1;
                end
                RANGE_CHECK:begin
                    if(preserve_unnormal && (exponent<1 || rounded_exponent>32766))begin
                        respond();response_unsupported<=1;
                    end else if(exponent<1)begin
                        range_flags<=6'b010000;
                        if(!underflow_mask)begin exponent<=exponent+18'sd24576;state<=ROUND;end
                        else begin
                            // S-81 specifies 64-bit significand rounding
                            // after gradual underflow, independently of PC.
                            // FPATAN's closing divide keeps PC here
                            // (measured on an Intel D8087-2).
                            underflowed<=1;if(!keep_precision)precision_mode<=2'd3;
                            u_precarry<=EXPERIMENTAL_DIVIDE_U_C1 && operation_mode==2'd3 && (keep_precision || precision_mode==2'd3) && round_increased;
                            count<=(18'sd1-exponent)>67 ? 7'd67 : 7'(18'sd1-exponent);
                            exponent<=1;state<=DENORMALIZE;
                        end
                    end else if(rounded_exponent>18'sd32766)begin
                        if(!overflow_mask)begin
                            range_flags<=6'b001000;exponent<=exponent-18'sd24576;state<=ROUND;
                        end else begin
                            respond();
                            response_tag<=overflow_infinity ? 2'd2 : 2'd0;
                            response_data<={result_sign,overflow_infinity ? 15'h7fff : 15'h7ffe,
                                            overflow_infinity ? 64'h8000000000000000 : 64'hffffffffffffffff};
                            response_exceptions<=(rounding_mode==1 || rounding_mode==2) ? 6'b100000 : 6'b101000;
                            response_magnitude_increased<=overflow_infinity;
                        end
                    end else state<=ROUND;
                end
                DENORMALIZE:if(count!=0)begin
                    u_precarry<=u_precarry && retained_lsb;
                    x<={1'b0,x[67:2],x[1]|x[0]};count<=count-7'd1;
                end else state<=ROUND;
                ROUND: begin
                    respond();
                    if(preserve_unnormal)begin
                        // Keep the rounded bits in x and restore the raw
                        // scale one place per enabled edge.
                        x<={1'b0,rounded_significand,3'd0};
                        raw_restore_distance<=$signed({3'd0,dominant_raw_exponent})-rounded_exponent;
                        raw_restore_valid<=!round_inexact && !round_unsupported && range_flags==0;
                        restore_lost<=0;count<=0;
                        state<=RESTORE;pending<=0;
                    end else if(x==0) begin
                        response_data<={result_sign,79'd0};response_tag<=1;
                    end else if(round_unsupported) begin
                        response_unsupported<=1;
                    end else begin
                        response_data<={result_sign,underflowed && !rounded_significand[63] ? 15'd0 : rounded_exponent[14:0],rounded_significand};
                        response_tag<=underflowed && rounded_significand==0 ? 2'd1 :
                                      underflowed && !rounded_significand[63] ? 2'd2 : 2'd0;
                        response_exceptions<=range_flags |
                            (round_inexact && !(range_flags[3] && !overflow_mask) && !(range_flags[4] && !underflow_mask) ? 6'b100000 : 6'd0);
                        response_magnitude_increased<=round_increased;
                        // Gradual U uses the full temporary-real precision.
                        // An even exact midpoint would round down in RNE.
                        response_even_underflow_midpoint<=underflowed && rounding_mode==0 &&
                            !retained_lsb && midpoint_tail;
                    end
                end
                // Shift right by the raw distance (1..63), noting lost bits.
                RESTORE:
                    if(!raw_restore_valid || raw_restore_distance<1 || raw_restore_distance>63)begin
                        respond();response_unsupported<=1;
                    end else if(count!=raw_restore_distance[6:0])begin
                        x<={2'd0,x[66:4],3'd0};restore_lost<=restore_lost | x[3];count<=count+7'd1;
                    end else begin
                        respond();
                        if(raw_restored!=0 && !restore_lost && raw_precision_exact)begin
                            response_data<={result_sign,dominant_raw_exponent,raw_restored};response_tag<=0;
                        end else response_unsupported<=1;
                    end
                IDLE: ;
                default: state<=IDLE;
            endcase
        end

        // Cancellation wins on this edge, even with step_enable low.
        // Payload, flags and cycle count are only consumed when valid.
        if(initialize) begin
            state<=IDLE;
            pending<=0;
            elapsed<=0;
        end
    end
endmodule
