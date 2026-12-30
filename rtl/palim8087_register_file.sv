// SPDX-License-Identifier: GPL-3.0-or-later
// Project storage primitive, not an instruction executor or exception unit.
// Source and evidence limits: docs/sources.json and docs/register-file.md.
`timescale 1ns/1ps
module palim8087_register_file (
    input  wire        clk,
    input  wire        initialize,
    input  wire        commit_enable,
    input  wire        top_write,
    input  wire [2:0]  top_next,
    input  wire        data_write,
    input  wire        tag_write,
    input  wire [2:0]  physical_write_index,
    input  wire [79:0] write_data,
    input  wire [1:0]  write_tag,
    input  wire [2:0]  read_a_index,
    input  wire [2:0]  read_b_index,
    output wire [79:0] read_a_data,
    output wire [79:0] read_b_data,
    output wire [1:0]  read_a_tag,
    output wire [1:0]  read_b_tag,
    output reg  [2:0]  stack_top,
    output reg  [15:0] tag_word
);
    reg [79:0] registers [0:7];
    // Truncation implements the documented circular ST(i) addressing.
    wire [2:0] physical_a = stack_top + read_a_index;
    wire [2:0] physical_b = stack_top + read_b_index;
    assign read_a_data = registers[physical_a];
    assign read_b_data = registers[physical_b];
    assign read_a_tag = tag_word[2*physical_a +: 2];
    assign read_b_tag = tag_word[2*physical_b +: 2];

    // Initialization is synchronous and takes precedence over a commit. It
    // intentionally does not clear the payload registers. Power-up payload
    // values are unspecified; an empty tag must gate every consumer.
    always @(posedge clk) begin
        if (initialize) begin
            stack_top <= 3'd0;
            tag_word <= 16'hffff;
        end else if (commit_enable) begin
            if (top_write) stack_top <= top_next;
            if (data_write) registers[physical_write_index] <= write_data;
            if (tag_write) tag_word[2*physical_write_index +: 2] <= write_tag;
        end
    end
endmodule
