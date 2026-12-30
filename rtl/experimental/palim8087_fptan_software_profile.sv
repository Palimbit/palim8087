// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental numeric profile matched to E8087 software; not native controls.
// Positive normals through pi/4, plus signed zeros. No exception model.
`timescale 1ns/1ps
module palim8087_fptan_software_profile (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [79:0] request_angle,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_x,response_y,
    output reg [15:0] response_decisions,
    output reg response_unsupported,
    output reg [7:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,REDUCE=3'd1,PRODUCT_START=3'd2,PRODUCT_WAIT=3'd3,
        SEED=3'd4,ROTATE=3'd5,PACK=3'd6;
    reg [2:0] state;
    reg pending,small_path;
    reg [3:0] index;
    reg [67:0] residual,y;
    reg [63:0] fraction,x;
    reg [7:0] square_shift,elapsed;
    reg signed [8:0] anchor;
    wire supported=!request_angle[79] && request_angle[63] &&
        request_angle[78:64]>=15'd1 && request_angle[78:64]<=15'd16382 &&
        request_angle<=80'h3ffec90fdaa22168c234;
    wire [14:0] input_k=15'd16383-request_angle[78:64];
    wire [67:0] threshold={1'b0,angle_word(index)};
    wire take=residual>=threshold;
    wire [67:0] remaining=take ? residual-threshold : residual;
    wire [2:0] unused_residual_tail=remaining[2:0];
    wire product_ready,product_valid,unused_product_working;
    wire [127:0] product;
    wire [5:0] unused_product_cycles;
    wire [63:0] scaled_product=64'(product>>square_shift);
    wire [65:0] triple={2'b00,fraction}+{1'b0,fraction,1'b0};
    wire signed [8:0] rotation_index=$signed({5'b0,index});
    wire signed [8:0] new_anchor=anchor>-rotation_index ? anchor : -rotation_index;
    wire [8:0] x_distance=9'(rotation_index-anchor);
    wire [8:0] y_distance=9'(new_anchor-anchor);
    wire [8:0] old_x_distance=9'(new_anchor+rotation_index);
    wire [67:0] next_x_word={1'b0,x,3'b000}-(y>>x_distance);
    wire [3:0] unused_x_bits={next_x_word[67],next_x_word[2:0]};
    wire [67:0] next_y_word=(y>>y_distance)+({1'b0,x,3'b000}>>old_x_distance);
    wire signed [16:0] biased_y=17'sd16383+{{8{anchor[8]}},anchor};
    wire [2:0] unused_y_tail=y[2:0];
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    palim8087_transcendental_product square(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(state==PRODUCT_START),.request_ready(product_ready),
        .request_a(fraction),.request_b(fraction),.response_valid(product_valid),
        .response_ready(state==PRODUCT_WAIT && step_enable),.response_product(product),
        .response_cycles(unused_product_cycles),.working(unused_product_working));
    // BEGIN GENERATED SOFTWARE-CONSTRAINED MATHEMATICAL CONSTANTS
    function automatic [66:0] angle_word(input [3:0] address);
        case(address)
            4'd0:angle_word=67'h6487ed5110b4611a6;
            4'd1:angle_word=67'h76b19c1586ed3da2c;
            4'd2:angle_word=67'h7d6dd7e4b203758ab;
            4'd3:angle_word=67'h7f56ea6ab0bdb7196;
            4'd4:angle_word=67'h7fd56edcb3f7a71b6;
            4'd5:angle_word=67'h7ff556eea5d892a14;
            4'd6:angle_word=67'h7ffd556eedca6addf;
            4'd7:angle_word=67'h7fff5556eeea5cb40;
            4'd8:angle_word=67'h7fffd5556eeedca5e;
            4'd9:angle_word=67'h7ffff55556eeeea5d;
            4'd10:angle_word=67'h7ffffd55556eeeedd;
            4'd11:angle_word=67'h7fffff555556eeeef;
            4'd12:angle_word=67'h7fffffd555556eeef;
            4'd13:angle_word=67'h7ffffff5555556eef;
            4'd14:angle_word=67'h7ffffffd5555556ef;
            4'd15:angle_word=67'h7fffffff55555556f;
        endcase
    endfunction
    // END GENERATED SOFTWARE-CONSTRAINED MATHEMATICAL CONSTANTS
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_x<=0;response_y<=0;response_decisions<=0;response_cycles<=0;
                response_unsupported<=0;elapsed<=0;
                if(request_angle[78:0]==0)begin
                    response_x<=80'h3fff8000000000000000;
                    response_y<={request_angle[79],79'd0};pending<=1;
                end else if(!supported)begin response_unsupported<=1;pending<=1;end
                else if(input_k>=15'd64)begin
                    response_x<=80'h3fff8000000000000000;response_y<=request_angle;pending<=1;
                end else begin
                    pending<=0;small_path<=input_k>=15'd17;
                    if(input_k>=15'd17)begin
                        fraction<=request_angle[63:0];square_shift<=8'(15'd64+(input_k<<1));
                        anchor<=-$signed({1'b0,input_k[7:0]});state<=PRODUCT_START;
                    end else begin
                        residual<={1'b0,request_angle[63:0],3'b000};
                        index<=4'(15'd16382-request_angle[78:64]);
                        square_shift<=8'd96;anchor<=-9'sd16;state<=REDUCE;
                    end
                end
            end else if(working && step_enable)begin
                elapsed<=elapsed+8'd1;
                case(state)
                    REDUCE:begin
                        response_decisions[4'(4'd15-index)]<=take;
                        if(index==15)begin fraction<=remaining[66:3];state<=PRODUCT_START;end
                        else begin residual<=remaining<<1;index<=index+4'd1;end
                    end
                    PRODUCT_START:if(product_ready)state<=PRODUCT_WAIT;
                    PRODUCT_WAIT:if(product_valid)begin
                        x<=64'hc000000000000000-scaled_product-64'd1;state<=SEED;
                    end
                    SEED:begin y<={triple,2'b00};index<=15;state<=small_path ? PACK : ROTATE;end
                    ROTATE:begin
                        if(response_decisions[4'(4'd15-index)])begin
                            x<=next_x_word[66:3];
                            y<=next_y_word[67] ? {1'b0,next_y_word[67:1]} : next_y_word;
                            anchor<=new_anchor+(next_y_word[67] ? 9'sd1 : 9'sd0);
                        end
                        if(index==0)state<=PACK;else index<=index-4'd1;
                    end
                    PACK:begin
                        if(y==0 || biased_y<=0 || biased_y>=32767)begin
                            response_unsupported<=1;response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                        end else if(y[67])begin y<=y>>1;anchor<=anchor+9'sd1;end
                        else if(!y[66])begin y<=y<<1;anchor<=anchor-9'sd1;end
                        else begin
                            response_x<={1'b0,15'h3fff,x};response_y<={1'b0,biased_y[14:0],y[66:3]};
                            response_cycles<=elapsed+8'd1;pending<=1;state<=IDLE;
                        end
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
