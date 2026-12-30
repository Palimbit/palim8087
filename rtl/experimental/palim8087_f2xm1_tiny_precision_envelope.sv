// SPDX-License-Identifier: GPL-3.0-or-later
// Data-only software coefficient envelope, NOT native 8087 constants/controls.
// Experimental PC0/2/3 software cut, with optional minimum normal input.
`timescale 1ns/1ps
module palim8087_f2xm1_tiny_precision_envelope #(parameter bit ENABLE_MINIMUM_EXPONENT=1'b0) (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_data,
    input wire [1:0] request_precision,request_rounding,
    input wire request_underflow_mask,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg response_unsupported,response_ambiguous,response_underflow,
    output reg response_c1_known,response_c1,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam [1:0] IDLE=0,PRODUCT_START=1,PRODUCT_WAIT=2,PACK=3;
    // Generated from own mathematical floor72(ln2), then shifted to the
    // BELOW-ln2 envelope fitted to software. Not a bound on true ln2.
    localparam [71:0] COEFFICIENT_UPPER=72'hb17217f7d1cf79abc9;
    localparam [71:0] COEFFICIENT_LOWER=COEFFICIENT_UPPER-72'd1;
    reg [1:0] state,rounding,precision;
    reg pending,underflow_mask;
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
    wire minimum_input=ENABLE_MINIMUM_EXPONENT && saved_exponent==15'd1;
    wire reduced_precision=precision!=2'd3;
    // For the masked minimum-exponent path, both candidate 64-bit divisors
    // fit within [base+138, base+385] Q72 at every selected precision.
    wire use_divisor_interval=minimum_input && underflow_mask && !product[127];
    wire [71:0] divisor_correction={1'b0,fraction,7'd0}+{5'd0,fraction,3'd0}+{7'd0,fraction,1'b0};
    wire [72:0] divisor_width={1'b0,fraction,8'd0}-({6'd0,fraction,3'd0}+{9'd0,fraction});
    wire [71:0] interval_correction=use_divisor_interval ? divisor_correction : correction;
    wire [72:0] interval_width=use_divisor_interval ? divisor_width : {9'd0,fraction};
    wire [135:0] combined_low={product,8'd0}+{64'd0,interval_correction};
    wire [135:0] combined_high=combined_low+{63'd0,interval_width};
    // Fixed pre-normalization window, then jam; NOT final PC quantization.
    // Both reduced modes are hypotheses about the software reference only.
    function automatic [135:0] precision_cut(input [135:0] word_value,input [1:0] pc);
        case(pc)
            0:precision_cut={word_value[135:109],108'd0,|word_value[108:0]};
            2:precision_cut={word_value[135:80],79'd0,|word_value[79:0]};
            default:precision_cut=word_value;
        endcase
    endfunction
    function automatic [66:0] fields(input [135:0] word_value);
        if(word_value[135])fields={word_value[135:70],word_value[69] || (|word_value[68:0])};
        else fields={word_value[134:69],word_value[68] || (|word_value[67:0])};
    endfunction
    // Bound direct and twice-rounded results on the masked grid. The
    // coarsest intermediate grid is half a final unit. For even units
    // it can delay the increment to 3/4; for odd units it can advance
    // the increment to just above 1/4. Finer binary grids lie between.
    // Directed rounding on nested binary grids gives the same
    // final word whether applied once or in both stages.
    function automatic [66:0] masked_fields(
        input [135:0] product_value,input [1:0] pc,input [1:0] rc,input upper_bound);
        reg [63:0] units;
        reg guard_bit,round_bit,odd_units,tail_nonzero,increment;
        if(pc==2'd0)begin
            units={40'd0,product_value[135:112]};
            guard_bit=product_value[111];
            round_bit=product_value[110];
            tail_nonzero=|product_value[109:0];
        end else if(pc==2'd2)begin
            units={11'd0,product_value[135:83]};
            guard_bit=product_value[82];
            round_bit=product_value[81];
            tail_nonzero=|product_value[80:0];
        end else begin
            units=product_value[135:72];
            guard_bit=product_value[71];
            round_bit=product_value[70];
            tail_nonzero=|product_value[69:0];
        end
        odd_units=units[0];
        if(rc==2'd2)increment=guard_bit || round_bit || tail_nonzero;
        else if(rc==2'd0)increment=upper_bound
            ? (odd_units ? guard_bit || (round_bit && tail_nonzero)
                         : guard_bit && (round_bit || tail_nonzero))
            : guard_bit && (odd_units || round_bit);
        else increment=0;
        masked_fields={units,{2{increment}},1'b0};
    endfunction
    function automatic [63:0] pack_reduced(input [52:0] units,input [1:0] pc);
        pack_reduced=pc==2'd0 ? {units[23:0],40'd0} : {units[52:0],11'd0};
    endfunction
    wire [63:0] low_fraction,high_fraction;
    wire low_carry,high_carry,low_increment;
    wire [4:0] unused_round_properties;
    wire low_underflow=minimum_input && !low_product[135];
    wire high_underflow=minimum_input && !high_product[135];
    wire [15:0] wrapped_low=low_underflow && !underflow_mask ? 16'h6000 : 16'd0;
    wire [15:0] wrapped_high=high_underflow && !underflow_mask ? 16'h6000 : 16'd0;
    wire [15:0] low_exponent=({1'b0,saved_exponent}-(low_product[135] ? 16'd0 : 16'd1)+{15'd0,low_carry})|wrapped_low;
    wire [15:0] high_exponent=({1'b0,saved_exponent}-(high_product[135] ? 16'd0 : 16'd1)+{15'd0,high_carry})|wrapped_high;
    wire [1:0] unused_exponent_bits={low_exponent[15],high_exponent[15]};
    wire gradual_low=underflow_mask && low_underflow;
    wire gradual_high=underflow_mask && high_underflow;
    wire low_reduced=gradual_low && reduced_precision;
    wire masked_underflow=underflow_mask && low_underflow;
    wire same_floor=precision==2'd0 ? low_product[135:112]==high_product[135:112]
                   : precision==2'd2 ? low_product[135:83]==high_product[135:83]
                                    : low_product[135:72]==high_product[135:72];
    // A preliminary rounding to half a final unit can reach the next
    // integer unit at 3/4. For a final carry to the integer bit this
    // could change the exponent before the masked handler runs.
    wire upper_at_three_quarters=precision==2'd0 ? (&high_product[111:110]) :
                                 precision==2'd2 ? (&high_product[82:81]) : (&high_product[71:70]);
    wire upper_above_half=precision==2'd0 ? high_product[111] && (|high_product[110:0]) :
                          precision==2'd2 ? high_product[82] && (|high_product[81:0]) :
                                           high_product[71] && (|high_product[70:0]);
    wire promotion_allowed=(gradual_high && rounding==2'd0 && !upper_at_three_quarters)
                           || (gradual_high && rounding==2'd2 && !upper_above_half);
    wire nearest_c1_stable=same_floor && (!low_increment || !upper_at_three_quarters);
    // For round-up a first increment may already reach the final cell.
    // At or below half a unit all preliminary grids remain below it.
    wire upward_c1_stable=same_floor && !upper_above_half;
    // Downward and chop never increment either grid for this input sign.
    // The closest and upward modes require the final increment to agree.
    wire masked_c1_stable=(rounding==2'd0 && nearest_c1_stable) ||
                          (rounding==2'd2 && upward_c1_stable) ||
                          rounding==2'd1 || rounding==2'd3;
    wire [63:0] low_significand=low_reduced ? pack_reduced(low_fraction[52:0],precision) : low_fraction;
    wire [63:0] high_significand=gradual_high && reduced_precision ? pack_reduced(high_fraction[52:0],precision) : high_fraction;
    wire blocked_promotion=(low_significand[63] || high_significand[63]) && !promotion_allowed;
    wire blocked_masked=masked_underflow && (!gradual_high || blocked_promotion);
    wire [79:0] low_packet={1'b0,low_exponent[14:0],low_significand};
    wire [79:0] high_packet={1'b0,high_exponent[14:0],high_significand};
    // A neighboring candidate divisor can give an exact quotient for
    // these normalized fractions. Until the original divisor is known,
    // the precision exception can differ even for identical words.
    wire could_divide_exactly=fraction==64'h8a7fac5f0511f48d ||
                              fraction==64'hb8aa3b295c17f0bb ||
                              fraction==64'hb8aa3b295c17f0bc ||
                              fraction==64'he6d4c9f3b31deceb;
    wire ambiguous=low_packet!=high_packet || low_underflow!=high_underflow || could_divide_exactly;
    palim8087_round low_round(
        .sign(1'b0),.significand_grs(gradual_low ? masked_fields(low_product,precision,rounding,1'b0)
                                                 : fields(precision_cut(low_product,precision))),
        .precision_control(2'd3),.rounding_control(rounding),
        .significand(low_fraction),.carry(low_carry),.inexact(unused_round_properties[0]),
        .magnitude_increased(low_increment),.unsupported(unused_round_properties[1]));
    palim8087_round high_round(
        .sign(1'b0),.significand_grs(gradual_high ? masked_fields(high_product,precision,rounding,1'b1)
                                                  : fields(precision_cut(high_product,precision))),
        .precision_control(2'd3),.rounding_control(rounding),
        .significand(high_fraction),.carry(high_carry),.inexact(unused_round_properties[2]),
        .magnitude_increased(unused_round_properties[3]),.unsupported(unused_round_properties[4]));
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
                response_data<=0;response_unsupported<=0;response_ambiguous<=0;response_underflow<=0;response_cycles<=0;elapsed<=0;
                response_c1_known<=0;response_c1<=0;
                if(request_precision==1)begin response_unsupported<=1;pending<=1;end
                else if(request_data[78:0]==0)begin response_data<=request_data;pending<=1;end
                else if(request_data[79] || !request_data[63] || request_data[78:64]<(ENABLE_MINIMUM_EXPONENT ? 15'd1 : 15'd2) || request_data[78:64]>16319)begin
                    response_unsupported<=1;pending<=1;
                end else begin
                    fraction<=request_data[63:0];saved_exponent<=request_data[78:64];rounding<=request_rounding;precision<=request_precision;
                    underflow_mask<=request_underflow_mask;state<=PRODUCT_START;pending<=0;
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    PRODUCT_START:if(product_ready)state<=PRODUCT_WAIT;
                    PRODUCT_WAIT:if(product_valid)begin low_product<=combined_low;high_product<=combined_high;state<=PACK;end
                    PACK:begin
                        // Unmasked U still wraps. A masked result stays at exponent zero.
                        response_data<=!blocked_masked && !ambiguous ? low_packet : 80'd0;
                        response_unsupported<=blocked_masked || ambiguous;
                        response_ambiguous<=ambiguous && !blocked_masked;
                        response_underflow<=low_underflow && !blocked_masked && !ambiguous;
                        response_c1_known<=gradual_low && masked_c1_stable && !blocked_masked && !ambiguous;
                        response_c1<=low_increment;
                        response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
