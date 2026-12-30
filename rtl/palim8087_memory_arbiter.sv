// SPDX-License-Identifier: GPL-3.0-or-later
// Two internal byte clients; ownership lasts until the owner's session ends.
`timescale 1ns/1ps
module palim8087_memory_arbiter (
    input wire clk,initialize,
    input wire a_request,a_valid,a_write,
    input wire [19:0] a_address,
    input wire [7:0] a_write_data,
    output wire a_ready,
    output wire [7:0] a_read_data,
    output wire a_error,
    input wire b_request,b_valid,b_write,
    input wire [19:0] b_address,
    input wire [7:0] b_write_data,
    output wire b_ready,
    output wire [7:0] b_read_data,
    output wire b_error,
    output reg owner_valid,owner_b,
    output wire memory_valid,
    input wire memory_ready,
    output wire memory_write,
    output wire [19:0] memory_address,
    output wire [7:0] memory_write_data,
    input wire [7:0] memory_read_data,
    input wire memory_error
);
    reg prefer_b;
    wire selected=!initialize && owner_valid && (owner_b ? b_request : a_request);
    assign memory_valid=selected && (owner_b ? b_valid : a_valid);
    assign memory_write=owner_b ? b_write : a_write;
    assign memory_address=owner_b ? b_address : a_address;
    assign memory_write_data=owner_b ? b_write_data : a_write_data;
    assign a_ready=selected && !owner_b && memory_ready;
    assign b_ready=selected && owner_b && memory_ready;
    assign a_read_data=selected && !owner_b ? memory_read_data : 8'd0;
    assign b_read_data=selected && owner_b ? memory_read_data : 8'd0;
    assign a_error=selected && !owner_b && memory_error;
    assign b_error=selected && owner_b && memory_error;
    always @(posedge clk)begin
        if(initialize)begin owner_valid<=0;owner_b<=0;prefer_b<=0;end
        else if(owner_valid)begin
            if(!(owner_b ? b_request : a_request))begin owner_valid<=0;prefer_b<=!owner_b;end
        end else if(a_request || b_request)begin
            owner_valid<=1;owner_b<=b_request && (!a_request || prefer_b);
        end
    end
endmodule
