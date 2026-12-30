// SPDX-License-Identifier: GPL-3.0-or-later
// Pair logical bytes before native word writes; high-byte ack is the commit.
`timescale 1ns/1ps
module palim8087_pin_burst_bridge #(parameter bit CPU_8088=1'b0,parameter bit PACK_ODD_BURSTS=1'b1)(
    input wire clk,initialize,cancel,session,
    input wire word_preview_valid,client_header_validated,
    input wire [15:0] word_preview_data,
    output wire client_preview_valid,
    output wire [15:0] client_preview_data,
    input wire client_valid,client_write,client_last_word,client_next_read,client_next_last,client_next_write,terminal_complete,
    input wire [15:0] client_next_write_data,
    input wire client_after_next_read,client_after_next_write,
    input wire [15:0] client_after_next_write_data,
    output wire prepare_valid,
    input wire prepare_ready,
    output wire [19:0] prepare_address,
    output wire prepare_last,prepare_write,prepare_byte,
    output wire [15:0] prepare_data,
    input wire [19:0] client_address,
    input wire [7:0] client_write_data,
    output wire client_ready,
    output wire [7:0] client_read_data,
    output wire client_error,
    output wire word_valid,
    input wire word_ready,
    output wire word_write,word_last,word_byte,
    output wire [19:0] word_address,
    output wire [15:0] word_data,
    input wire response_valid,
    output wire response_ready,
    input wire [15:0] response_data,
    output wire need_bus,
    output wire faulted
);
    generate if(CPU_8088 || !PACK_ODD_BURSTS)begin:wordwise
        wire unused_after=client_after_next_read ^ client_after_next_write ^ (|client_after_next_write_data);
        assign word_byte=1'b0;
        assign prepare_byte=1'b0;
        palim8087_pin_word_bridge pair_bridge(.*);
    end else begin:host16
        reg selected,odd_segment;
        wire use_odd=selected ? odd_segment : client_address[0];
        always @(posedge clk)begin
            if(initialize || cancel || !session)begin selected<=0;odd_segment<=0;end
            else if(client_valid && !selected)begin selected<=1;odd_segment<=client_address[0];end
        end
        wire  pair_client_preview_valid;
        wire [15:0] pair_client_preview_data;
        wire  pair_prepare_valid;
        wire [19:0] pair_prepare_address;
        wire  pair_prepare_last;
        wire  pair_prepare_write;
        wire [15:0] pair_prepare_data;
        wire  pair_client_ready;
        wire [7:0] pair_client_read_data;
        wire  pair_client_error;
        wire  pair_word_valid;
        wire  pair_word_write;
        wire  pair_word_last;
        wire [19:0] pair_word_address;
        wire [15:0] pair_word_data;
        wire  pair_response_ready;
        wire  pair_need_bus;
        wire  pair_faulted;
        wire odd_prepare_valid,odd_prepare_write,odd_prepare_last,odd_prepare_byte;
        wire [19:0] odd_prepare_address;
        wire [15:0] odd_prepare_data;
        wire  odd_client_ready;
        wire  odd_client_error;
        wire [7:0] odd_client_read_data;
        wire  odd_client_preview_valid;
        wire [15:0] odd_client_preview_data;
        wire  odd_word_valid;
        wire  odd_word_write;
        wire  odd_word_last;
        wire  odd_word_byte;
        wire [19:0] odd_word_address;
        wire [15:0] odd_word_data;
        wire  odd_response_ready;
        wire  odd_need_bus;
        wire  odd_faulted;
        palim8087_pin_word_bridge pair_bridge(
            .clk(clk),
            .initialize(initialize),
            .cancel(cancel),
            .session(session && !use_odd),
            .word_preview_valid(word_preview_valid && !use_odd),
            .client_header_validated(client_header_validated),
            .word_preview_data(word_preview_data),
            .client_preview_valid(pair_client_preview_valid),
            .client_preview_data(pair_client_preview_data),
            .client_valid(client_valid && !use_odd),
            .client_write(client_write),
            .client_last_word(client_last_word),
            .client_next_read(client_next_read),
            .client_next_last(client_next_last),
            .client_next_write(client_next_write),
            .terminal_complete(terminal_complete),
            .client_next_write_data(client_next_write_data),
            .prepare_valid(pair_prepare_valid),
            .prepare_ready(prepare_ready && !use_odd),
            .prepare_address(pair_prepare_address),
            .prepare_last(pair_prepare_last),
            .prepare_write(pair_prepare_write),
            .prepare_data(pair_prepare_data),
            .client_address(client_address),
            .client_write_data(client_write_data),
            .client_ready(pair_client_ready),
            .client_read_data(pair_client_read_data),
            .client_error(pair_client_error),
            .word_valid(pair_word_valid),
            .word_ready(word_ready && !use_odd),
            .word_write(pair_word_write),
            .word_last(pair_word_last),
            .word_address(pair_word_address),
            .word_data(pair_word_data),
            .response_valid(response_valid && !use_odd),
            .response_ready(pair_response_ready),
            .response_data(response_data),
            .need_bus(pair_need_bus),
            .faulted(pair_faulted));
        palim8087_pin_odd_bridge odd_bridge(
            .clk(clk),
            .initialize(initialize),
            .cancel(cancel),
            .session(session && use_odd),
            .terminal_complete(terminal_complete),
            .client_valid(client_valid && use_odd),
            .client_write(client_write),
            .client_last_word(client_last_word),
            .client_next_read(client_next_read),
            .client_next_write(client_next_write),
            .client_next_write_data(client_next_write_data),
            .client_next_last(client_next_last),.client_after_next_read(client_after_next_read),
            .client_after_next_write(client_after_next_write),.client_after_next_write_data(client_after_next_write_data),
            .client_header_validated(client_header_validated),
            .prepare_valid(odd_prepare_valid),.prepare_ready(prepare_ready && use_odd),
            .prepare_address(odd_prepare_address),.prepare_last(odd_prepare_last),.prepare_write(odd_prepare_write),
            .prepare_byte(odd_prepare_byte),.prepare_data(odd_prepare_data),
            .client_address(client_address),
            .client_write_data(client_write_data),
            .client_ready(odd_client_ready),
            .client_error(odd_client_error),
            .client_read_data(odd_client_read_data),
            .word_preview_valid(word_preview_valid && use_odd),
            .word_preview_data(word_preview_data),
            .client_preview_valid(odd_client_preview_valid),
            .client_preview_data(odd_client_preview_data),
            .word_valid(odd_word_valid),
            .word_write(odd_word_write),
            .word_last(odd_word_last),
            .word_byte(odd_word_byte),
            .word_address(odd_word_address),
            .word_data(odd_word_data),
            .word_ready(word_ready && use_odd),
            .response_valid(response_valid && use_odd),
            .response_ready(odd_response_ready),
            .response_data(response_data),
            .need_bus(odd_need_bus),
            .faulted(odd_faulted));
        assign client_preview_valid=use_odd ? odd_client_preview_valid : pair_client_preview_valid;
        assign client_preview_data=use_odd ? odd_client_preview_data : pair_client_preview_data;
        assign prepare_valid=use_odd ? odd_prepare_valid : pair_prepare_valid;
        assign prepare_address=use_odd ? odd_prepare_address : pair_prepare_address;
        assign prepare_last=use_odd ? odd_prepare_last : pair_prepare_last;
        assign prepare_write=use_odd ? odd_prepare_write : pair_prepare_write;
        assign prepare_data=use_odd ? odd_prepare_data : pair_prepare_data;
        assign client_ready=use_odd ? odd_client_ready : pair_client_ready;
        assign client_read_data=use_odd ? odd_client_read_data : pair_client_read_data;
        assign client_error=use_odd ? odd_client_error : pair_client_error;
        assign word_valid=use_odd ? odd_word_valid : pair_word_valid;
        assign word_write=use_odd ? odd_word_write : pair_word_write;
        assign word_last=use_odd ? odd_word_last : pair_word_last;
        assign word_address=use_odd ? odd_word_address : pair_word_address;
        assign word_data=use_odd ? odd_word_data : pair_word_data;
        assign response_ready=use_odd ? odd_response_ready : pair_response_ready;
        assign need_bus=use_odd ? odd_need_bus : pair_need_bus;
        assign faulted=use_odd ? odd_faulted : pair_faulted;
        assign word_byte=use_odd && odd_word_byte;
        assign prepare_byte=use_odd && odd_prepare_byte;
    end endgenerate
endmodule
