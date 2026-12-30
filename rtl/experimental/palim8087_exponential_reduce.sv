// SPDX-License-Identifier: GPL-3.0-or-later
// Own experimental log2(1+2^-i) reduction; generated ceil67 table, NOT native ROM.
// Exact normalized-word contract. Low fields are literal, not sticky tails.
`timescale 1ns/1ps
module palim8087_exponential_reduce #(
    parameter bit EXPERIMENTAL_E8087_PROFILE = 0
) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [67:0] request_value,
    input wire [3:0] request_first_index,
    output wire response_valid,
    input wire response_ready,
    output wire [67:0] response_value,
    output wire [15:0] response_decisions,
    output reg response_unsupported,
    output wire [4:0] response_cycles,
    output wire working
);
    reg active,pending;
    reg [3:0] index;
    reg [67:0] residual;
    reg [15:0] decisions;
    reg [4:0] elapsed;
    localparam [3:0] LAST_INDEX = EXPERIMENTAL_E8087_PROFILE ? 4'd14 : 4'd15;
    // Software observations constrain three deltas to the generated table.
    wire observed_delta = EXPERIMENTAL_E8087_PROFILE &&
        (index == 4'd7 || index == 4'd9 || index == 4'd13);
    wire [67:0] threshold = {1'b0, log_word(index)} + {67'd0, observed_delta};
    wire invalid_input = request_value[67] || (EXPERIMENTAL_E8087_PROFILE && (&request_first_index));
    wire strict_take=residual>threshold;
    wire take=strict_take || (EXPERIMENTAL_E8087_PROFILE && residual==threshold);
    wire [67:0] remaining=take ? residual-threshold : residual;
    assign working=active;
    assign request_ready=!initialize && step_enable && !active && (!pending || response_ready);
    assign response_valid=pending && !initialize;
    assign response_value=residual;
    assign response_decisions=decisions;
    assign response_cycles=elapsed;
    // BEGIN GENERATED MATHEMATICAL CONSTANTS
    function automatic [66:0] log_word(input [3:0] address);
        case(address)
            4'd0:log_word=67'h4ae00d1cfdeb43cfe;
            4'd1:log_word=67'h5269e12f346e2bf93;
            4'd2:log_word=67'h570068e7ef5a1e7e9;
            4'd3:log_word=67'h598fdbeb244c59f34;
            4'd4:log_word=67'h5aeb4dd63bf61cc4e;
            4'd5:log_word=67'h5b9e5a170b48a629c;
            4'd6:log_word=67'h5bf942dbbc2145fe4;
            4'd7:log_word=67'h5c2711b5eab1dd2b7;
            4'd8:log_word=67'h5c3e0ffc29d59318f;
            4'd9:log_word=67'h5c4994dd0fd1507eb;
            4'd10:log_word=67'h5c4f58bde55f0c2be;
            4'd11:log_word=67'h5c523b0a86ff22385;
            4'd12:log_word=67'h5c53ac47e94d8dd53;
            4'd13:log_word=67'h5c5464ec5f4d74ca3;
            4'd14:log_word=67'h5c54c1400b92b919c;
            4'd15:log_word=67'h5c54ef6a3e08941ef;
        endcase
    endfunction
    // END GENERATED MATHEMATICAL CONSTANTS
    always @(posedge clk)begin
        if(initialize)begin active<=0;pending<=0;end
        else begin
            if(pending && response_ready)pending<=0;
            if(request_valid && request_ready)begin
                residual<=request_value[67] ? 68'd0 : request_value;decisions<=0;elapsed<=0;
                index<=request_first_index;
                response_unsupported<=invalid_input;
                active<=!invalid_input;
                pending<=invalid_input;
            end else if(active && step_enable)begin
                elapsed<=elapsed+5'd1;decisions[4'(4'd15-index)]<=take;
                if(index==LAST_INDEX)begin
                    residual<=EXPERIMENTAL_E8087_PROFILE ? remaining<<1 : remaining;
                    active<=0;pending<=1;
                end
                else begin residual<=remaining<<1;index<=index+4'd1;end
            end
        end
    end
endmodule
