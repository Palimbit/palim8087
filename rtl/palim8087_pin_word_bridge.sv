// SPDX-License-Identifier: GPL-3.0-or-later
// Pair logical bytes before native word writes; high-byte ack is the commit.
`timescale 1ns/1ps
module palim8087_pin_word_bridge(
    input wire clk,initialize,cancel,session,
    input wire word_preview_valid,client_header_validated,
    input wire [15:0] word_preview_data,
    output wire client_preview_valid,
    output wire [15:0] client_preview_data,
    input wire client_valid,client_write,client_last_word,client_next_read,client_next_last,client_next_write,terminal_complete,
    input wire [15:0] client_next_write_data,
    output wire prepare_valid,
    input wire prepare_ready,
    output wire [19:0] prepare_address,
    output wire prepare_last,prepare_write,
    output wire [15:0] prepare_data,
    input wire [19:0] client_address,
    input wire [7:0] client_write_data,
    output wire client_ready,
    output wire [7:0] client_read_data,
    output wire client_error,
    output wire word_valid,
    input wire word_ready,
    output wire word_write,word_last,
    output wire [19:0] word_address,
    output wire [15:0] word_data,
    input wire response_valid,
    output wire response_ready,
    input wire [15:0] response_data,
    output wire need_bus,
    output reg faulted
);
    localparam [2:0] LOW=0,WRITE_HIGH=1,ISSUE=2,WAIT_WORD=3,READ_LOW=4,READ_HIGH=5,WRITE_ACK=6;
    reg [2:0] state;
    reg write_mode,started,last_word,read_more,read_next_last,prefetched,prefetch_last,prefetch_write,adopted_write,write_more,write_next_last;
    reg [15:0] write_next_data,prefetch_data;
    reg [19:0] prefetch_address;
    reg [19:0] base;
    reg [15:0] data;
    wire healthy=!initialize && !cancel && !faulted;
    wire address_matches=client_address==base+20'd1 && client_write==write_mode;
    wire direct_read=state==LOW && client_valid && !client_write && !prefetched;
    wire direct_write=state==WRITE_HIGH && client_valid && address_matches && !adopted_write;
    wire completing_write=state==WAIT_WORD && write_mode && response_valid;
    // A prepared word reserves the next response while WAIT_WORD keeps its
    // current response slot available through the ending T4 edge.
    assign prepare_valid=healthy && state==WAIT_WORD && (write_mode ? write_more : (read_more || (client_header_validated && client_preview_valid))) && !prefetched;
    assign client_preview_valid=healthy && state==WAIT_WORD && !write_mode && word_preview_valid &&
        client_valid && !client_write && client_address==base;
    assign client_preview_data=word_preview_data;
    assign prepare_address=base+20'd2;
    assign prepare_last=write_mode ? write_next_last : read_next_last;
    assign prepare_write=write_mode;
    assign prepare_data=write_next_data;
    assign word_valid=healthy && (state==ISSUE || direct_read || direct_write);
    assign word_write=direct_read ? 1'b0 : write_mode;
    assign word_last=direct_read ? client_last_word : last_word;
    assign word_address=direct_read ? client_address : base;
    assign word_data=direct_write ? {client_write_data,data[7:0]} : data;
    assign response_ready=healthy && state==WAIT_WORD;
    assign client_ready=healthy && ((state==LOW && client_write) || state==READ_LOW ||
        (state==READ_HIGH && address_matches) || ((state==WRITE_ACK || completing_write) && address_matches));
    assign client_read_data=state==READ_HIGH ? data[15:8] : data[7:0];
    assign client_error=faulted;
    assign need_bus=started && (session || state!=LOW);
    always @(posedge clk)begin
        if(initialize)begin state<=LOW;write_mode<=0;started<=0;last_word<=0;read_more<=0;read_next_last<=0;prefetched<=0;prefetch_last<=0;prefetch_write<=0;adopted_write<=0;write_more<=0;write_next_last<=0;write_next_data<=0;prefetch_data<=0;prefetch_address<=0;base<=0;data<=0;faulted<=0;end
        else if(cancel)begin state<=LOW;started<=0;prefetched<=0;faulted<=0;end
        else if(!faulted)begin
            if(!session && state==LOW)started<=0;
            if(terminal_complete)started<=0;
            if(prepare_valid && prepare_ready)begin
                prefetched<=1;prefetch_address<=prepare_address;prefetch_last<=prepare_last;prefetch_write<=prepare_write;prefetch_data<=prepare_data;
            end
            if(state==WAIT_WORD && write_mode && client_valid && address_matches && client_next_write && !write_more)begin
                write_more<=1;write_next_data<=client_next_write_data;write_next_last<=client_next_last;
            end
            case(state)
                LOW:if(client_valid)begin
                    base<=client_address;write_mode<=client_write;last_word<=client_last_word;data<={8'd0,client_write_data};
                    read_more<=client_next_read;read_next_last<=client_next_last;write_more<=0;adopted_write<=0;
                    if(prefetched)begin
                        if(client_write!=prefetch_write || client_address!=prefetch_address || client_last_word!=prefetch_last ||
                            (client_write && client_write_data!=prefetch_data[7:0]))faulted<=1;
                        else begin state<=client_write ? WRITE_HIGH : WAIT_WORD;adopted_write<=client_write;prefetched<=0;end
                    end else begin
                        started<=1;state<=client_write ? WRITE_HIGH : word_valid && word_ready ? WAIT_WORD : ISSUE;
                    end
                end
                WRITE_HIGH:if(client_valid)begin
                    if(!address_matches || (adopted_write && client_write_data!=prefetch_data[15:8]))faulted<=1;
                    else begin data[15:8]<=client_write_data;state<=adopted_write || (word_valid && word_ready) ? WAIT_WORD : ISSUE;end
                end
                ISSUE:if(word_ready)state<=WAIT_WORD;
                WAIT_WORD:if(response_valid)begin
                    if(last_word)started<=0;
                    if(!write_mode)data<=response_data;
                    if(write_mode && client_valid && address_matches)state<=LOW;
                    else state<=write_mode ? WRITE_ACK : READ_LOW;
                end
                READ_LOW:if(client_valid && client_ready)begin
                    if(client_address!=base || client_write)faulted<=1;
                    else state<=READ_HIGH;
                end
                READ_HIGH,WRITE_ACK:if(client_valid)begin
                    if(!address_matches)faulted<=1;
                    else if(client_ready)state<=LOW;
                end
                default:begin state<=LOW;faulted<=1;end
            endcase
        end
    end
endmodule
