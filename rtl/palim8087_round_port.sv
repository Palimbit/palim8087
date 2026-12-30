// SPDX-License-Identifier: GPL-3.0-or-later
// A unit's view of the rounder. With SHARED off it holds its own
// palim8087_round, as a standalone unit needs. With SHARED on it hands its
// operands to shared_request and takes the result from shared_response, so the
// numeric slice can keep one rounder for every unit; units never round at the
// same time.
`timescale 1ns/1ps
module palim8087_round_port #(parameter bit SHARED=1'b0) (
    input wire sign,
    input wire [66:0] significand_grs,
    input wire [1:0] precision_control,
    input wire [1:0] rounding_control,
    output wire [63:0] significand,
    output wire carry,
    output wire inexact,
    output wire magnitude_increased,
    output wire unsupported,
    // {sign, significand_grs, precision_control, rounding_control}
    output wire [71:0] shared_request,
    // {significand, carry, inexact, magnitude_increased, unsupported}
    input wire [67:0] shared_response
);
    assign shared_request={sign,significand_grs,precision_control,rounding_control};
    generate if(SHARED)begin:shared
        assign {significand,carry,inexact,magnitude_increased,unsupported}=shared_response;
    end else begin:local_round
        wire [67:0] unused_shared_response=shared_response;
        palim8087_round rounder(.sign(sign),.significand_grs(significand_grs),
            .precision_control(precision_control),.rounding_control(rounding_control),
            .significand(significand),.carry(carry),.inexact(inexact),
            .magnitude_increased(magnitude_increased),.unsupported(unsupported));
    end endgenerate
endmodule
