// SPDX-License-Identifier: GPL-3.0-or-later
// Common-scale unsigned magnitudes with independent OR tails.
// Returns a signed magnitude only when its 68-GRS class is uniquely known.
// No exponent alignment, architectural flags or original timing policy.
`timescale 1ns/1ps
module palim8087_grs_add (
    input wire clk,initialize,step_enable,request_valid,
    output wire request_ready,
    input wire [67:0] request_a,request_b,
    input wire request_subtract,
    output wire response_valid,
    input wire response_ready,
    output reg [67:0] response_word,
    output reg response_negative,response_unsupported,
    output reg [1:0] response_cycles,
    output wire working
);
    localparam IDLE=2'd0,CALCULATE=2'd1,ABSOLUTE=2'd2,FINISH=2'd3;
    reg [1:0] state;
    reg pending,tail_a,tail_b,subtract,borrow_tail;
    reg [69:0] operand_a,operand_b;
    reg negate_b;
    wire [69:0] sum=operand_a+(negate_b ? ~operand_b : operand_b)+{69'd0,negate_b};
    wire negative=sum[69] || (sum==0 && subtract && tail_b);
    wire needs_borrow=subtract && ((tail_b && !negative) || (tail_a && negative));
    wire rejected=request_a[0] && request_b[0];
    assign working=state!=IDLE;
    assign request_ready=!initialize && step_enable && !working && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    always @(posedge clk)begin
        if(initialize)begin state<=IDLE;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                response_word<=0;response_negative<=0;response_unsupported<=rejected;response_cycles<=0;
                tail_a<=request_a[0];tail_b<=request_b[0];subtract<=request_subtract;
                operand_a<={2'd0,request_a[67:1],1'b0};operand_b<={2'd0,request_b[67:1],1'b0};negate_b<=request_subtract;
                pending<=rejected;if(!rejected)state<=CALCULATE;
            end else if(working && step_enable)begin
                response_cycles<=response_cycles+2'd1;
                case(state)
                    CALCULATE:begin
                        response_negative<=negative;borrow_tail<=needs_borrow;
                        if(sum[69])begin operand_a<=0;operand_b<=sum;negate_b<=1;state<=ABSOLUTE;end
                        else begin operand_a<=sum;operand_b<=needs_borrow ? 70'd2 : 70'd0;negate_b<=1;state<=FINISH;end
                    end
                    ABSOLUTE:begin
                        operand_a<=sum;operand_b<=borrow_tail ? 70'd2 : 70'd0;negate_b<=1;state<=FINISH;
                    end
                    FINISH:begin
                        if(|sum[69:68])begin response_word<=0;response_negative<=0;response_unsupported<=1;end
                        else response_word<=sum[67:0]|{67'd0,(tail_a || tail_b)};
                        state<=IDLE;pending<=1;
                    end
                    default:state<=IDLE;
                endcase
            end
        end
    end
endmodule
