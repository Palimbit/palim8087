// SPDX-License-Identifier: GPL-3.0-or-later
// Experimental mathematical Nave/CORDIC tangent, Q128 intermediate profile.
// NOT an architectural FPTAN implementation: original floating 67-bit rounding,
// PC/RC/exception policy, stack sequencing and chip timing remain unqualified.
`timescale 1ns/1ps
module palim8087_tangent_kernel (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [79:0] request_angle,
    output wire response_valid,
    input wire response_ready,
    output reg [79:0] response_x,response_y,
    output reg [15:0] response_pseudoquotient,
    output reg response_unsupported,
    output reg [8:0] response_cycles,
    output wire working
);
    localparam IDLE=3'd0,REDUCE=3'd1,SQUARE=3'd2,DIVIDE=3'd3,ROTATE=3'd4,ENCODE=3'd5;
    reg [2:0] state;
    reg pending;
    reg [4:0] index;
    reg [7:0] iteration;
    reg [8:0] elapsed;
    reg [127:0] residual,multiplier;
    reg [255:0] product,multiplicand;
    reg [129:0] denominator,remainder;
    reg [126:0] quotient;
    reg [128:0] coordinate_x,coordinate_y;
    wire [127:0] angle_constant=atan_constant(index);
    wire [255:0] product_next=product+(multiplier[0] ? multiplicand : 256'd0);
    wire [130:0] shifted_remainder={remainder,1'b0};
    wire division_bit=shifted_remainder>={1'b0,denominator};
    wire [129:0] remainder_next=130'(shifted_remainder-(division_bit ? {1'b0,denominator} : 131'd0));
    wire [127:0] quotient_next={quotient,division_bit};
    wire take_rotation=response_pseudoquotient[4'(5'd16-index)];
    wire [128:0] subtract_y=coordinate_y>>index;
    wire [129:0] rotated_y={1'b0,coordinate_y}+{1'b0,(coordinate_x>>index)};
    wire [14:0] input_shift=request_angle[78:64]-15'd16318;
    assign request_ready=state==IDLE && step_enable && !initialize && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign working=state!=IDLE;

    // BEGIN MATHEMATICALLY GENERATED ATAN TABLE
    function automatic [127:0] atan_constant(input [4:0] address);
        case(address)
            5'd1: atan_constant=128'h76b19c1586ed3da2b7f222f65e1d4681;
            5'd2: atan_constant=128'h3eb6ebf25901bac55b71e7bd7de885f9;
            5'd3: atan_constant=128'h1fd5ba9aac2f6dc65912f313e7d111de;
            5'd4: atan_constant=128'h0ffaaddb967ef4e36cb2792dc0e2e0d5;
            5'd5: atan_constant=128'h07ff556eea5d892a13bcebbb6ed46310;
            5'd6: atan_constant=128'h03ffeaab776e5356ef9e31590057dd81;
            5'd7: atan_constant=128'h01fffd555bbba972d00c46a3f77cc15e;
            5'd8: atan_constant=128'h00ffffaaaaddddb94bb12afb6b6d4f7e;
            5'd9: atan_constant=128'h007ffff55556eeeea5ca6adeab02251c;
            5'd10: atan_constant=128'h003ffffeaaaab77776e52e5a019fbcea;
            5'd11: atan_constant=128'h001fffffd55555bbbbba97297625624a;
            5'd12: atan_constant=128'h000ffffffaaaaaaddddddb94b94d5bd5;
            5'd13: atan_constant=128'h0007ffffff5555556eeeeeea5ca5cb40;
            5'd14: atan_constant=128'h0003ffffffeaaaaaab7777776e52e52e;
            5'd15: atan_constant=128'h0001fffffffd5555555bbbbbbba97297;
            5'd16: atan_constant=128'h0000ffffffffaaaaaaaaddddddddb94b;
            default: atan_constant=0;
        endcase
    endfunction
    // END MATHEMATICALLY GENERATED ATAN TABLE

    function automatic [79:0] encode_nearest(input [128:0] value);
        integer bit_index,position,shift_count;
        reg found;
        reg [63:0] retained;
        reg [64:0] rounded;
        reg [128:0] low,half;
        reg [14:0] biased;
        begin
            position=0;found=0;retained=0;rounded=0;low=0;half=0;biased=0;shift_count=0;
            for(bit_index=128;bit_index>=0;bit_index=bit_index-1)
                if(!found && value[bit_index])begin position=bit_index;found=1;end
            encode_nearest=0;
            if(found)begin
                biased=15'(16255+position);
                if(position<63)retained=64'(value<<(63-position));
                else begin
                    shift_count=position-63;retained=64'(value>>shift_count);
                    if(shift_count!=0)begin
                        low=value & ((129'd1<<shift_count)-129'd1);half=129'd1<<(shift_count-1);
                    end
                end
                rounded={1'b0,retained}+{64'd0,(shift_count!=0 && (low>half || (low==half && retained[0])))};
                if(rounded[64])encode_nearest={1'b0,biased+15'd1,rounded[64:1]};
                else encode_nearest={1'b0,biased,rounded[63:0]};
            end
        end
    endfunction

    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;elapsed<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                pending<=0;elapsed<=0;response_cycles<=0;response_x<=0;response_y<=0;
                response_pseudoquotient<=0;response_unsupported<=0;
                if(request_angle[79] || request_angle[78:64]==0 || !request_angle[63] ||
                   request_angle>80'h3ffec90fdaa22168c234)begin
                    response_unsupported<=1;pending<=1;
                end else if(request_angle[78:64]<15'd16351)begin
                    response_x<=80'h3fff8000000000000000;response_y<=request_angle;pending<=1;
                end else begin
                    residual<={64'd0,request_angle[63:0]}<<input_shift;index<=1;state<=REDUCE;
                end
            end else if(step_enable && working)begin
                elapsed<=elapsed+9'd1;
                case(state)
                    REDUCE:begin
                        if(residual>angle_constant)begin
                            residual<=residual-angle_constant;response_pseudoquotient[4'(5'd16-index)]<=1;
                        end
                        if(index==16)begin state<=SQUARE;iteration<=0;product<=0;
                            // REDUCE's last subtraction is nonblocking.
                            multiplier<=residual>angle_constant ? residual-angle_constant : residual;
                            multiplicand<={128'd0,(residual>angle_constant ? residual-angle_constant : residual)};
                        end else index<=index+5'd1;
                    end
                    SQUARE:begin
                        product<=product_next;multiplier<=multiplier>>1;multiplicand<=multiplicand<<1;
                        if(iteration==127)begin
                            denominator<={2'd3,128'd0}-{2'd0,product_next[255:128]};
                            remainder<=({2'd0,residual}<<1)+{2'd0,residual};
                            quotient<=0;iteration<=0;state<=DIVIDE;
                        end else iteration<=iteration+8'd1;
                    end
                    DIVIDE:begin
                        remainder<=remainder_next;quotient<=quotient_next[126:0];
                        if(iteration==127)begin
                            coordinate_x<={1'b1,128'd0};coordinate_y<={1'b0,quotient_next};index<=16;state<=ROTATE;
                        end else iteration<=iteration+8'd1;
                    end
                    ROTATE:begin
                        if(take_rotation)begin
                            if(coordinate_x<subtract_y || rotated_y[129])begin
                                response_unsupported<=1;response_cycles<=elapsed+9'd1;pending<=1;state<=IDLE;
                            end else begin coordinate_x<=coordinate_x-subtract_y;coordinate_y<=rotated_y[128:0];end
                        end
                        if(!(take_rotation && (coordinate_x<subtract_y || rotated_y[129])))begin
                            if(index==1)state<=ENCODE;else index<=index-5'd1;
                        end
                    end
                    ENCODE:begin
                        response_x<=encode_nearest(coordinate_x);response_y<=encode_nearest(coordinate_y);
                        response_cycles<=elapsed+9'd1;pending<=1;state<=IDLE;
                    end
                    default:begin state<=IDLE;end
                endcase
            end
        end
    end
endmodule
