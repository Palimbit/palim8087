// SPDX-License-Identifier: GPL-3.0-or-later
// Data-only 64-bit temporary quantization of A +/- B, common magnitude scale.
// Independent open OR tails. RC is explicit, NOT an original FPTAN policy.
`timescale 1ns/1ps
module palim8087_temporary64 (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_a,request_b,
    input wire request_subtract,
    input wire signed [17:0] request_exponent,
    input wire [1:0] request_rounding,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_data,
    output reg [1:0] response_tag,
    output reg response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam IDLE=2'd0,BOUNDS=2'd1,PACK_START=2'd2,PACK_WAIT=2'd3;
    reg [1:0] state;
    reg pending,subtract,tail_a,tail_b,open_interval,negative,upper;
    reg [1:0] rounding,magnitude_mode;
    reg signed [17:0] exponent;
    reg [66:0] prefix_a,prefix_b;
    reg [69:0] lower_magnitude,upper_magnitude;
    reg [79:0] first_data;
    reg [1:0] first_tag;
    reg [7:0] elapsed;
    wire signed [70:0] pa=$signed({3'd0,prefix_a,1'b0});
    wire signed [70:0] pb=$signed({3'd0,prefix_b,1'b0});
    wire signed [70:0] lo=subtract ? pa-pb-(tail_b ? 71'sd2 : 71'sd0) : pa+pb;
    wire signed [70:0] hi=subtract ? pa-pb+(tail_a ? 71'sd2 : 71'sd0) :
        pa+pb+(tail_a ? 71'sd2 : 71'sd0)+(tail_b ? 71'sd2 : 71'sd0);
    wire bounds_negative=hi<=0 && lo<0;
    wire [70:0] magnitude_lo=bounds_negative ? $unsigned(-hi) : $unsigned(lo);
    wire [70:0] magnitude_hi=bounds_negative ? $unsigned(-lo) : $unsigned(hi);
    wire [69:0] endpoint=upper ? upper_magnitude : lower_magnitude;
    reg [67:0] packing_word;
    reg signed [18:0] packing_exponent;
    reg tie;
    always_comb begin
        packing_exponent={exponent[17],exponent};
        if(endpoint[69])begin packing_word={endpoint[69:3],(|endpoint[2:0])};packing_exponent=packing_exponent+19'sd2;end
        else if(endpoint[68])begin packing_word={endpoint[68:2],(|endpoint[1:0])};packing_exponent=packing_exponent+19'sd1;end
        else if(endpoint[67])packing_word=endpoint[67:0];
        else begin packing_word={endpoint[66:0],1'b0};packing_exponent=packing_exponent-19'sd1;end
        if(endpoint[69])tie=endpoint[5:0]==6'd32;
        else if(endpoint[68])tie=endpoint[4:0]==5'd16;
        else if(endpoint[67])tie=endpoint[3:0]==4'd8;
        else if(endpoint[66])tie=endpoint[2:0]==3'd4;
        else if(endpoint[65])tie=endpoint[1:0]==2'd2;
        else if(endpoint[64])tie=endpoint[0];
        else tie=0;
    end
    wire mapping_bad=endpoint!=0 && (packing_exponent>19'sd131071 || packing_exponent< -19'sd131072);
    wire [1:0] packing_rounding=magnitude_mode==0 ? ((open_interval && tie) ? (upper ? 2'd3 : 2'd2) : 2'd0) :
        (magnitude_mode==1 ? 2'd3 : 2'd2);
    wire pack_ready,pack_valid,pack_bad,pack_inexact;
    wire [79:0] packed_data;
    wire [1:0] packed_tag;
    wire unused_increased,unused_working;
    wire [6:0] unused_cycles;
    reg [79:0] endpoint_data;
    reg endpoint_bad;
    always_comb begin
        endpoint_data=packed_data;endpoint_bad=pack_bad;
        // One-sided limits at an exactly representable directed-round endpoint.
        if(open_interval && !pack_inexact && !pack_bad)begin
            if(!upper && magnitude_mode==2)begin
                if(packed_data[63:0]==64'hffffffffffffffff)begin
                    if(packed_data[78:64]==15'h7ffe)endpoint_bad=1;
                    else endpoint_data={1'b0,packed_data[78:64]+15'd1,64'h8000000000000000};
                end else endpoint_data={packed_data[79:64],packed_data[63:0]+64'd1};
            end else if(upper && magnitude_mode==1)begin
                if(packed_data[63:0]==64'h8000000000000000)begin
                    if(packed_data[78:64]<=1)endpoint_bad=1;
                    else endpoint_data={1'b0,packed_data[78:64]-15'd1,64'hffffffffffffffff};
                end else endpoint_data={packed_data[79:64],packed_data[63:0]-64'd1};
            end
        end
    end
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_transcendental_pack packer(.clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==PACK_START && !mapping_bad),.request_ready(pack_ready),.request_magnitude(packing_word),
        .request_exponent(packing_exponent[17:0]),.request_sign(1'b0),.request_precision(2'd3),.request_rounding(packing_rounding),
        .response_valid(pack_valid),.response_ready(state==PACK_WAIT && step_enable),.response_data(packed_data),
        .response_tag(packed_tag),.response_inexact(pack_inexact),.response_magnitude_increased(unused_increased),
        .response_unsupported(pack_bad),.response_cycles(unused_cycles),.working(unused_working));
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                prefix_a<=request_a[67:1];prefix_b<=request_b[67:1];subtract<=request_subtract;tail_a<=request_a[0];tail_b<=request_b[0];
                exponent<=request_exponent;rounding<=request_rounding;elapsed<=0;response_cycles<=0;
                response_data<=0;response_tag<=2;response_unsupported<=0;state<=BOUNDS;
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    BOUNDS:begin
                        if((lo<0 && hi>0) || (magnitude_lo==0 && magnitude_hi!=0))begin
                            response_unsupported<=1;response_cycles<=elapsed+8'd1;state<=IDLE;pending<=1;
                        end else begin
                            lower_magnitude<=magnitude_lo[69:0];upper_magnitude<=magnitude_hi[69:0];
                            negative<=bounds_negative;open_interval<=tail_a || tail_b;upper<=0;
                            magnitude_mode<=rounding==0 ? 2'd0 :
                                ((rounding==1 && bounds_negative) || (rounding==2 && !bounds_negative) ? 2'd2 : 2'd1);
                            state<=PACK_START;
                        end
                    end
                    PACK_START:begin
                        if(mapping_bad)begin response_unsupported<=1;response_cycles<=elapsed+8'd1;state<=IDLE;pending<=1;end
                        else if(pack_ready)state<=PACK_WAIT;
                    end
                    PACK_WAIT:if(pack_valid)begin
                        if(endpoint_bad)begin response_unsupported<=1;response_cycles<=elapsed+8'd1;state<=IDLE;pending<=1;end
                        else if(!upper)begin first_data<=endpoint_data;first_tag<=packed_tag;upper<=1;state<=PACK_START;end
                        else begin
                            response_unsupported<=endpoint_data!=first_data;
                            if(endpoint_data==first_data)begin response_data<={negative,first_data[78:0]};response_tag<=first_tag;end
                            response_cycles<=elapsed+8'd1;state<=IDLE;pending<=1;
                        end
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
