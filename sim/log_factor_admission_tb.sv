// SPDX-License-Identifier: GPL-3.0-or-later
// Combinational domain only. No timing or numeric claims.
`timescale 1ns/1ps
module log_factor_admission_tb;
    reg [79:0] x,y;
    reg [1:0] pc;
    reg plus_one;
    wire [2:0] ok;
    integer checks,e,p,s;
    genvar i;
    generate for(i=0;i<3;i=i+1)begin:profiles
        palim8087_log_pc53 #(.ENABLED_PRECISIONS(4'b1101),
            .ENABLE_TINY_FULL(i!=0),.ENABLE_FACTORS(i!=1)) dut(
            .clk(1'b0),.initialize(1'b0),.step_enable(1'b0),
            .request_valid(1'b0),.request_x(x),.request_y(y),
            .request_one_plus(plus_one),.request_underflow_mask(1'b1),.request_overflow_mask(1'b1),
            .request_precision(pc),.request_rounding(2'd0),
            .supported(ok[i]),.response_ready(1'b0));
    end endgenerate

    task automatic probe(input [79:0] raw,input [2:0] expected);
        begin
            x=raw; #1;
            if(ok!==(pc==1 ? 3'b000 : expected))
                $fatal(1,"admission X=%h Y=%h PC=%d P1=%b got %b expected %b",x,y,pc,plus_one,ok,expected);
            checks=checks+1;
        end
    endtask
    initial begin
        checks=0;
        for(p=0;p<4;p=p+1)begin
            pc=p[1:0];
            y=80'h3fff8000000000000000;
            plus_one=1;
            for(e=0;e<32768;e=e+1)begin
                for(s=0;s<2;s=s+1)
                    probe({s[0],e[14:0],1'b1,{63{s[0]}}},
                          e==0 || e>16381 || (e==16381 && s==1) ? 3'b000 :
                          e>=16368 ? 3'b100 : e>=16305 ? 3'b111 : 3'b110);
            end
            probe(80'h3ff00000000000000001,0);
            probe(80'h3ffd95f619980c4336f7,4);
            probe(80'h3ffd95f619980c4336f8,0);
            probe(80'hbffd95f619980c4336f7,4);
            probe(80'hbffd95f619980c4336f8,0);
            plus_one=0;
            probe(80'h3ffeb504f333f9de6484,4);
            probe(80'h3ffeb504f333f9de6485,4);
            probe(80'h3fffb504f333f9de6483,4);
            probe(80'h3fffb504f333f9de6484,4);
            probe(80'h3fffb504f333f9de6485,4);
            probe(80'h3ffec000000000000000,4); // 3/4
            probe(80'h3ffec000000000000001,4);
            probe(80'h3ffefffe000000000000,4); // 1 - 2^-15
            probe(80'h3ffefffe000000000001,7);
            probe(80'h3ffeffffffffffffffff,7);
            probe(80'h3fff8000000000000000,0);
            probe(80'h3fff8000000000000001,7);
            probe(80'h3fff8000ffffffffffff,7);
            probe(80'h3fff8001000000000000,4); // 1 + 2^-15
            probe(80'h3fff9fffffffffffffff,4);
            probe(80'h3fffa000000000000000,4); // 5/4
            probe(80'hbfff8001000000000000,0);
            probe(80'h4000b504f333f9de6484,4);
            probe(80'h40008000000000000000,0);
            probe(80'h40007000000000000001,0);
            y=80'h7fef8000000000000000;
            probe(80'h4000b504f333f9de6484,4);
            y=80'h7ff08000000000000000;
            probe(80'h4000b504f333f9de6484,4);
            probe(80'h3fffb504f333f9de6484,4);
            y=80'h7ffe8000000000000000;
            probe(80'h4000b504f333f9de6484,4);
            y=80'h7fff8000000000000000;
            probe(80'h4000b504f333f9de6484,0);
            for(e=0;e<32768;e=e+1)begin
                y={e[0],e[14:0],64'h8000000000000000};
                probe(80'h3fff8001000000000000,e==0 || e==32767 ? 0 : 4);
                y[63]=0;
                probe(80'h3fff8001000000000000,0);
            end
        end
        $display("PASS log factor admission %0d",checks);
        $finish;
    end
endmodule
