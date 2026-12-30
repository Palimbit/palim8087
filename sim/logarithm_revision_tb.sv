// SPDX-License-Identifier: GPL-3.0-or-later
// palim8087_logarithm against an earlier revision of itself
// (palim8087_logarithm_old, renamed by tools/check_logarithm_revision.py).
// Operands of every class, every PC, RC and mask, the four instructions and
// words next to the admission limits. Every output of the two units must match.
`timescale 1ns/1ps
module logarithm_revision_tb;
    localparam int W=80+80+2+6+1+1;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg [79:0] x,y;reg one_plus,exponential,tangent,overflow_mask,underflow_mask;reg [1:0] precision,rounding;
    wire ready_old,ready_new,valid_old,valid_new;
    wire [W-1:0] out_old,out_new;
    integer i,count,seed,mode,pauses,timeout,cycles,longest=0,unsupported=0;
    palim8087_logarithm_old old_unit(
        .clk,.initialize,.step_enable,.request_valid,.request_ready(ready_old),.request_x(x),.request_y(y),
        .request_one_plus(one_plus),.request_exponential(exponential),.request_tangent(tangent),
        .request_precision(precision),.request_rounding(rounding),
        .request_overflow_mask(overflow_mask),.request_underflow_mask(underflow_mask),
        .response_valid(valid_old),.response_ready,
        .response_data(out_old[169:90]),.response_second(out_old[89:10]),.response_tag(out_old[9:8]),
        .response_exceptions(out_old[7:2]),.response_magnitude_increased(out_old[1]),.response_unsupported(out_old[0]));
    palim8087_logarithm #(.ENABLE_ARCTANGENT(1'b1),.ENABLE_VECTORING(1'b1),.ENABLE_EQUAL(1'b1)) new_unit(
        .clk,.initialize,.step_enable,.request_valid,.request_ready(ready_new),.request_x(x),.request_y(y),
        .request_one_plus(one_plus),.request_exponential(exponential),.request_tangent(tangent),
        .request_precision(precision),.request_rounding(rounding),
        .request_overflow_mask(overflow_mask),.request_underflow_mask(underflow_mask),
        .response_valid(valid_new),.response_ready,
        .response_data(out_new[169:90]),.response_second(out_new[89:10]),.response_tag(out_new[9:8]),
        .response_exceptions(out_new[7:2]),.response_magnitude_increased(out_new[1]),.response_unsupported(out_new[0]),
        .arctangent_valid(1'b0),.arctangent_ready(),.arctangent_q67(67'd0),.arctangent_gap(6'd0),
        .arctangent_shift(1'b0),.arctangent_vectoring(1'b0),.arctangent_equal(1'b0),.arctangent_raw_gap(4'd0),
        .arctangent_response_valid(),.arctangent_response_ready(1'b0),.arctangent_data(),.arctangent_working());

    function automatic [63:0] significand(input integer kind);
        reg [63:0] r;
        begin
            r={$urandom,$urandom};
            case(kind%12)
                0:r=64'h8000000000000000;
                1:r=64'hb504f333f9de6484+64'($signed($urandom%5)-2);     // around the root of two
                2:r=64'hffffffffffffffff-64'($urandom%3);
                3:r=64'h8000000000000000+64'($urandom%4);
                4:r=64'h95f619980c4336f7+64'($signed($urandom%5)-2);     // FYL2XP1 limit
                5:r=64'hc90fdaa22168c234+64'($signed($urandom%5)-2);     // FPTAN limit
                6:r={1'b1,63'd0} | (64'd1<<($urandom%63));
                7:r[63]=0;                                               // unnormal or denormal
                8:r=0;
                9:r={1'b1,$urandom,31'd0};
                default:r[63]=1;
            endcase
            significand=r;
        end
    endfunction
    function automatic [14:0] exponent(input integer kind);
        case(kind%10)
            0:exponent=15'd0;
            1:exponent=15'h7fff;
            2:exponent=15'd16383-15'($urandom%20);
            3:exponent=15'd16383-15'($urandom%90);
            4:exponent=15'd16320+15'($signed($urandom%7)-3);              // the tiny threshold
            5:exponent=15'd16382+15'($urandom%4);
            6:exponent=15'($urandom%40);
            7:exponent=15'd32766-15'($urandom%40);
            8:exponent=15'd16383+15'($signed($urandom%400)-200);
            default:exponent=15'($urandom);
        endcase
    endfunction
    initial begin
        if(!$value$plusargs("count=%d",count))count=20000;
        if(!$value$plusargs("seed=%d",seed))seed=1;
        if(!$value$plusargs("mode=%d",mode))mode=-1;
        if(!$value$plusargs("pauses=%d",pauses))pauses=0;
        i=$urandom(seed);
        repeat(2)@(posedge clk);#1 initialize=0;
        for(i=0;i<count;i=i+1)begin
            x={1'($urandom),exponent($urandom),significand($urandom)};
            y={1'($urandom),exponent($urandom),significand($urandom)};
            // Most requests are admitted ones: positive normal X, normal Y.
            if($urandom%6!=0)begin x[79]=($urandom%8)==0;x[63]=1;if(x[78:64]==0 || x[78:64]==15'h7fff)x[78:64]=15'd16383-15'($urandom%70);end
            if($urandom%6!=0)begin y[63]=1;if(y[78:64]==0 || y[78:64]==15'h7fff)y[78:64]=exponent(8);end
            if($urandom%16==0)x[78:0]=0;
            if($urandom%16==0)y[78:0]=0;
            {one_plus,exponential,tangent}=3'd0;
            case(mode<0 ? $urandom%4 : mode)
                1:one_plus=1;
                2:exponential=1;
                3:tangent=1;
                default:;
            endcase
            // The sequencer never sets two of them; a few raw combinations anyway.
            if($urandom%64==0){one_plus,exponential,tangent}=3'($urandom);
            if(one_plus && $urandom%3!=0)x[78:64]=15'd16381-15'($urandom%70);
            if((exponential || tangent) && $urandom%3!=0)x[78:64]=15'd16382-15'($urandom%($urandom%4==0 ? 80 : 20));
            precision=2'($urandom);if(precision==2'd1 && $urandom%8!=0)precision=2'd3;
            rounding=2'($urandom);overflow_mask=1'($urandom);underflow_mask=1'($urandom);
            request_valid=1;timeout=0;cycles=0;#1;
            if(!ready_old || !ready_new)begin $display("FAIL case %0d: a unit is not ready",i);$fatal(1);end
            @(posedge clk);#1 request_valid=0;
            while(!(valid_old && valid_new))begin
                if(pauses!=0)step_enable=($urandom%11)!=0;
                @(posedge clk);#1;cycles=cycles+1;timeout=timeout+1;
                if(timeout>40000)begin $display("FAIL timeout case %0d old %0d new %0d",i,valid_old,valid_new);$fatal(1);end
            end
            step_enable=1;
            if(cycles>longest)longest=cycles;
            if(out_old[0])unsupported=unsupported+1;
            if(out_old!==out_new)begin
                $display("FAIL case %0d: x %h y %h p1 %0d exp %0d tan %0d pc %0d rc %0d om %0d um %0d old %h new %h",
                    i,x,y,one_plus,exponential,tangent,precision,rounding,overflow_mask,underflow_mask,out_old,out_new);
                $fatal(1);
            end
            if($urandom%3==0)repeat($urandom%3)@(posedge clk);
            #1 response_ready=1;@(posedge clk);#1;response_ready=0;
            @(posedge clk);#1;
        end
        $display("PASS logarithm revision: %0d cases, %0d unsupported, longest %0d cycles",count,unsupported,longest);
        $finish;
    end
endmodule
