// SPDX-License-Identifier: GPL-3.0-or-later
// FYL2X, FYL2XP1 and F2XM1 with the arithmetic measured on an Intel D8087-2,
// and FPTAN, which the chip computes as E8087 does.
// One bit per step: a single 70-bit adder and the registers A, B and Q do every
// division, product, reduction and the final rounding.
// See docs/log-physical-20261216.md, docs/f2xm1-physical-20261217.md and
// docs/fptan-serial-20261217.md.
// With ENABLE_ARCTANGENT the same adder and registers, plus the register M,
// also do the FPATAN residue, rotation and vectoring, bit for bit as the
// former palim8087_fpatan_serial did (docs/fpatan-log-merge-20261218.md).
`timescale 1ns/1ps
module palim8087_logarithm #(
    parameter bit ENABLE_ARCTANGENT=1'b0,
    parameter bit ENABLE_VECTORING=1'b0,
    parameter bit ENABLE_EQUAL=1'b0
) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    // Operands and controls must stay stable until the response is taken.
    input wire [79:0] request_x, request_y,
    input wire request_one_plus,
    // F2XM1 of X; Y and one_plus are ignored.
    input wire request_exponential,
    // FPTAN of X: response_data is Y, response_second is X. PC and RC are ignored.
    input wire request_tangent,
    input wire [1:0] request_precision, request_rounding,
    input wire request_overflow_mask, request_underflow_mask,
    output wire response_valid,
    input wire response_ready,
    output wire [79:0] response_data, response_second,
    output wire [1:0] response_tag,
    output wire [5:0] response_exceptions,
    output wire response_magnitude_increased, response_unsupported,
    // FPATAN. The quotient Y/X with three more bits, or, for vectoring and the
    // equal shortcut, the significands in request_x (X) and request_y (Y).
    // Only one of the two request interfaces may be used at a time.
    input wire arctangent_valid,
    output wire arctangent_ready,
    input wire [66:0] arctangent_q67,
    input wire [5:0] arctangent_gap,
    input wire arctangent_shift,     // raw Y<X
    input wire arctangent_vectoring, // raw gap 0..15
    input wire arctangent_equal,     // |Y|==|X|
    input wire [3:0] arctangent_raw_gap,
    output wire arctangent_response_valid,
    input wire arctangent_response_ready,
    output wire [79:0] arctangent_data,
    output wire arctangent_working
);
    localparam [6:0] IDLE=0, OFFSET=1, NORMALIZE=2, JAM=3, DIVIDE=4, TAKE_RECIPROCAL=5,
        REDUCE_LOAD=6, REDUCE=7, REDUCE_END=8, SQUARE=9, MULTIPLY=10, SQUARE_ALIGN=11,
        NUMERATOR=12, CORRECTION=13, HALF_CORRECTION=14, DIVISOR_SUM=15, DIVISOR=16, DIVIDE_LOAD=17,
        SCALE=18, SCALE_TAKE=19, TERM_LOAD=20, TERM_ADD=21, INTEGER=22, INTEGER_TAKE=23,
        INTEGER_NORMALIZE=24, INTEGER_ALIGN=25, SETTLE=26, PRODUCT_NORMALIZE=27, ROUND=28,
        RANGE=29, GRADUAL=30, DONE=31,
        E_START=32, E_TERM=33, E_REDUCE=34, E_NORMALIZE=35, E_SHORT=36, E_PRODUCT_LOAD=37,
        E_QSHIFT=38, E_LINEAR=39, E_LSHIFT=40, E_DENOM=41, E_TAKE=42, E_ALIGN=43,
        E_COPY=44, E_SHIFT=45, E_ADD=46, E_FINAL=47,
        T_START=48, T_TERM=49, T_REDUCE=50, T_ALIGN=51, T_SHIFT=52, T_INC=53, T_TIMES8=54, T_X=55,
        T_SEED=56, T_TRIPLE=57, T_QUAD=58, T_SWAP=59, T_ROT=60, T_DY=61, T_DX=62, T_NEWX=63,
        T_ROTATE3=64, T_DOX=65, T_ADDY=66, T_FIXY=67, T_PACK=68,
        // FPATAN: every state from P_START on.
        P_START=69, P_QSHIFT=70, P_MULC=71, P_SQSHIFT=72, P_TRUNC=73, P_N1=74, P_N2=75, P_N3=76,
        P_N4=77, P_MULR=78, P_DIVPRE=79, P_DIVIDE=80, P_CMP2R=81, P_REM=82, P_CMPN=83, P_NORM=84,
        P_LIM1=85, P_LIM2=86, P_LIM3=87, P_SEL0=88, P_SEL1=89, P_SEL2=90, P_SELECT=91, P_LOSS=92,
        P_DIV3=93, P_PLOAD=94, P_PSHIFT=95, P_PACK=96, P_FIX=97, P_DONE=98,
        P_VY=99, P_VLOAD=100, P_VALIGN=101, P_VTEST=102, P_VSHIFT=103, P_VU1=104, P_VU2=105,
        P_VU3=106, P_VU4=107, P_VU5=108, P_RDIVIDE=109, P_RTAKE=110, P_RM=111, P_RLOAD=112,
        P_RPACK=113, P_AINIT=114, P_ATERM=115, P_ACC=116, P_ANORM=117, P_RSHIFT=118, P_ROUND=119,
        P_EQLOAD=120, P_EQTAKE=121;
    localparam [63:0] ROOT2=64'hb504f333f9de6484;
    localparam [78:0] ONE_PLUS_LIMIT=79'h3ffd95f619980c4336f7;
    localparam [1:0] SQUARED=0, SCALED=1, FINAL=2, QUADRATIC=3;
    // F2XM1: log2(e) in Q66 for the denominator, the 64-bit log2(e) of the
    // tiny path and the 34 leading bits of the quadratic coefficient.
    localparam [66:0] LOG2E=67'h5c551d94ae0bf85de, LOG2E_SHORT={64'hb8aa3b295c17f0bb,3'd0};
    localparam [33:0] QUADRATIC_K=34'h3b2607fd4;
    localparam [78:0] EXPONENTIAL_LIMIT=79'h3ffe8000000000000000;
    localparam [78:0] TANGENT_LIMIT=79'h3ffec90fdaa22168c234;

    // Request decoding.
    wire [14:0] x_bias=request_x[78:64], y_bias=request_y[78:64];
    wire x_zero=request_x[78:0]==0, y_zero=request_y[78:0]==0;
    wire x_normal=request_x[63] && x_bias!=0 && x_bias!=15'h7fff;
    wire y_normal=request_y[63] && y_bias!=0 && y_bias!=15'h7fff;
    wire logarithm=!request_exponential && !request_tangent;
    wire power_two=logarithm && !request_one_plus && request_x[62:0]==0;
    wire root_two=logarithm && !request_one_plus && request_x[63:0]==ROOT2;
    wire above_root=request_x[63:0]>=ROOT2;
    // log2(X) is k or k+1/2: the fraction is not evaluated.
    wire direct=power_two || root_two;
    wire below=request_one_plus ? request_x[79] : above_root;
    wire admitted=request_tangent ? x_zero || (x_normal && !request_x[79] && request_x[78:0]<=TANGENT_LIMIT) :
        request_precision!=1 && (request_exponential ?
        x_zero || (x_normal && !request_x[79] && request_x[78:0]<=EXPONENTIAL_LIMIT) :
        (y_normal || y_zero) && (request_one_plus ?
        x_zero || (x_normal && request_x[78:0]<=ONE_PLUS_LIMIT) : x_normal && !request_x[79]));
    // Below 2^-63 F2XM1 is X/log2(e) rounded like FYL2X.
    wire tiny=x_bias<15'd16320;
    wire signed [16:0] x_exponent=$signed({2'b00,x_bias})-17'sd16383;
    wire [16:0] whole=x_exponent+{16'd0,above_root && !root_two};
    // Twice |k|, or twice |k+1/2| at the root of two.
    wire [16:0] doubled={whole[15:0],root_two};
    wire [15:0] count=doubled[16] ? 16'(-doubled) : doubled[15:0];
    wire zero_log=request_one_plus ? x_zero : power_two && count==0;
    wire zero_result=request_exponential || request_tangent ? x_zero : zero_log || y_zero;
    wire subtract=whole[16]^above_root;
    wire sign=request_exponential || request_tangent ? request_x[79] : request_y[79]^(request_one_plus ? request_x[79] : x_exponent[16]);

    reg [6:0] state;
    reg [1:0] product_kind;
    reg [69:0] a;
    reg [67:0] b, q;
    reg signed [16:0] exponent;
    reg signed [7:0] steps;
    reg [13:0] taken;
    // FPTAN: the angle reduction decisions, one per rotation.
    reg [15:0] turns;
    reg [3:0] factor;
    reg reciprocal_done, factored, first_step, lost, inexact, increased, carried, gradual;
    reg unsupported, overflow, underflow, infinite, largest;
    // The general F2XM1 path rounds half up to 64 bits whatever PC and RC say;
    // FPTAN truncates its pair to 64 bits.
    reg general;
    // FPATAN: M holds the 67-bit quotient Y/X, or the shifted Y while vectoring.
    // B is the denominator, or X while vectoring; turns marks the angles taken.
    reg [66:0] m;
    reg raw_shift, rotation, lower, negative, left_negative, need_lower;
    reg greater_n, remainder_nonzero, double_within, shifted_out, raw_shift_loss;
    reg [1:0] small_remainder;
    // Set while an FPATAN request is served. The state is only ever compared
    // for equality, so that synthesis keeps it as a state machine.
    reg arctangent;
    wire [1:0] precision=general ? 2'd3 : request_precision;
    wire [1:0] rounding=general ? 2'd0 : request_rounding;

    // Fitted E8087 reduction constants, confirmed by the measured words.
    function automatic [66:0] constant(input [3:0] k);
        case(k)
            4'd2:constant=67'h5269e12f346e2bf93;
            4'd3:constant=67'h570068e7ef5a1e7e9;
            4'd4:constant=67'h598fdbeb244c59f34;
            4'd5:constant=67'h5aeb4dd63bf61cc4e;
            4'd6:constant=67'h5b9e5a170b48a629c;
            4'd7:constant=67'h5bf942dbbc2145fe4;
            4'd8:constant=67'h5c2711b5eab1dd2b8;
            4'd9:constant=67'h5c3e0ffc29d59318f;
            4'd10:constant=67'h5c4994dd0fd1507ec;
            4'd11:constant=67'h5c4f58bde55f0c2be;
            4'd12:constant=67'h5c523b0a86ff22385;
            4'd13:constant=67'h5c53ac47e94d8dd53;
            4'd14:constant=67'h5c5464ec5f4d74ca4;
            4'd15:constant=67'h5c54c1400b92b919c;
            default:constant={64'h8a7fac5f0511f48d,3'd0}; // 3/(4 ln 2)
        endcase
    endfunction

    // floor67 of atan(2^-i) scaled by 2^i, with the E8087 offsets.
    function automatic [66:0] angle(input [3:0] i);
        case(i)
            4'd0:angle=67'h6487ed5110b4611a6;
            4'd1:angle=67'h76b19c1586ed3da2c;
            4'd2:angle=67'h7d6dd7e4b203758ab;
            4'd3:angle=67'h7f56ea6ab0bdb7196;
            4'd4:angle=67'h7fd56edcb3f7a71b6;
            4'd5:angle=67'h7ff556eea5d892a14;
            4'd6:angle=67'h7ffd556eedca6addf;
            4'd7:angle=67'h7fff5556eeea5cb40;
            4'd8:angle=67'h7fffd5556eeedca5e;
            4'd9:angle=67'h7ffff55556eeeea5d;
            4'd10:angle=67'h7ffffd55556eeeedd;
            4'd11:angle=67'h7fffff555556eeeef;
            4'd12:angle=67'h7fffffd555556eeef;
            4'd13:angle=67'h7ffffff5555556eef;
            4'd14:angle=67'h7ffffffd5555556ef;
            default:angle=67'h7fffffff55555556f;
        endcase
    endfunction

    // Rounding decision on the 67-bit word: an exact half goes up.
    wire guard=precision==0 ? a[42] : precision==2 ? a[13] : a[2];
    wire low_bits=(|a[1:0]) || (precision!=3 && (|a[12:2])) || (precision==0 && (|a[41:13]));
    wire tail=guard || low_bits;
    wire directed=rounding[1]^rounding[0];
    wire away=rounding==0 ? guard : directed && rounding[0]==sign && tail;
    wire retained_low=precision==0 ? a[43] : precision==2 ? a[14] : a[3];

    // The shared adder.
    reg gate_a, invert_a, gate_b, invert_b, carry_in;
    wire [69:0] round_unit={26'd0,state==ROUND && away && precision==0,28'd0,
        state==ROUND && away && precision==2,10'd0,state==ROUND && away && precision==3,3'd0};
    // FPATAN adds M instead of B, under a mask, and small signed constants.
    reg select_m, clear_m0, clear_m2, m_window;
    reg signed [7:0] loss_constant;
    // Small constants of the loss: k1=quotient+inc1, k2=2*quotient+drc.
    wire inc1=(rotation && m[0]) ? greater_n : remainder_nonzero;
    wire [1:0] drc=!remainder_nonzero ? 2'd0 : double_within ? 2'd1 : 2'd2;
    wire [2:0] te=raw_shift ? {m[2:1],1'b0} : m[2:0];
    wire [1:0] off=raw_shift ? {m[1],1'b0} : {1'b0,m[0]};
    wire signed [7:0] te3=$signed({3'd0,te,1'b0})+$signed({5'd0,te});
    wire signed [7:0] c1=$signed({7'd0,inc1})+$signed({6'd0,off})-te3;
    wire signed [7:0] c2=$signed({6'd0,drc})+$signed({5'd0,off,1'b0})-(te3<<<1)-8'sd12;
    // The window keeps bits 37..3; clear_m2 and clear_m0 drop one bit each.
    wire [66:0] m_mask={{29{!m_window}},{35{1'b1}},!(m_window || clear_m2),!m_window,!(m_window || clear_m0)};
    wire [69:0] operand=select_m ? {3'd0,m & m_mask} : {2'd0,b};
    wire [69:0] fixed=round_unit | {3'd0,{2{state==DIVISOR || state==T_X || state==P_N3 || state==P_CMPN}},65'd0} |
        {{62{loss_constant[7]}},loss_constant};
    wire [69:0] left=({70{gate_a}} & a)^{70{invert_a}};
    wire [69:0] right=(({70{gate_b}} & operand)^{70{invert_b}}) | fixed;
    wire [69:0] sum=left+right+{69'd0,carry_in};
    wire small_bit=a[raw_shift_loss ? 39 : 36];
    wire small_take={small_remainder,small_bit}>=3'd3;
    wire accept=state==OFFSET || (state==DIVIDE ? !sum[69] : state==REDUCE && sum[67]) ||
        (state==E_REDUCE && factor!=1 && !sum[69]) || (state==T_REDUCE && !sum[69]) ||
        ((state==P_DIVIDE || state==P_VTEST || state==P_RDIVIDE) && !sum[67]) || (state==P_DIV3 && small_take);
    // The FPATAN divisions take the next dividend bit from the top of Q.
    wire low_bit=(state==P_DIVPRE || state==P_DIVIDE || state==P_ANORM) && q[67];
    wire [5:0] square_shift=rotation ? 6'd0 : 6'(6'd32-{exponent[4:0],1'b0}-{5'd0,raw_shift});
    // Only the first accepted factor may keep the extra low bit.
    wire drop_low=state==REDUCE && (taken!=0 || a[67] || factor==15);
    wire [66:0] selected=accept ? {sum[66:1],sum[0] && !drop_low} : a[66:0];

    wire in_range=exponent>=-17'sd15 && exponent<=-17'sd2;
    wire use_factors=reciprocal_done ? factored : in_range;
    // Below one the offset needs no reciprocal before the odd series.
    wire folded=below || reciprocal_done;
    // Beyond 70 places only the sticky of the reciprocal survives.
    wire signed [7:0] distance=exponent<-17'sd70 ? 8'sd70 : 8'(-exponent);
    // A rounding carry out of exponent zero already gives a normal number.
    wire to_gradual=request_underflow_mask && (exponent[16] || (exponent==0 && !a[67]));

    // FPTAN rotation i: Y keeps exponent E. X' = X - Y*2^(E-i) and
    // Y' = Y*2^(E-N) + X*2^(-N-i), with N = max(E,-i), each shift a floor.
    wire signed [16:0] index=$signed({13'd0,factor});
    wire signed [16:0] anchor=exponent>-index ? exponent : -index;
    wire turn=turns[factor];
    wire running=steps!=0;

    localparam [2:0] HOLD=0, SUM=1, HALF=2, DOUBLE=3, TAKE_Q=4, QUOTIENT=5, STICKY_Q=6, CHOP=7;
    reg [2:0] a_op;
    reg jam;
    wire last=steps==0;
    wire aligned=exponent==17'(steps);
    always @* begin
        a_op=HOLD;jam=0;gate_a=1;invert_a=0;gate_b=0;invert_b=0;carry_in=0;
        select_m=0;clear_m0=0;clear_m2=0;m_window=0;loss_constant=0;
        case(state)
            OFFSET:begin
                gate_a=0;gate_b=1;invert_b=below && !request_one_plus;carry_in=invert_b;
                a_op=request_one_plus ? SUM : DOUBLE;
            end
            NORMALIZE,PRODUCT_NORMALIZE,INTEGER_NORMALIZE:a_op=!a[66] ? DOUBLE :
                state==NORMALIZE && folded && use_factors && exponent==-17'sd2 ? DOUBLE :
                state==INTEGER_NORMALIZE && !direct ? TAKE_Q : HOLD;
            DIVIDE:begin gate_b=1;invert_b=1;carry_in=1;a_op=DOUBLE;end
            TAKE_RECIPROCAL,DIVIDE_LOAD:a_op=TAKE_Q;
            REDUCE:begin gate_b=1;a_op=last ? DOUBLE : HOLD;end
            REDUCE_END:a_op=HALF;
            MULTIPLY:begin gate_a=!first_step;gate_b=q[0];a_op=HALF;end
            SQUARE_ALIGN:if(last)begin gate_b=1;invert_a=1;carry_in=1;a_op=SUM;end else a_op=HALF;
            CORRECTION:a_op=last ? HOLD : HALF;
            HALF_CORRECTION:begin carry_in=1;a_op=HALF;end
            DIVISOR_SUM:begin gate_b=1;a_op=SUM;end
            DIVISOR:begin invert_a=1;carry_in=1;a_op=SUM;end
            SCALE_TAKE:a_op=DOUBLE;
            TERM_ADD:begin gate_b=taken[0];a_op=taken[13:1]==0 ? SUM : HALF;end
            INTEGER_TAKE:begin gate_a=0;gate_b=1;a_op=SUM;end
            INTEGER_ALIGN:if(aligned)begin gate_b=1;invert_a=subtract;carry_in=subtract;a_op=SUM;end
                else begin jam=1;a_op=HALF;end
            SETTLE:a_op=a[67] ? HALF : !a[66] ? DOUBLE : HOLD;
            ROUND:a_op=SUM;
            RANGE:a_op=to_gradual ? TAKE_Q : a[67] ? HALF : HOLD;
            GRADUAL:begin jam=1;a_op=exponent==17'sd1 ? HOLD : HALF;end
            E_START:begin gate_a=0;gate_b=1;a_op=SUM;end
            E_REDUCE:begin gate_b=1;invert_b=1;carry_in=1;
                a_op=factor!=15 ? DOUBLE : accept ? SUM : HOLD;end
            E_NORMALIZE:a_op=!a[66] && exponent!=-17'sd82 ? DOUBLE : HOLD;
            E_SHORT:begin gate_a=!first_step;gate_b=QUADRATIC_K[6'(6'd33-6'(steps))];a_op=HALF;end
            E_QSHIFT,E_LSHIFT,E_ALIGN:a_op=state==E_ALIGN && exponent==-17'sd15 ? HOLD : HALF;
            E_LINEAR:begin invert_a=1;gate_b=1;carry_in=!lost;a_op=SUM;end
            E_DENOM:begin invert_a=1;gate_b=1;carry_in=1;a_op=SUM;end
            E_TAKE:a_op=general ? QUOTIENT : STICKY_Q;
            E_COPY:a_op=taken[0] ? HOLD : HALF;
            E_ADD:begin gate_b=1;a_op=CHOP;end
            E_FINAL:a_op=a[66] ? HOLD : DOUBLE;
            T_START,T_SEED,T_ROTATE3:begin gate_a=0;gate_b=1;a_op=SUM;end
            T_REDUCE:begin gate_b=1;invert_b=1;carry_in=1;
                a_op=factor!=15 ? DOUBLE : accept ? SUM : HOLD;end
            T_ALIGN,T_SHIFT:a_op=HALF;
            T_INC:begin carry_in=1;a_op=SUM;end
            T_TIMES8,T_QUAD:a_op=DOUBLE;
            T_X:begin invert_a=1;carry_in=1;a_op=SUM;end
            T_TRIPLE,T_ADDY:begin gate_b=1;a_op=SUM;end
            T_ROT:a_op=turn ? TAKE_Q : HOLD;
            T_DY,T_DX,T_DOX:a_op=running ? HALF : HOLD;
            T_NEWX:begin invert_a=1;gate_b=1;carry_in=1;a_op=SUM;end
            T_FIXY:a_op=a[67] ? HALF : HOLD;
            T_PACK:a_op=a[67] ? HALF : !a[66] ? DOUBLE : HOLD;
            P_START,P_PLOAD,P_RLOAD:begin
                gate_a=0;gate_b=1;select_m=1;clear_m2=state==P_PLOAD && lower;a_op=SUM;
            end
            P_QSHIFT,P_SQSHIFT:a_op=running ? HALF : HOLD;
            P_MULC,P_MULR:begin gate_a=!first_step;gate_b=q[0];select_m=1;clear_m0=raw_shift;a_op=HALF;end
            // A[63:29]: four places left drop the bits above 63, then 33 right.
            P_TRUNC:a_op=steps>=8'sd33 ? DOUBLE : HALF;
            P_N1,P_SEL2,P_AINIT,P_DIVPRE,P_DIV3:a_op=DOUBLE;
            P_N2:begin gate_b=1;a_op=SUM;end
            P_N3,P_SEL1,P_VLOAD,P_VU1,P_EQTAKE:begin gate_a=0;gate_b=1;a_op=SUM;end
            P_DIVIDE,P_VTEST,P_RDIVIDE:begin gate_b=1;invert_b=1;carry_in=1;a_op=DOUBLE;end
            P_CMP2R:begin invert_a=1;gate_b=1;carry_in=1;end             // D-2r
            P_REM,P_PSHIFT,P_RSHIFT:a_op=HALF;
            P_CMPN:begin gate_b=1;invert_b=1;a_op=TAKE_Q;end             // r-n-1
            P_NORM:begin loss_constant=c1;a_op=SUM;end
            P_LIM1,P_LIM2:begin gate_b=1;select_m=1;m_window=1;invert_b=1;carry_in=1;a_op=SUM;end
            P_LIM3:begin gate_b=1;select_m=1;m_window=1;invert_b=1;end   // minus one more
            P_SEL0:begin gate_a=0;a_op=SUM;end
            P_SELECT:begin
                loss_constant=rotation ? 8'sd2+$signed({7'd0,inc1})+$signed({7'd0,m[0]}) :
                    need_lower ? c2 : c1-8'sd12;
                a_op=SUM;
            end
            P_LOSS:begin
                if(negative)begin invert_a=1;carry_in=1;end else loss_constant=8'sd23;
                a_op=SUM;
            end
            P_PACK:begin
                // With raw Y<X, no lower grid and a negative loss, the word is Q67 itself.
                if(!(raw_shift && !lower && negative))begin gate_b=1;invert_b=!negative;carry_in=!negative;end
                a_op=SUM;
            end
            P_FIX:a_op=a[64] ? HALF : HOLD;
            P_VALIGN:a_op=running ? HALF : shifted_out ? DOUBLE : HOLD;
            P_VU2:begin gate_b=1;select_m=1;carry_in=a[64] ? m[0] : shifted_out;a_op=SUM;end
            // Keep 65 bits of X+Y: three places left, three right.
            P_VU3:a_op=steps>=8'sd3 ? DOUBLE : HALF;
            P_VU4:begin invert_b=a[0] && a[64];a_op=SUM;end              // clear bit 0 under bit 64
            P_VU5,P_RTAKE:a_op=TAKE_Q;
            P_RPACK:begin gate_b=1;invert_b=1;carry_in=1;a_op=SUM;end
            P_ACC:begin gate_b=turn;a_op=HALF;end
            P_ANORM:a_op=!a[66] && running ? DOUBLE : HOLD;
            P_ROUND:begin carry_in=a[0];a_op=HALF;end
            default:;
        endcase
    end

    // B also takes the operands and the constants.
    wire [66:0] bus=state==IDLE || state==P_VLOAD ? {request_x[63] && (request_exponential || request_one_plus || above_root || request_tangent || state==P_VLOAD),request_x[62:0],3'd0} :
        state==SETTLE || state==P_VY ? {request_y[63:0],3'd0} :
        state==INTEGER ? {count,51'd0} : request_tangent || arctangent ? angle(factor) : constant(state==SCALE ? 4'd0 : factor);
    reg signed [16:0] step_exponent;
    always @* begin
        step_exponent=0;
        case(state)
            NORMALIZE,PRODUCT_NORMALIZE:if(!a[66])step_exponent=-17'sd1;
            TERM_ADD:if(taken[13:1]!=0)step_exponent=17'sd1;
            INTEGER_ALIGN:if(!aligned)step_exponent=17'sd1;
            SETTLE:step_exponent=a[67] ? 17'sd1 : !a[66] ? -17'sd1 : $signed({2'd0,y_bias})+17'sd2;
            RANGE:if(a[67])step_exponent=17'sd1;
                else step_exponent=exponent[16] || exponent==0 ? 17'sd24576 : exponent>=17'sd32767 ? -17'sd24576 : 17'sd0;
            GRADUAL:step_exponent=exponent==17'sd1 ? -17'sd1 : 17'sd1;
            E_NORMALIZE:if(a_op==DOUBLE)step_exponent=-17'sd1;
            E_TAKE:if(!general && q[67])step_exponent=17'sd1;
            E_ALIGN:if(exponent!=-17'sd15)step_exponent=17'sd1;
            E_COPY:if(!taken[0])step_exponent=17'sd1;
            E_ADD:step_exponent=17'sd1;
            E_FINAL:step_exponent=a[66] ? 17'sd16383 : -17'sd1;
            T_FIXY:if(a[67])step_exponent=17'sd1;
            T_PACK:step_exponent=a[67] ? 17'sd1 : !a[66] ? -17'sd1 : 17'sd16383;
            P_PACK:if(lower)step_exponent=-17'sd1;
            P_FIX:if(a[64])step_exponent=17'sd1;
            P_ANORM:if(a_op==DOUBLE)step_exponent=-17'sd1;
            default:;
        endcase
    end

    assign request_ready=!initialize && step_enable && state==IDLE;
    assign response_valid=!initialize && state==DONE;
    assign arctangent_ready=state==IDLE;
    assign arctangent_response_valid=state==P_DONE;
    assign arctangent_working=arctangent && state!=IDLE && state!=P_DONE;
    assign arctangent_data={1'b0,exponent[14:0],a[63:0]};
    always @(posedge clk) begin
        if(initialize)state<=IDLE;
        else if(step_enable || (state==DONE && response_ready))begin
            case(a_op)
                SUM:a<=sum;
                HALF:a<={1'b0,sum[69:2],sum[1] | (jam && sum[0])};
                DOUBLE:a<={2'd0,selected,low_bit};
                TAKE_Q:a<={2'd0,q};
                // The general quotient keeps 66 bits; the tiny one jams the remainder.
                QUOTIENT:a<={3'd0,q[66:1],q[0] && !q[66]};
                STICKY_Q:a<={3'd0,q[67] ? {q[67:2],q[1] | q[0] | (|a)} : {q[66:1],q[0] | (|a)}};
                // Keep 66 significant bits of the sum, then halve: the next factor's scale.
                CHOP:a<={1'b0,sum[69:2],sum[1] && !sum[67]};
                default:;
            endcase
            exponent<=exponent+step_exponent;
            steps<=steps-8'sd1;
            first_step<=0;
            case(state)
                IDLE:if(request_valid)begin
                    unsupported<=!admitted;arctangent<=0;
                    inexact<=request_exponential || request_one_plus ? !x_zero : !y_zero || !power_two || count==0;
                    increased<=0;overflow<=0;underflow<=0;infinite<=0;largest<=0;gradual<=0;
                    reciprocal_done<=0;taken<=0;
                    general<=(request_exponential && !tiny) || request_tangent;
                    b<={1'b0,bus};
                    exponent<=request_exponential ? (tiny ? $signed({2'd0,x_bias})-17'sd1 : x_exponent) :
                        request_one_plus || request_tangent ? x_exponent : above_root ? -17'sd2 : -17'sd1;
                    state<=!admitted || zero_result ? DONE : request_tangent ? T_START :
                        request_exponential ? E_START : direct ? INTEGER : OFFSET;
                end else if(ENABLE_ARCTANGENT && arctangent_valid)begin
                    rotation<=ENABLE_VECTORING && arctangent_vectoring;arctangent<=1;
                    if(ENABLE_EQUAL && arctangent_equal)begin
                        // atan(1) from the angle table, rounded to 64 bits.
                        factor<=4'd0;exponent<=17'sd16382;state<=P_EQLOAD;
                    end else if(ENABLE_VECTORING && arctangent_vectoring)begin
                        factor<=arctangent_raw_gap+{3'd0,arctangent_shift};
                        turns<=0;raw_shift<=0;shifted_out<=arctangent_shift;state<=P_VY;
                    end else begin
                        m<=arctangent_q67;raw_shift<=arctangent_shift;
                        exponent<=17'sd16383-$signed({11'd0,arctangent_gap});state<=P_START;
                    end
                end
                OFFSET:state<=NORMALIZE;
                NORMALIZE:if(a[66])begin
                    b<=a[67:0];
                    steps<=distance;
                    factor<=exponent==-17'sd2 ? 4'd2 : 4'(-exponent-17'sd1);
                    if(!folded)factored<=in_range;
                    state<=!folded ? JAM : use_factors ? REDUCE_LOAD : SQUARE;
                end
                JAM:if(last)begin
                    b[66]<=1;steps<=8'sd66;state<=DIVIDE;
                end else b<={1'b0,b[67:2],b[1] | b[0]};
                DIVIDE:begin
                    q<={q[66:0],accept};
                    if(last)state<=request_exponential ? E_TAKE : folded ? SCALE : TAKE_RECIPROCAL;
                end
                TAKE_RECIPROCAL:begin
                    a[67]<=0; // left over from the numerator
                    reciprocal_done<=1;state<=NORMALIZE;
                end
                REDUCE_LOAD:begin b<=a[67:0];steps<={4'd0,factor};state<=REDUCE;end
                REDUCE:if(last)begin
                    taken<={taken[12:0],accept};
                    factor<=factor+4'd1;
                    state<=factor==15 ? REDUCE_END : REDUCE_LOAD;
                end else b<=b>>1;
                REDUCE_END:begin exponent<=-17'sd16;state<=SQUARE;end
                SQUARE:begin
                    b<=a[67:0];q<=a[67:0];
                    product_kind<=SQUARED;first_step<=1;steps<=8'sd66;state<=MULTIPLY;
                end
                MULTIPLY:begin
                    // Rotating keeps the multiplier for the quadratic term of F2XM1.
                    q<={q[0],q[67:1]};
                    lost<=(lost && !first_step) || sum[0];
                    if(last)begin
                        // FPTAN keeps the square shifted by 96, or by 64+2k below 2^-16 (67 here).
                        steps<=request_tangent ? (exponent<-17'sd16 ? 8'(-17'sd4-(exponent<<<1)) : 8'sd28) :
                            product_kind==QUADRATIC ? 8'(17'sd1-exponent) : distance;
                        state<=request_tangent ? T_SHIFT : product_kind==SQUARED ? SQUARE_ALIGN : product_kind==SCALED ? SCALE_TAKE :
                            product_kind==QUADRATIC ? E_QSHIFT : PRODUCT_NORMALIZE;
                    end
                end
                SQUARE_ALIGN:if(last)state<=NUMERATOR;
                NUMERATOR:begin q<=a[67:0];steps<=distance;state<=CORRECTION;end
                CORRECTION:if(last)state<=HALF_CORRECTION;else b<=b>>1;
                HALF_CORRECTION:state<=DIVISOR_SUM;
                DIVISOR_SUM:state<=DIVISOR;
                DIVISOR:state<=DIVIDE_LOAD;
                DIVIDE_LOAD:begin b<=a[67:0];steps<=8'sd66;state<=DIVIDE;end
                SCALE:begin
                    b<={1'b0,bus};
                    product_kind<=SCALED;first_step<=1;steps<=8'sd66;state<=MULTIPLY;
                end
                SCALE_TAKE:begin factor<=4'd15;state<=taken!=0 ? TERM_LOAD : INTEGER;end
                TERM_LOAD:begin b<={1'b0,bus};state<=TERM_ADD;end
                TERM_ADD:begin
                    taken<=taken>>1;factor<=factor-4'd1;
                    state<=taken[13:1]==0 ? INTEGER : TERM_LOAD;
                end
                INTEGER:begin
                    q<=a[67:0];b<={1'b0,bus};steps<=8'sd13;
                    state<=request_one_plus || count==0 ? SETTLE : INTEGER_TAKE;
                end
                INTEGER_TAKE:begin steps<=8'sd13;state<=INTEGER_NORMALIZE;end
                INTEGER_NORMALIZE:if(a[66])begin
                    b<=a[67:0];steps<=steps;
                    if(direct)exponent<=17'(steps);
                    state<=direct ? SETTLE : INTEGER_ALIGN;
                end
                INTEGER_ALIGN:begin steps<=steps;if(aligned)state<=SETTLE;end
                SETTLE:if(a[67:66]==2'b01)begin
                    q<=a[67:0];b<={1'b0,bus};
                    product_kind<=FINAL;first_step<=1;steps<=8'sd66;state<=MULTIPLY;
                end
                PRODUCT_NORMALIZE:if(a[66])state<=ROUND;
                ROUND:begin
                    q<=a[67:0];
                    increased<=away && !general && !(gradual && carried);
                    if(!gradual)begin carried<=away;inexact<=!direct || tail;end
                    state<=gradual ? DONE : RANGE;
                end
                RANGE:if(to_gradual)begin
                    gradual<=1;underflow<=!directed;
                    exponent<=exponent<-17'sd66 ? -17'sd66 : exponent;
                    state<=GRADUAL;
                end else if(!a[67])begin
                    underflow<=exponent[16] || exponent==0;
                    if(exponent>=17'sd32767)begin
                        overflow<=!request_overflow_mask || !directed;
                        infinite<=request_overflow_mask && (!directed || request_rounding[0]==sign);
                        largest<=request_overflow_mask && directed && request_rounding[0]!=sign;
                    end
                    state<=DONE;
                end
                GRADUAL:begin
                    if(exponent==17'sd1)state<=ROUND;
                    else carried<=carried && retained_low;
                end
                // F2XM1 from 2^-63 to 1/2: reduce by log2(1+2^-k), divide
                // r/(log2e-r/2+K*short(r)*r), then multiply back by 1+2^-k.
                E_START:if(tiny)begin
                    b<={1'b0,LOG2E_SHORT};steps<=8'sd67;state<=DIVIDE;
                end else if(exponent< -17'sd15)state<=E_NORMALIZE;
                else begin
                    factor<=4'(-exponent);exponent<=-17'sd15;state<=E_TERM;
                end
                E_TERM:begin b<={1'b0,constant(factor)};state<=E_REDUCE;end
                E_REDUCE:begin
                    taken<={taken[12:0],accept};factor<=factor+4'd1;
                    state<=factor==15 ? E_NORMALIZE : E_TERM;
                end
                E_NORMALIZE:if(a[66] || exponent==-17'sd82)begin
                    q<=a[67:0];b<={a[66:33],34'd0};
                    first_step<=1;steps<=8'sd33;state<=E_SHORT;
                end
                E_SHORT:if(last)state<=E_PRODUCT_LOAD;
                E_PRODUCT_LOAD:begin
                    b<=a[67:0];product_kind<=QUADRATIC;first_step<=1;steps<=8'sd67;state<=MULTIPLY;
                end
                E_QSHIFT:begin
                    lost<=lost || sum[0];
                    if(last)begin b<=q;state<=E_LINEAR;end
                end
                E_LINEAR:begin steps<=8'(-exponent);state<=E_LSHIFT;end
                E_LSHIFT:if(last)begin b<={1'b0,LOG2E};state<=E_DENOM;end
                E_DENOM:state<=DIVIDE_LOAD;
                E_TAKE:begin factor<=4'd15;state<=!general ? ROUND : taken!=0 ? E_ALIGN : E_FINAL;end
                E_ALIGN:if(exponent==-17'sd15)state<=E_COPY;
                E_COPY:if(taken[0])begin
                    b<=a[67:0];steps<=8'({4'd0,factor})-8'sd1;state<=E_SHIFT;
                end else begin taken<=taken>>1;factor<=factor-4'd1;end
                // B = 2^66 | (A >> k): floor67(1+y) at the scale of factor k.
                E_SHIFT:begin
                    b<=last ? {2'b01,b[66:1]} : b>>1;
                    if(last)state<=E_ADD;
                end
                E_ADD:begin
                    taken<=taken>>1;factor<=factor-4'd1;
                    state<=taken[13:1]==0 ? E_FINAL : E_COPY;
                end
                E_FINAL:if(a[66])state<=ROUND;
                // FPTAN, as E8087 computes it and the chip confirmed. Below 2^-63 the pair is
                // (1, X); from 2^-63 to 2^-17 it is (1.5-x^2/2, 1.5x) and above, 16 table
                // reductions are undone by rotations from (1.5-f^2/2, 1.5f).
                T_START:begin
                    turns<=0;
                    if(tiny)begin b<=68'd1<<66;state<=T_PACK;end
                    else if(exponent<-17'sd16)begin steps<=8'sd2;state<=T_ALIGN;end
                    else begin factor<=4'(-exponent-17'sd1);state<=T_TERM;end
                end
                T_TERM:begin b<={1'b0,bus};state<=T_REDUCE;end
                T_REDUCE:begin
                    turns[factor]<=accept;factor<=factor+4'd1;
                    if(factor==15)begin steps<=8'sd2;state<=T_ALIGN;end else state<=T_TERM;
                end
                T_ALIGN:if(last)state<=SQUARE;
                T_SHIFT:if(last)state<=T_INC;
                T_INC:begin steps<=8'sd2;state<=T_TIMES8;end
                T_TIMES8:if(last)state<=T_X;
                T_X:state<=T_SEED;
                T_SEED:begin q<=a[67:0];steps<=8'sd1;state<=T_TRIPLE;end
                T_TRIPLE:if(last)begin steps<=8'sd1;state<=T_QUAD;end
                T_QUAD:if(last)state<=T_SWAP;
                // X stays in B and Y in Q; Y also stays in A between rotations.
                T_SWAP:begin
                    b<=q;q<=a[67:0];factor<=4'd15;
                    if(exponent>=-17'sd16)begin exponent<=-17'sd16;state<=T_ROT;end
                    else state<=T_PACK;
                end
                T_ROT:if(turn)begin
                    exponent<=anchor;steps<=8'(anchor-exponent);state<=T_DY;
                end else if(factor==0)state<=T_PACK;
                else factor<=factor-4'd1;
                T_DY:if(!running)begin q<=a[67:0];steps<=8'(index-exponent);state<=T_DX;end
                T_DX:if(!running)state<=T_NEWX;
                T_NEWX:state<=T_ROTATE3;
                T_ROTATE3:begin
                    b<=q;q<={1'b0,a[66:3],3'd0};steps<=8'(exponent+index);state<=T_DOX;
                end
                T_DOX:if(!running)state<=T_ADDY;
                T_ADDY:state<=T_FIXY;
                T_FIXY:begin
                    b<=q;q<=a[67] ? {1'b0,a[67:1]} : a[67:0];
                    if(factor==0)state<=T_PACK;else begin factor<=factor-4'd1;state<=T_ROT;end
                end
                T_PACK:if(!a[67] && a[66])state<=DONE;
                // FPATAN residue: Q67 times its leading bits, squared scale n, the
                // quotient of Q67*3n by 3*2^65+n, the loss and its third.
                P_START:begin steps<=8'sd33+8'({7'd0,raw_shift});state<=P_QSHIFT;end
                P_QSHIFT:if(!running)begin q<=a[67:0];first_step<=1;steps<=8'sd34;state<=P_MULC;end
                P_MULC:begin
                    q<={sum[0],q[67:1]};
                    if(last)begin steps<=8'({2'd0,square_shift});state<=P_SQSHIFT;end
                end
                P_SQSHIFT:if(!running)begin steps<=8'sd36;state<=P_TRUNC;end
                P_TRUNC:if(last)state<=P_N1;
                // B = 3*2^65 + n, and the multiplier becomes 3n.
                P_N1:begin b<=a[67:0];state<=P_N2;end
                P_N2:state<=P_N3;
                P_N3:begin q<=a[67:0];state<=P_N4;end
                P_N4:begin b<=a[67:0];first_step<=1;steps<=8'sd37;state<=P_MULR;end
                // The low half of the product enters Q from the top.
                P_MULR:begin
                    q<={sum[0],q[67:1]};
                    if(last)state<=P_DIVPRE;
                end
                P_DIVPRE:begin q<={q[66:0],1'b0};steps<=8'sd37;state<=P_DIVIDE;end
                P_DIVIDE:begin
                    q<={q[66:0],accept};
                    if(last)state<=P_CMP2R;
                end
                // A is twice the remainder here.
                P_CMP2R:begin double_within<=!sum[69];remainder_nonzero<=a!=0;state<=P_REM;end
                P_REM:state<=P_CMPN;
                P_CMPN:begin greater_n<=!sum[69];b<=q;state<=P_NORM;end
                P_NORM:begin left_negative<=sum[69];state<=P_LIM1;end
                P_LIM1:state<=P_LIM2;
                P_LIM2:state<=P_LIM3;
                P_LIM3:begin need_lower<=!sum[69] && !left_negative && m[65:38]==0;state<=P_SEL0;end
                // Q is cleared for the third of the loss; the quotient stays in B.
                P_SEL0:state<=P_SEL1;
                P_SEL1:begin q<=a[67:0];state<=!rotation && need_lower ? P_SEL2 : P_SELECT;end
                P_SEL2:state<=P_SELECT;
                P_SELECT:begin
                    negative<=sum[69];lower<=need_lower;small_remainder<=0;raw_shift_loss<=0;
                    steps<=8'sd36;state<=rotation ? P_DIV3 : P_LOSS;
                end
                P_LOSS:begin raw_shift_loss<=1;steps<=8'sd36;state<=P_DIV3;end
                // Restoring division by three of the 37 retained bits.
                P_DIV3:begin
                    small_remainder<=2'(small_take ? {small_remainder,small_bit}-3'd3 : {small_remainder,small_bit});
                    q<={q[66:0],accept};
                    if(last)state<=rotation ? P_RLOAD : P_PLOAD;
                end
                // The base word is M[66:3], or M[66:3]*2 on the lower grid.
                P_PLOAD:begin b<=q;steps<=lower ? 8'sd1 : 8'sd2;state<=P_PSHIFT;end
                P_PSHIFT:if(last)state<=P_PACK;
                P_PACK:state<=P_FIX;
                P_FIX:state<=P_DONE;
                P_DONE:if(arctangent_response_ready)state<=IDLE;
                // Vectoring: A is twice the remainder of Y, B is X.
                P_VY:begin b<={1'b0,bus};state<=P_VLOAD;end
                P_VLOAD:begin b<={1'b0,bus};steps<=8'sd3;state<=P_VALIGN;end
                P_VALIGN:if(running)b<=b>>1;else state<=P_VTEST;
                P_VTEST:if(accept)begin
                    m<={1'b0,a[65:0]};turns[factor]<=1;
                    steps<=factor==0 ? 8'sd127 : 8'({3'd0,factor,1'b0});state<=P_VSHIFT;
                end else if(factor==15)begin steps<=8'sd65;state<=P_RDIVIDE;end
                else factor<=factor+4'd1;
                // M = Y >> 2i, keeping the last bit shifted out.
                P_VSHIFT:if(running)begin m<=m>>1;shifted_out<=m[0];end else state<=P_VU1;
                // X += M: A goes to Q meanwhile.
                P_VU1:begin q<=a[67:0];state<=P_VU2;end
                P_VU2:begin steps<=8'sd5;state<=P_VU3;end
                P_VU3:if(last)state<=P_VU4;
                P_VU4:state<=P_VU5;
                P_VU5:begin
                    b<=a[67:0];
                    if(factor==15)begin steps<=8'sd65;state<=P_RDIVIDE;end
                    else begin factor<=factor+4'd1;state<=P_VTEST;end
                end
                // The quotient of the rotated pair becomes M and the residue follows.
                P_RDIVIDE:begin
                    q<={q[66:0],accept};
                    if(last)state<=P_RTAKE;
                end
                P_RTAKE:state<=P_RM;
                P_RM:begin m<={1'b0,a[65:0]};state<=P_START;end
                P_RLOAD:begin b<=q;state<=P_RPACK;end
                P_RPACK:state<=P_AINIT;
                // Twice the residue plus the angles taken, the angle of step i
                // shifted 15-i places: halving after each add leaves the sum
                // shifted right 15 places in A and its low bits in Q.
                P_AINIT:begin factor<=4'd15;state<=P_ATERM;end
                P_ATERM:begin b<={1'b0,bus};state<=P_ACC;end
                P_ACC:begin
                    q<={sum[0],q[67:1]};
                    if(factor==1)begin exponent<=17'sd16382;steps<=8'sd15;state<=P_ANORM;end
                    else begin factor<=factor-4'd1;state<=P_ATERM;end
                end
                P_ANORM:if(a_op==DOUBLE)q<={q[66:0],1'b0};
                    else begin steps<=8'sd1;state<=P_RSHIFT;end
                // A[66:3] + A[2]: two halvings, then (A + A[0]) / 2.
                P_RSHIFT:if(last)state<=P_ROUND;
                P_ROUND:state<=P_FIX;
                P_EQLOAD:begin b<={1'b0,bus};state<=P_EQTAKE;end
                P_EQTAKE:begin steps<=8'sd1;state<=P_RSHIFT;end
                DONE:if(response_ready)state<=IDLE;
                default:state<=IDLE;
            endcase
            // Without FPATAN its states have no way in; this lets synthesis drop them.
            if(!ENABLE_ARCTANGENT)case(state)
                P_START,P_QSHIFT,P_MULC,P_SQSHIFT,P_TRUNC,P_N1,P_N2,P_N3,P_N4,
                P_MULR,P_DIVPRE,P_DIVIDE,P_CMP2R,P_REM,P_CMPN,P_NORM,P_LIM1,P_LIM2,
                P_LIM3,P_SEL0,P_SEL1,P_SEL2,P_SELECT,P_LOSS,P_DIV3,P_PLOAD,P_PSHIFT,
                P_PACK,P_FIX,P_DONE,P_VY,P_VLOAD,P_VALIGN,P_VTEST,P_VSHIFT,P_VU1,
                P_VU2,P_VU3,P_VU4,P_VU5,P_RDIVIDE,P_RTAKE,P_RM,P_RLOAD,P_RPACK,
                P_AINIT,P_ATERM,P_ACC,P_ANORM,P_RSHIFT,P_ROUND,P_EQLOAD,P_EQTAKE:state<=IDLE;
                default:;
            endcase
        end
    end

    wire [63:0] significand=a[66:3] & {24'hffffff,{29{precision!=0}},{11{precision==3}}};
    assign response_unsupported=unsupported;
    assign response_data=zero_result ? {sign,79'd0} : infinite ? {sign,15'h7fff,64'h8000000000000000} :
        largest ? {sign,15'h7ffe,64'hffffffffffffffff} : {sign,exponent[14:0],significand};
    assign response_tag=zero_result || (gradual && significand==0) ? 2'd1 : infinite || gradual ? 2'd2 : 2'd0;
    assign response_exceptions={inexact,underflow,overflow,3'd0};
    assign response_second={16'h3fff,zero_result ? 64'h8000000000000000 : b[66:3]};
    assign response_magnitude_increased=increased;
endmodule
