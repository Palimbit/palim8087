// SPDX-License-Identifier: GPL-3.0-or-later
// Empirical PC64 small-angle FPATAN residue, E8087 1.3.
// Input is the held, normal, truncated Q67 before sticky jamming.
// Fixed enabled-service sequence; neither native clocks nor ISA commit.
`timescale 1ns/1ps
module palim8087_fpatan_pc64_general #(
    parameter bit ENABLE_ROTATION=1'b0,
    parameter bit ENABLE_D14=1'b0,
    parameter bit ENABLE_VECTORING=1'b0,
    parameter bit ENABLE_EQUAL=1'b0
) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [66:0] request_q67,
    input wire [5:0] request_gap, // normalized exponent difference 16..32
    input wire request_shift,   // raw B<A
    input wire request_rotation, // first rotation / vectoring
    input wire request_gap14,     // alternate raw gap14 vectoring
    input wire request_vectoring, // common raw gap0..15 vectoring
    input wire request_equal,      // |Y|==|X|
    input wire [3:0] request_raw_gap,
    input wire [63:0] request_a,request_b,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output wire working
);
    localparam [4:0] IDLE=0,MUL_COARSE=1,SQUARE=2,MUL_RESIDUE=3,
        TRIPLE_LOW=4,TRIPLE_HIGH=5,DIVIDE=6,CEILING=7,
        SELECT_GRID=8,DIVIDE_24=9,PACK=10,ROTATE_ADD=11,ROTATE_PREP=12,
        ROTATE_DIVIDE=13,ROTATE_PACK=14,ROTATE_ACCUMULATE=15,ROTATE_DECIDE=16,
        VEC_TEST=17,VEC_SHIFT=18,VEC_UPDATE=19,VEC_ACCUM_INIT=20,VEC_ACCUM=21,VEC_NORM=22,EQUAL_PACK=23;
    reg [4:0] state;
    reg pending;
    reg [66:0] q67;
    reg [14:0] original_exponent;
    reg raw_shift,lower_grid,negative_loss,rotation,vectoring;
    reg [5:0] square_shift;
    reg [6:0] iteration;
    reg [64:0] rotation_x;
    reg [63:0] rotation_a,rotation_b;
    // d15: X'=A+B/2^30, Y'=B-A. d14: either take i=15 on
    // the gap15 grid (X'=A+B/2^29,Y'=2B-A), or first take i=14
    // (X'=A+B/2^28,Y'=B-A). If 2Y'>=X', take i=15 as well.
    // X uses a 64-bit half-up transfer; Y remains exact. The second
    // rotation is only reachable with effective X<2^64, so its inputs
    // still fit the held coordinate registers.
    reg [1:0] rotation_path,rotation_shift; // path bits {i14,i15}; shift 30,29,28
    wire [35:0] rotation_b_hi=(ENABLE_D14 && rotation_shift==2'd2) ? rotation_b[63:28] :
        (ENABLE_D14 && rotation_shift==2'd1) ? {1'b0,rotation_b[63:29]} : {2'd0,rotation_b[63:30]};
    wire [64:0] rotation_x_sum={1'b0,rotation_a}+{29'd0,rotation_b_hi};
    wire rotation_x_half=(ENABLE_D14 && rotation_shift==2'd2) ? rotation_b[27] :
        (ENABLE_D14 && rotation_shift==2'd1) ? rotation_b[28] : rotation_b[29];
    // X is still on its old scale at each admitted d14/d15 rotation.
    // Round that scale first, then remove the low bit on exponent carry.
    // This differs from rounding the doubled grid directly; the 192
    // directed d14 witnesses distinguish the two orders.
    wire rotation_x_increment=rotation_x_half;
    wire [64:0] rotation_x_prerounded=rotation_x+{64'd0,rotation_x_increment};
    wire [64:0] rotation_divisor=rotation_x[64] ?
        {rotation_x_prerounded[64:1],1'b0} : rotation_x_prerounded;
    wire [64:0] rotation_y=(ENABLE_D14 && rotation_shift==2'd1 ?
        {rotation_b,1'b0} : {1'b0,rotation_b})-{1'b0,rotation_a};

    // Shared asymmetric unsigned product. At each edge a 68-bit
    // high-half addition shifts into the 102-bit accumulator.
    reg [101:0] product;
    // In B<A the normalization adds a low bit to Q67. Both products
    // instead use the denormalized division tail (Q67 with bit zero clear),
    // as distinguished by independent square/product boundary witnesses.
    wire [66:0] product_multiplicand=raw_shift ? {q67[66:1],1'b0} : q67;
    wire [67:0] product_sum={1'b0,product[101:35]}+
        (product[0] ? {1'b0,product_multiplicand} : 68'd0);
    wire [101:0] product_next={product_sum,product[34:1]};
    // n = (Q67 * coarse_hi) >> (34 - shift + 2*gap).
    // All discarded bits below 64 are outside every admitted scale.
    wire [34:0] square_n=35'(product[101:64]>>square_shift);

    // Split the 104-bit triple product at the restoring divider boundary.
    reg [66:0] denominator,remainder;
    reg [37:0] dividend_low,quotient;
    reg triple_carry;
    wire [38:0] triple_low={1'b0,product[37:0]}+{1'b0,product[36:0],1'b0};
    wire [65:0] triple_high={2'd0,product[101:38]}+
        {1'b0,product[101:37]}+{65'd0,triple_carry};
    wire [67:0] divide_trial={remainder,dividend_low[37]};
    wire [67:0] divide_sub=divide_trial-{1'b0,denominator};
    // After subtraction a nonnegative remainder is strictly below D.
    wire divide_take=!divide_sub[67];
    wire [66:0] divide_next=divide_take ? divide_sub[66:0] : divide_trial[66:0];
    wire [66:0] rotation_q_next={q67[65:0],divide_take};

    // Common vectoring reuses the restoring compare 2Y+bit-X. X is held
    // in denominator, Y on the preceding index grid in remainder. When a
    // rotation is taken, shift the old aligned Y by two bits per service
    // edge. This avoids a second wide variable shifter and preserves the
    // round bit from the final shift. On the already doubled X grid, the
    // low bit of the shifted integer selects a half-up increment instead.
    reg [3:0] vector_index;
    reg [15:0] vector_mask;
    reg vector_guard;
    wire vector_round_delta=denominator[64] ? product[0] : vector_guard;
    wire [64:0] vector_x_sum=denominator[64:0]+product[64:0]+{64'd0,vector_round_delta};
    wire [64:0] vector_x_next={vector_x_sum[64:1],vector_x_sum[0] && !vector_x_sum[64]};

    // Interval-derived atan constants with the six one-bit tail corrections
    // observed in E8087 1.3 (see fpatan-pc64-d14.md). They are aligned on
    // the common -16 scale; no copied ROM or guest code is used.
    reg [81:0] vector_constant;
    always_comb begin
        case(vector_index)
            4'd1:vector_constant=82'h1dac670561bb4f68b0000;
            4'd2:vector_constant=82'h0fadbafc96406eb156000;
            4'd3:vector_constant=82'h07f56ea6ab0bdb7196000;
            4'd4:vector_constant=82'h03feab76e59fbd38db000;
            4'd5:vector_constant=82'h01ffd55bba97624a85000;
            4'd6:vector_constant=82'h00fffaaadddb94d5bbe00;
            4'd7:vector_constant=82'h007fff5556eeea5cb4000;
            4'd8:vector_constant=82'h003fffeaaab7776e52f00;
            4'd9:vector_constant=82'h001ffffd5555bbbba9740;
            4'd10:vector_constant=82'h000fffffaaaaadddddba0;
            4'd11:vector_constant=82'h0007fffff555556eeeef0;
            4'd12:vector_constant=82'h0003fffffeaaaaab77778;
            4'd13:vector_constant=82'h0001ffffffd555555bbbc;
            4'd14:vector_constant=82'h0000fffffffaaaaaaadde;
            4'd15:vector_constant=82'h00007fffffff55555556f;
            default:vector_constant=0;
        endcase
    end
    wire [81:0] vector_angle_sum=product[81:0]+vector_constant;

    // Compute exact ceilings of the correction and its double from the
    // quotient and remainder. These preserve both final rounding grids.
    reg [37:0] k1;
    reg [38:0] k2;
    wire [1:0] double_remainder_ceiling=remainder==0 ? 2'd0 :
        ({remainder,1'b0}<={1'b0,denominator} ? 2'd1 : 2'd2);
    wire [2:0] tail=q67[2:0];
    wire [2:0] te=raw_shift ? {tail[2:1],1'b0} : tail;
    wire [1:0] off=raw_shift ? {tail[1],1'b0} : {1'b0,tail[0]};
    wire [4:0] te_times3={2'd0,te}+{1'b0,te,1'b0};
    wire signed [39:0] norm_left=$signed({2'd0,k1})+
        $signed({38'd0,off})-$signed({35'd0,te_times3});
    // Q64-J is large except near the boundary, where only its bottom
    // 35 bits can matter (K1 < 2^38). Avoid a full-width product by 24.
    wire [39:0] norm_limit=({5'd0,q67[37:3]}<<4)+({5'd0,q67[37:3]}<<3);
    wire need_lower_grid=(q67[65:38]==0) && !norm_left[39] &&
         $unsigned(norm_left)>norm_limit;
    wire signed [39:0] normal_loss=norm_left-40'sd12;
    wire signed [39:0] lower_loss=$signed({1'b0,k2})+
        $signed({37'd0,off,1'b0})-$signed({34'd0,te_times3,1'b0})-40'sd12;
    wire signed [39:0] selected_loss=need_lower_grid ? lower_loss : normal_loss;
    // ceil(v/24) = floor((v+23)/24) for v>=0;
    // for v<0 it is -floor(abs(v)/24). Divide by 8 first.
    wire [36:0] loss_dividend=37'((selected_loss[39] ?
        $unsigned(-selected_loss) : $unsigned(selected_loss+40'sd23))>>3);
    wire [36:0] rotation_loss_dividend=37'(k1+{37'd0,q67[0]}+38'd2);
    reg [36:0] loss_bits,loss_quotient;
    reg [1:0] small_remainder;
    wire [2:0] small_trial={small_remainder,loss_bits[36]};
    wire small_take=small_trial>=3'd3;

    wire [64:0] final_base=lower_grid ? {q67[66:3],1'b0} : {1'b0,q67[66:3]};
    wire [64:0] final_delta=negative_loss ? {28'd0,loss_quotient} :
         -{28'd0,loss_quotient};
    wire [64:0] final_word=final_base+final_delta;
    // atan(2^-15) at normalized exponent -16, with its observed tail.
    // Product storage is free after residue division, and retains this
    // sum for a separate final rounding edge.
    localparam [68:0] ROTATION_ANGLE15=69'h7fffffff55555556f,
        ROTATION_ANGLE14=69'hfffffffaaaaaaadde,
        ROTATION_ANGLE_BOTH=69'h17ffffffa00000034d;
    // All constants and the residue use the common exponent -16 grid.
    wire [68:0] rotation_constant=(ENABLE_D14 && rotation_path[1]) ?
        (rotation_path[0] ? ROTATION_ANGLE_BOTH : ROTATION_ANGLE14) : ROTATION_ANGLE15;
    wire [68:0] rotation_angle_sum=rotation_constant+{1'b0,q67,1'b0};
    wire [1:0] rotation_carry=(ENABLE_D14 && product[68]) ? 2'd2 : {1'b0,product[67]};
    wire [63:0] rotation_base=(rotation_carry==2'd2) ? product[68:5] :
        (rotation_carry==2'd1) ? product[67:4] : product[66:3];
    wire rotation_round=(rotation_carry==2'd2) ? product[4] :
        (rotation_carry==2'd1) ? product[3] : product[2];
    wire [64:0] rotation_final_word={1'b0,rotation_base}+{64'd0,rotation_round};
    wire [14:0] rotation_final_exponent=(vectoring ? original_exponent : 15'd16367)+
        {13'd0,rotation_carry}+{14'd0,rotation_final_word[64]};

    assign request_ready=state==IDLE && !pending;
    assign response_valid=pending;
    assign working=state!=IDLE;
    always @(posedge clk) begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else if(step_enable)begin
            if(pending && response_ready)pending<=0;
            case(state)
                IDLE:if(request_valid && request_ready)begin
                    vectoring<=ENABLE_VECTORING && request_vectoring;
                    rotation<=(ENABLE_ROTATION && request_rotation) || (ENABLE_VECTORING && request_vectoring);
                    if(ENABLE_EQUAL && request_equal)begin
                        state<=EQUAL_PACK;
                    end else if(ENABLE_VECTORING && request_vectoring)begin
                        // Before the first compare, 2Y+bit must reconstruct B
                        // or 2B, depending on the initial significand order.
                        denominator<={3'd0,request_a};
                        remainder<=request_b<request_a ? {3'd0,request_b} : {4'd0,request_b[63:1]};
                        dividend_low<={request_b>=request_a && request_b[0],37'd0};
                        vector_index<=request_raw_gap+{3'd0,request_b<request_a};
                        vector_mask<=0;raw_shift<=0;square_shift<=0;state<=VEC_TEST;
                    end else if(ENABLE_ROTATION && request_rotation)begin
                        rotation_a<=request_a;rotation_b<=request_b;
                        if(ENABLE_D14 && request_gap14)begin
                            rotation_path<=request_b<request_a ? 2'b01 : 2'b10;
                            rotation_shift<=request_b<request_a ? 2'd1 : 2'd2;
                        end else begin rotation_path<=2'b01;rotation_shift<=0;end
                        raw_shift<=0;square_shift<=0;state<=ROTATE_ADD;
                    end else begin
                        q67<=request_q67;raw_shift<=request_shift;
                        original_exponent<=15'd16383-{9'd0,request_gap};
                        square_shift<=6'({request_gap,1'b0}-7'd30-{6'd0,request_shift});
                        product<={67'd0,request_shift ?
                            {2'd0,request_q67[66:34]} : {1'b0,request_q67[66:33]}};
                        iteration<=0;state<=MUL_COARSE;
                    end
                end
                ROTATE_ADD:begin
                    rotation_x<=rotation_x_sum;
                    remainder<={2'd0,rotation_y};
                    state<=ROTATE_PREP;
                end
                ROTATE_PREP:begin
                    denominator<={2'd0,rotation_divisor};
                    dividend_low<=0;q67<=0;iteration<=0;
                    state<=(ENABLE_D14 && rotation_path==2'b10) ? ROTATE_DECIDE : ROTATE_DIVIDE;
                end
                ROTATE_DECIDE:begin
                    // Reuse the restoring divider's compare with appended
                    // zero. This is exactly the second-rotation threshold.
                    if(divide_take)begin
                        rotation_a<=denominator[63:0];rotation_b<=remainder[63:0];
                        rotation_path<=2'b11;rotation_shift<=2'd1;state<=ROTATE_ADD;
                    end else state<=ROTATE_DIVIDE;
                end
                ROTATE_DIVIDE:begin
                    remainder<=divide_next;q67<=rotation_q_next;
                    if(iteration==((ENABLE_D14 && rotation && !vectoring && rotation_path==2'b10) ? 7'd66 : 7'd65))begin
                        iteration<=0;
                        product<={67'd0,1'b0,rotation_q_next[66:33]};
                        state<=MUL_COARSE;
                    end else iteration<=iteration+7'd1;
                end
                VEC_TEST:begin
                    remainder<=divide_next;dividend_low<=0;
                    if(divide_take)begin
                        product<={36'd0,divide_trial[65:0]};
                        vector_mask[vector_index]<=1;iteration<=0;state<=VEC_SHIFT;
                    end else if(vector_index==4'd15)begin
                        q67<=0;iteration<=0;state<=ROTATE_DIVIDE;
                    end else vector_index<=vector_index+4'd1;
                end
                VEC_SHIFT:begin
                    product<={2'd0,product[101:2]};vector_guard<=product[1];
                    if(iteration=={3'd0,vector_index}-7'd1)state<=VEC_UPDATE;
                    else iteration<=iteration+7'd1;
                end
                VEC_UPDATE:begin
                    denominator<={2'd0,vector_x_next};
                    if(vector_index==4'd15)begin
                        q67<=0;iteration<=0;state<=ROTATE_DIVIDE;
                    end else begin vector_index<=vector_index+4'd1;state<=VEC_TEST;end
                end
                MUL_COARSE:begin
                    product<=product_next;
                    if(iteration==7'd34)state<=SQUARE;
                    else iteration<=iteration+7'd1;
                end
                SQUARE:begin
                    denominator<=67'h60000000000000000+{32'd0,square_n};
                    product<={67'd0,square_n};
                    iteration<=0;state<=MUL_RESIDUE;
                end
                MUL_RESIDUE:begin
                    product<=product_next;
                    if(iteration==7'd34)state<=TRIPLE_LOW;
                    else iteration<=iteration+7'd1;
                end
                TRIPLE_LOW:begin
                    dividend_low<=triple_low[37:0];triple_carry<=triple_low[38];
                    state<=TRIPLE_HIGH;
                end
                TRIPLE_HIGH:begin
                    remainder<={1'b0,triple_high};quotient<=0;
                    iteration<=0;state<=DIVIDE;
                end
                DIVIDE:begin
                    remainder<=divide_next;
                    dividend_low<={dividend_low[36:0],1'b0};
                    quotient<={quotient[36:0],divide_take};
                    if(iteration==7'd37)state<=CEILING;
                    else iteration<=iteration+7'd1;
                end
                CEILING:begin
                    // First rotation's product interprets an odd raw tail as
                    // Q-1/3. With P=3*n*Q this replaces ceil(P/D) by
                    // ceil((P-n)/D), without another multiplication or divide.
                    k1<=quotient+{37'd0,(rotation && q67[0]) ?
                        remainder>{32'd0,denominator[34:0]} : remainder!=0};
                    k2<={quotient,1'b0}+{37'd0,double_remainder_ceiling};
                    state<=SELECT_GRID;
                end
                SELECT_GRID:begin
                    lower_grid<=need_lower_grid;negative_loss<=selected_loss[39];
                    loss_bits<=rotation ? rotation_loss_dividend : loss_dividend;
                    loss_quotient<=0;small_remainder<=0;
                    iteration<=0;state<=DIVIDE_24;
                end
                DIVIDE_24:begin
                    small_remainder<=2'(small_take ? small_trial-3'd3 : small_trial);
                    loss_bits<={loss_bits[35:0],1'b0};
                    loss_quotient<={loss_quotient[35:0],small_take};
                    if(iteration==7'd36)state<=rotation ? ROTATE_PACK : PACK;
                    else iteration<=iteration+7'd1;
                end
                ROTATE_PACK:begin
                    q67<=q67-{30'd0,loss_quotient};
                    state<=vectoring ? VEC_ACCUM_INIT : ROTATE_ACCUMULATE;
                end
                EQUAL_PACK:begin
                    response_data<=80'h3ffec90fdaa22168c235;
                    pending<=1;state<=IDLE;
                end
                ROTATE_ACCUMULATE:begin
                    product<={33'd0,rotation_angle_sum};state<=PACK;
                end
                VEC_ACCUM_INIT:begin
                    product<={34'd0,q67,1'b0};vector_index<=4'd15;
                    original_exponent<=15'd16367;state<=VEC_ACCUM;
                end
                VEC_ACCUM:begin
                    if(vector_mask[vector_index])product<={20'd0,vector_angle_sum};
                    if(vector_index==4'd1)state<=VEC_NORM;
                    else vector_index<=vector_index-4'd1;
                end
                VEC_NORM:begin
                    // Final half-up depends only on the retained guard;
                    // lower dropped bits cannot change this selection.
                    if(|product[81:67])begin
                        product<={1'b0,product[101:1]};original_exponent<=original_exponent+15'd1;
                    end else state<=PACK;
                end
                PACK:begin
                    if(rotation)begin
                        response_data<={1'b0,rotation_final_exponent,
                            rotation_final_word[64] ? rotation_final_word[64:1] : rotation_final_word[63:0]};
                    end else if(raw_shift && !lower_grid && negative_loss)
                        response_data<={1'b0,original_exponent,q67[66:3]};
                    else if(final_word[64])
                        response_data<={1'b0,original_exponent+{14'd0,!lower_grid},final_word[64:1]};
                    else
                        response_data<={1'b0,original_exponent-{14'd0,lower_grid},final_word[63:0]};
                    pending<=1;state<=IDLE;
                end
                default:state<=IDLE;
            endcase
        end
    end
endmodule
