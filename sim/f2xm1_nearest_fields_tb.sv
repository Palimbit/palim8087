// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_nearest_fields_tb;
    localparam MAX_VECTORS=16384;
    reg [204:0] vectors[0:MAX_VECTORS-1];
    reg [4095:0] path;
    reg [135:0] product;
    reg [1:0] precision,rounding;
    reg widened;
    reg [63:0] expected;
    wire [66:0] grs;
    wire [63:0] actual;
    wire carry,inexact,magnitude_increased,unsupported;
    integer count,index;
    palim8087_f2xm1_tiny_precision_envelope #(.ENABLE_MINIMUM_EXPONENT(1'b1)) producer(
        .clk(1'b0),.initialize(1'b1),.step_enable(1'b0),.request_valid(1'b0),.request_ready(),
        .request_data(80'd0),.request_precision(2'd0),.request_rounding(2'd0),
        .request_underflow_mask(1'b1),.response_valid(),.response_ready(1'b0),.response_data(),
        .response_unsupported(),.response_ambiguous(),.response_underflow(),.response_c1_known(),.response_c1(),
        .response_cycles(),.working());
    assign grs=producer.masked_fields(product,precision,rounding,widened);
    palim8087_round round_units(.sign(1'b0),.significand_grs(grs),.precision_control(2'd3),
        .rounding_control(rounding),.significand(actual),.carry(carry),.inexact(inexact),
        .magnitude_increased(magnitude_increased),.unsupported(unsupported));
    initial begin
        if(!$value$plusargs("file=%s",path) || !$value$plusargs("count=%d",count))
            $fatal(1,"nearest field fixtures missing");
        if(count<1 || count>MAX_VECTORS)$fatal(1,"invalid nearest field fixture count");
        $readmemh(path,vectors,0,count-1);
        for(index=0;index<count;index=index+1)begin
            {rounding,precision,widened,product,expected}=vectors[index];
            #1;
            if(actual!==expected || carry!==1'b0 || unsupported!==1'b0)
                $fatal(1,"nearest fields vector %0d expected %h got %h",index,expected,actual);
        end
        $display("PASS nearest fields: %0d vectors",count);
        $finish;
    end
endmodule
