// SPDX-License-Identifier: GPL-3.0-or-later
// Alternative internal storage: five little-endian 16-bit limbs per payload.
// This is a project implementation choice, not a claim about Intel circuitry.
`timescale 1ns/1ps
module palim8087_serial_register_file #(
    // The lint engine ignores synthesis attributes; Quartus uses this parameter.
    /* verilator lint_off UNUSEDPARAM */
    parameter RAM_STYLE="M9K"
    /* verilator lint_on UNUSEDPARAM */
) (
    input wire clk, initialize, step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_write,
    input wire [2:0] request_slot, request_limb,
    input wire [15:0] request_data,
    output wire response_valid,
    input wire response_ready,
    output wire [15:0] response_data,
    output reg response_error,
    // Metadata commit is independent of limb transfers. The future sequencer
    // must only publish a valid tag after all required payload limbs commit.
    input wire state_commit, top_write, tag_write,
    input wire [2:0] top_next, tag_index,
    input wire [1:0] tag_data,
    // Caller serializes this full metadata publication after payload writes.
    input wire context_restore,
    input wire [2:0] context_top,
    input wire [15:0] context_tags,
    output reg [2:0] stack_top,
    output reg [15:0] tag_word
);
    (* ramstyle=RAM_STYLE *) reg [15:0] payload [0:63];
    reg [15:0] read_data, written_data;
    reg response_pending, response_was_write;
    wire [5:0] address={request_slot,2'b00} + {3'b000,request_slot} + {3'b000,request_limb};
    wire address_valid=request_limb<3'd5;
    assign response_valid=response_pending && !initialize;
    assign request_ready=step_enable && !initialize && (!response_pending || response_ready);
    wire accept=request_valid && request_ready;
    assign response_data=response_error ? 16'd0 : response_was_write ? written_data : read_data;

    // RAM payload and its read register deliberately have no initialization.
    // Validity is owned by response_valid and architectural tags.
    always @(posedge clk) begin
        if (accept && address_valid) begin
            if (request_write) payload[address]<=request_data;
            // Reading on writes permits a common synchronous RAM port. Its
            // read-during-write value is unobserved: write replies are forwarded.
            read_data<=payload[address];
        end
    end
    always @(posedge clk) begin
        if (initialize) begin
            response_pending<=0;
            response_error<=0;
            response_was_write<=0;
            stack_top<=0;
            tag_word<=16'hffff;
        end else begin
            // Response consumption is a service-clock handshake even if no
            // new requests are enabled; this prevents duplicated consumption.
            if (response_pending && response_ready) response_pending<=0;
            if (accept) begin
                response_pending<=1;
                response_error<=!address_valid;
                response_was_write<=request_write;
                if (request_write) written_data<=request_data;
            end
            if (step_enable && context_restore) begin
                stack_top<=context_top;
                tag_word<=context_tags;
            end else if (step_enable && state_commit) begin
                if (top_write) stack_top<=top_next;
                if (tag_write) tag_word[2*tag_index +: 2]<=tag_data;
            end
        end
    end
endmodule
