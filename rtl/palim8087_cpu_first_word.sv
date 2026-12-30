// SPDX-License-Identifier: GPL-3.0-or-later
// Consume the two already observed CPU operand bytes once; never reread them.
`timescale 1ns/1ps
module palim8087_cpu_first_word(
    input wire clk,initialize,
    input wire command_start,command_seed,
    input wire [19:0] command_address,
    input wire [15:0] command_word,
    input wire client_valid,client_write,
    input wire [19:0] client_address,
    input wire [7:0] client_write_data,
    output wire client_ready,
    output wire [7:0] client_read_data,
    output wire client_error,
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error
);
    reg [1:0] remaining;
    reg [19:0] base;
    reg [15:0] word_data;
    wire low_hit=remaining[0] && client_address==base;
    wire high_hit=remaining[1] && client_address==base+20'd1;
    wire hit=!client_write && (low_hit || high_hit);
    assign client_ready=!initialize && (hit || memory_ready);
    assign client_read_data=hit ? (low_hit ? word_data[7:0] : word_data[15:8]) : memory_read_data;
    assign client_error=!hit && memory_error;
    assign memory_valid=!initialize && client_valid && !hit;
    assign memory_write=client_write;
    assign memory_address=client_address;
    assign memory_write_data=client_write_data;
    always @(posedge clk)begin
        if(initialize)begin remaining<=0;base<=0;word_data<=0;end
        else if(command_start)begin remaining<=command_seed ? 2'b11 : 2'b00;base<=command_address;word_data<=command_word;end
        else if(client_valid && client_ready && hit)begin
            if(low_hit)remaining[0]<=0;
            else remaining[1]<=0;
        end
    end
endmodule
