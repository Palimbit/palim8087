// SPDX-License-Identifier: GPL-3.0-or-later
// Original-8087 destination conversion primitive; exception masks belong to
// the execution controller. PC does not reduce the destination precision.
`timescale 1ns/1ps
module palim8087_store_convert #(parameter bit EXPERIMENTAL_FBSTP_FRACTIONAL=1'b0, parameter bit SHARED_ROUND=1'b0) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [2:0] request_format, // i16/i32/i64/r32/r64/temp80/BCD
    input wire [79:0] request_data,
    input wire [1:0] request_tag, request_rounding,
    input wire request_overflow_mask,
    input wire request_underflow_mask,
    input wire request_invalid_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [5:0] response_exceptions,
    output reg response_unsupported,
    output reg response_magnitude_increased,
    output reg [6:0] response_cycles,
    output wire [71:0] round_request,
    input wire [67:0] round_response,
    output wire working
);
    localparam IDLE=2'd0,SHIFT=2'd1,ROUND=2'd2,BCD=2'd3;
    reg [1:0] state;
    reg pending,result_sign,integer_destination,underflowed,overflow_mask,underflow_mask;
    reg fractional_active;
    reg [2:0] format;
    reg [1:0] rounding;
    reg [66:0] magnitude;
    reg [6:0] shifts,elapsed;
    reg [10:0] exponent;
    wire signed [17:0] short_exponent=$signed({3'd0,request_data[78:64]})-18'sd16256;
    wire signed [17:0] long_exponent=$signed({3'd0,request_data[78:64]})-18'sd15360;
    wire signed [17:0] real_exponent=request_format==3 ? short_exponent : long_exponent;
    wire [14:0] integer_shift=15'd16446-request_data[78:64];
    wire [63:0] bcd_integer=request_data[63:0] >> integer_shift;
    wire bcd_fractional=|(request_data[63:0] & ((64'd1 << integer_shift)-64'd1));
    wire [14:0] bcd_exponent=request_data[78:64];
    // The measured converter also takes integers, and finds 10^18 itself.
    wire bcd_fraction_candidate=EXPERIMENTAL_FBSTP_FRACTIONAL && request_tag==0 && request_data[63]
        && bcd_exponent>0 && bcd_exponent<15'd16443;
    wire start_fraction=bcd_fraction_candidate && bcd_exponent>=15'd16382;
    wire fractional_valid,fractional_invalid,fractional_unsupported;
    wire [79:0] fractional_result;
    wire [6:0] fractional_cycles;
    generate if(EXPERIMENTAL_FBSTP_FRACTIONAL)begin:experimental_fraction
        wire unused_fractional_ready,unused_fractional_working;
        wire [5:0] integer_bits=6'(bcd_exponent-15'd16382);
        palim8087_fbstp_fractional converter(
            .clk(clk),.initialize(initialize),.step_enable(step_enable),
            .request_valid(request_valid && request_ready && request_format==6 && start_fraction),
            .request_ready(unused_fractional_ready),.request_significand(request_data[63:0]),
            .request_integer_bits(integer_bits),
            .request_sign(request_data[79]),.request_invalid_mask(request_invalid_mask),
            .response_valid(fractional_valid),.response_ready(fractional_active && step_enable),
            .response_data(fractional_result),.response_invalid(fractional_invalid),.response_unsupported(fractional_unsupported),
            .response_cycles(fractional_cycles),.working(unused_fractional_working));
    end else begin:no_experimental_fraction
        assign fractional_valid=0;
        assign fractional_invalid=0;
        assign fractional_unsupported=0;
        assign fractional_result=0;
        assign fractional_cycles=0;
    end endgenerate
    reg [59:0] bcd_binary;
    reg [71:0] bcd_digits;
    reg [5:0] bcd_iteration;
    reg [71:0] bcd_adjusted;
    wire [71:0] bcd_next={bcd_adjusted[70:0],bcd_binary[59]};
    integer digit;
    always_comb begin
        bcd_adjusted=bcd_digits;
        for(digit=0;digit<18;digit=digit+1)
            if(bcd_digits[digit*4+:4]>=4'd5)
                bcd_adjusted[digit*4+:4]=bcd_digits[digit*4+:4]+4'd3;
    end
    wire [63:0] rounded_significand;
    wire rounded_carry,rounded_inexact,rounded_increased,unused_round_unsupported;
    wire [1:0] round_precision=integer_destination ? 2'd3 : format==3 ? 2'd0 : 2'd2;
    wire [64:0] rounded_integer=rounded_carry ? {rounded_significand,1'b0} : {1'b0,rounded_significand};
    wire [64:0] limit=format==0 ? 65'd32768 : format==1 ? 65'd2147483648 : 65'h08000000000000000;
    wire integer_invalid=rounded_integer>limit || (!result_sign && rounded_integer==limit);
    wire [63:0] signed_integer=result_sign ? ~rounded_integer[63:0]+64'd1 : rounded_integer[63:0];
    wire [11:0] exponent_after={1'b0,exponent}+{11'd0,rounded_carry};
    wire real_overflow=exponent_after>=(format==3 ? 12'd255 : 12'd2047);
    wire overflow_infinity=rounding==0 || rounding==3 || (rounding==1 && result_sign) || (rounding==2 && !result_sign);
    assign request_ready=state==IDLE && !fractional_active && step_enable && !initialize && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign working=state!=IDLE || fractional_active;
    palim8087_round_port #(.SHARED(SHARED_ROUND)) round_result(
        .sign(result_sign),.significand_grs(magnitude),.precision_control(round_precision),
        .rounding_control(rounding),.significand(rounded_significand),.carry(rounded_carry),
        .inexact(rounded_inexact),.magnitude_increased(rounded_increased),.unsupported(unused_round_unsupported),
        .shared_request(round_request),.shared_response(round_response));
    function automatic [79:0] indefinite(input [2:0] fmt);
        case(fmt)
            0: indefinite=80'h00000000000000008000;
            1: indefinite=80'h00000000000080000000;
            2: indefinite=80'h00008000000000000000;
            3: indefinite=80'h000000000000ffc00000;
            4: indefinite=80'h0000fff8000000000000;
            default: indefinite=80'hffffc000000000000000;
        endcase
    endfunction
    always @(posedge clk) begin
        if(initialize)begin state<=IDLE;pending<=0;elapsed<=0;fractional_active<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                pending<=0;elapsed<=0;response_cycles<=0;response_data<=0;response_exceptions<=0;
                response_unsupported<=0;response_magnitude_increased<=0;
                format<=request_format;rounding<=request_rounding;result_sign<=request_data[79];
                overflow_mask<=request_overflow_mask;
                underflow_mask<=request_underflow_mask;
                integer_destination<=request_format<3;underflowed<=0;
                if(request_format>6)begin response_unsupported<=1;pending<=1;end
                else if(request_format==6)begin
                    // Intel July 1980 S-76 defines the indefinite prefix
                    // 79:64 as ones. The project uses zero for undefined 63:0.
                    if(request_tag==3 ||
                       (request_tag==2 && (request_data[78:64]==15'h7fff ||
                         (request_data[78:64]==0 && request_data[63:0]!=0))) ||
                       (request_tag==0 && request_data[78:64]!=0 && request_data[78:64]!=15'h7fff &&
                        (!request_data[63] || request_data[78:64]>=15'd16443 ||
                         (!EXPERIMENTAL_FBSTP_FRACTIONAL && request_data[78:64]>=15'd16383 &&
                          bcd_integer>64'd999999999999999999))))begin
                        response_exceptions<=1;response_data<=request_invalid_mask ? 80'hffff0000000000000000 : 80'd0;
                        pending<=1;
                    end else if(request_tag==1 && request_data[78:0]==0)begin
                        response_data<={request_data[79],79'd0};pending<=1;
                    end else if(bcd_fraction_candidate)begin
                        if(start_fraction)
                            fractional_active<=1;
                        else begin
                            response_data<={request_data[79],79'd0};pending<=1;
                        end
                    end else if(EXPERIMENTAL_FBSTP_FRACTIONAL || request_tag!=0 || !request_data[63] ||
                                request_data[78:64]<15'd16383 || request_data[78:64]>=15'd16443 ||
                                bcd_fractional)begin
                        response_unsupported<=1;pending<=1;
                    end else begin
                        bcd_binary<=bcd_integer[59:0];bcd_digits<=0;bcd_iteration<=0;state<=BCD;
                    end
                end
                else if(request_tag==3)begin
                    response_data<=indefinite(request_format);response_exceptions<=1;pending<=1;
                end else if(request_format==5)begin response_data<=request_data;pending<=1;end
                else if(request_format>=3 && request_tag==2)begin
                    // Original special-tag stores chop both fields, do not
                    // re-round or numerically rescale a denormal/NAN payload.
                    if(request_format==3)response_data<={48'd0,request_data[79],request_data[78:71],request_data[62:40]};
                    else response_data<={16'd0,request_data[79],request_data[78:68],request_data[62:11]};
                    pending<=1;
                end else if(request_tag==1)begin
                    if(request_format==3)response_data<={48'd0,request_data[79],31'd0};
                    else if(request_format==4)response_data<={16'd0,request_data[79],63'd0};
                    pending<=1;
                end else if(request_format<3)begin
                    if(request_tag==2 || !request_data[63] || request_data[78:64]==0 || request_data[78:64]>=16447)begin
                        response_data<=indefinite(request_format);response_exceptions<=1;pending<=1;
                    end else begin
                        magnitude<={request_data[63:0],3'd0};
                        shifts<=integer_shift>67 ? 7'd67 : integer_shift[6:0];state<=SHIFT;
                    end
                end else if(request_data[78:64]==15'h7fff || request_data[78:64]==0)begin
                    // Inconsistent raw payload/tag combinations are outside
                    // coverage until tag-versus-payload silicon tests exist.
                    response_unsupported<=1;pending<=1;
                end else if(!request_data[63] && real_exponent>=1)begin
                    response_data<=indefinite(request_format);response_exceptions<=1;pending<=1;
                end else begin
                    magnitude<={request_data[63:0],3'd0};state<=SHIFT;
                    if(real_exponent<1)begin
                        shifts<=(18'sd1-real_exponent)>67 ? 7'd67 : 7'(18'sd1-real_exponent);
                        exponent<=1;underflowed<=1;response_exceptions<=6'b010000;
                    end else begin
                        shifts<=0;exponent<=real_exponent>2047 ? 11'd2047 : real_exponent[10:0];
                    end
                end
            end else if(fractional_active)begin
                if(fractional_valid && step_enable)begin
                    fractional_active<=0;
                    response_data<=fractional_result;
                    response_exceptions<={5'd0,fractional_invalid};
                    response_unsupported<=fractional_unsupported;
                    response_cycles<=fractional_cycles==7'h7f ? fractional_cycles : fractional_cycles+7'd1;
                    pending<=1;
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+7'd1;
                if(state==BCD)begin
                    bcd_digits<=bcd_next;bcd_binary<={bcd_binary[58:0],1'b0};
                    // The accepted decimal range proves this carry is zero.
                    // Quarantine an internal decimal overflow, never emit a
                    // silently truncated packet if that invariant is broken.
                    if(bcd_adjusted[71])begin
                        response_unsupported<=1;state<=IDLE;pending<=1;response_cycles<=elapsed+7'd1;
                    end else if(bcd_iteration==6'd59)begin
                        response_data<={result_sign,7'd0,bcd_next};
                        state<=IDLE;pending<=1;response_cycles<=elapsed+7'd1;
                    end else bcd_iteration<=bcd_iteration+6'd1;
                end else if(state==SHIFT)begin
                    if(shifts!=0)begin magnitude<={1'b0,magnitude[66:2],magnitude[1]|magnitude[0]};shifts<=shifts-7'd1;end
                    else state<=ROUND;
                end else begin
                    state<=IDLE;pending<=1;response_cycles<=elapsed+7'd1;
                    response_magnitude_increased<=rounded_increased;
                    if(integer_destination)begin
                        if(integer_invalid)begin
                            response_data<=indefinite(format);response_exceptions<=1;response_magnitude_increased<=0;
                        end else begin
                            response_exceptions<=rounded_inexact ? 6'b100000 : 6'd0;
                            case(format)
                                0: response_data<={64'd0,signed_integer[15:0]};
                                1: response_data<={48'd0,signed_integer[31:0]};
                                default: response_data<={16'd0,signed_integer};
                            endcase
                        end
                    end else if(real_overflow)begin
                        // Intel S-80 explicitly specifies infinity for nearest
                        // OR chop, unlike later arithmetic assumptions.
                        // S-75: masked directed overflow reports P without O.
                        response_exceptions<=!overflow_mask ? 6'b001000 :
                            (rounding==1 || rounding==2) ? 6'b100000 : 6'b101000;
                        response_magnitude_increased<=overflow_infinity;
                        if(format==3)response_data<={48'd0,result_sign,overflow_infinity ? 8'hff : 8'hfe,
                                                    overflow_infinity ? 23'd0 : 23'h7fffff};
                        else response_data<={16'd0,result_sign,overflow_infinity ? 11'h7ff : 11'h7fe,
                                             overflow_infinity ? 52'd0 : 52'hfffffffffffff};
                    end else begin
                        response_exceptions<=response_exceptions |
                            (rounded_inexact && (!underflowed || underflow_mask) ? 6'b100000 : 6'd0);
                        if(format==3)response_data<={48'd0,result_sign,
                            underflowed ? (rounded_significand[63] ? 8'd1 : 8'd0) : exponent_after[7:0],rounded_significand[62:40]};
                        else response_data<={16'd0,result_sign,
                            underflowed ? (rounded_significand[63] ? 11'd1 : 11'd0) : exponent_after[10:0],rounded_significand[62:11]};
                    end
                end
            end
        end
    end
endmodule
