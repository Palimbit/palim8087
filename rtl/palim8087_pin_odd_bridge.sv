// SPDX-License-Identifier: GPL-3.0-or-later
// Odd8086 segments: byte head, aligned words, byte tail. No speculative ack.
`timescale 1ns/1ps
module palim8087_pin_odd_bridge #(parameter bit PREPARE=1'b1)(
    input wire clk,initialize,cancel,session,terminal_complete,
    input wire client_valid,client_write,client_last_word,client_next_read,client_next_write,
    input wire [15:0] client_next_write_data,
    input wire client_next_last,client_after_next_read,client_after_next_write,client_header_validated,
    input wire [15:0] client_after_next_write_data,
    output wire prepare_valid,prepare_write,prepare_last,prepare_byte,
    output wire [19:0] prepare_address,
    output wire [15:0] prepare_data,
    input wire prepare_ready,
    input wire [19:0] client_address,
    input wire [7:0] client_write_data,
    output wire client_ready,client_error,
    output wire [7:0] client_read_data,
    input wire word_preview_valid,
    input wire [15:0] word_preview_data,
    output wire client_preview_valid,
    output wire [15:0] client_preview_data,
    output wire word_valid,word_write,word_last,word_byte,
    output wire [19:0] word_address,
    output wire [15:0] word_data,
    input wire word_ready,response_valid,
    output wire response_ready,
    input wire [15:0] response_data,
    output wire need_bus,
    output reg faulted
);
    localparam [3:0] LOW=0,HEAD_ISSUE=1,HEAD_WAIT=2,HIGH_WAIT=3,
        BODY_ISSUE=4,BODY_WAIT=5,READ_LOW=6,READ_HIGH=7,WRITE_ACK=8;
    reg [3:0] state;
    reg write_mode,last_word,read_more,body_more,carry_valid,started;
    reg [19:0] base,carry_address;
    reg [15:0] data;
    reg [7:0] carry,following_low;
    reg armed,armed_same,armed_head,armed_more,armed_last,armed_write,adopted_body;
    reg [19:0] armed_address;
    reg [15:0] armed_data;
    wire healthy=!initialize && !cancel && !faulted;
    wire unused_after_high=^client_after_next_write_data[15:8];
    wire unused_preview_high=^word_preview_data[15:8];
    wire high_matches=client_address==base+20'd1 && client_write==write_mode;
    wire carry_matches=client_address==carry_address;
    wire completing_write=state==BODY_WAIT && write_mode && response_valid;
    wire head_preparation=state==HEAD_WAIT && (!write_mode || (client_valid && high_matches));
    wire next_body_preparation=state==BODY_WAIT && body_more && !last_word && client_valid &&
        (!write_mode || (client_next_write && (client_next_last || client_after_next_write)));
    wire next_head_preparation=state==BODY_WAIT && !body_more && !last_word && client_valid &&
        (write_mode ? client_next_write : client_header_validated);
    wire prepared_more=head_preparation ? (write_mode ? client_next_write && !last_word : read_more) :
        (write_mode ? client_after_next_write : client_after_next_read) && !client_next_last;
    assign prepare_valid=PREPARE && healthy && !armed &&
        (head_preparation || next_body_preparation || next_head_preparation);
    assign prepare_write=write_mode;
    assign prepare_address=head_preparation ? base+20'd1 : next_body_preparation ? base+20'd3 : base+20'd2;
    assign prepare_byte=next_head_preparation || !prepared_more;
    assign prepare_last=head_preparation ? last_word : next_body_preparation && client_next_last;
    assign prepare_data=head_preparation ? {prepared_more ? client_next_write_data[7:0] : 8'd0,client_write_data} :
        next_body_preparation ? {prepared_more ? client_after_next_write_data[7:0] : 8'd0,client_next_write_data[15:8]} :
        {8'd0,client_next_write_data[7:0]};
    assign word_valid=healthy && (state==HEAD_ISSUE || state==BODY_ISSUE);
    assign word_write=write_mode;
    assign word_byte=state==HEAD_ISSUE || !body_more;
    assign word_address=state==HEAD_ISSUE ? base : base+20'd1;
    assign word_data=state==HEAD_ISSUE ? {8'd0,data[7:0]} : {body_more ? following_low : 8'd0,data[15:8]};
    assign word_last=last_word && state==BODY_ISSUE;
    assign response_ready=healthy && (state==HEAD_WAIT || state==BODY_WAIT);
    // A low write byte may be staged. High-byte ack requires the physical body
    // or tail to finish T4, even though that cycle may also commit a next low.
    assign client_ready=healthy && ((state==LOW && client_write && (!carry_valid || carry_matches)) ||
        state==READ_LOW || (state==READ_HIGH && high_matches) ||
        ((state==WRITE_ACK || completing_write) && high_matches));
    assign client_read_data=state==READ_HIGH ? data[15:8] : data[7:0];
    assign client_error=faulted;
    assign client_preview_valid=healthy && state==BODY_WAIT && !write_mode && word_preview_valid &&
        client_valid && !client_write && client_address==base;
    assign client_preview_data={word_preview_data[7:0],data[7:0]};
    assign need_bus=started && (session || state!=LOW);
    always @(posedge clk)begin
        if(initialize || cancel)begin
            state<=LOW;write_mode<=0;last_word<=0;read_more<=0;body_more<=0;carry_valid<=0;
            started<=0;base<=0;carry_address<=0;data<=0;carry<=0;following_low<=0;faulted<=0;
            armed<=0;armed_same<=0;armed_head<=0;armed_more<=0;armed_last<=0;armed_write<=0;
            armed_address<=0;armed_data<=0;adopted_body<=0;
        end else if(!faulted)begin
            if(!session && state==LOW)begin started<=0;carry_valid<=0;end
            if(terminal_complete)started<=0;
            if(prepare_valid && prepare_ready)begin
                armed<=1;armed_same<=head_preparation;armed_head<=next_head_preparation;
                armed_more<=prepared_more;armed_last<=head_preparation ? last_word : client_next_last;
                armed_write<=write_mode;armed_address<=head_preparation ? base : base+20'd2;armed_data<=prepare_data;
            end
            case(state)
                LOW:if(client_valid)begin
                    if(!client_address[0] || (carry_valid && (!carry_matches || (client_write && client_write_data!=carry))))faulted<=1;
                    else begin
                        base<=client_address;write_mode<=client_write;last_word<=client_last_word;
                        read_more<=client_next_read && !client_last_word;
                        data<={8'd0,carry_valid ? carry : client_write_data};if(!armed)started<=1;
                        adopted_body<=0;
                        if(armed && !armed_same)begin
                            if(client_address!=armed_address || client_write!=armed_write || client_last_word!=armed_last ||
                                carry_valid==armed_head || (client_write && armed_head && client_write_data!=armed_data[7:0]) ||
                                (!client_write && !armed_head && (client_next_read && !client_last_word)!=armed_more))faulted<=1;
                            else begin
                                armed<=0;carry_valid<=0;body_more<=armed_more;following_low<=armed_data[15:8];
                                adopted_body<=client_write && !armed_head;
                                state<=armed_head ? HEAD_WAIT : client_write ? HIGH_WAIT : BODY_WAIT;
                            end
                        end else if(carry_valid)begin
                            carry_valid<=0;
                            if(client_write)state<=HIGH_WAIT;
                            else begin body_more<=client_next_read && !client_last_word;state<=BODY_ISSUE;end
                        end else state<=HEAD_ISSUE;
                    end
                end
                HEAD_ISSUE:if(word_ready)state<=HEAD_WAIT;
                HEAD_WAIT:if(response_valid)begin
                    if(!write_mode)data[7:0]<=response_data[7:0];
                    if(armed && armed_same)begin
                        armed<=0;body_more<=armed_more;following_low<=armed_data[15:8];
                        if(write_mode)data[15:8]<=armed_data[7:0];
                        state<=BODY_WAIT;
                    end else if(write_mode)state<=HIGH_WAIT;
                    else begin body_more<=read_more;state<=BODY_ISSUE;end
                end
                HIGH_WAIT:if(client_valid)begin
                    if(!high_matches || (adopted_body && client_write_data!=armed_data[7:0]))faulted<=1;
                    else begin
                        data[15:8]<=client_write_data;
                        if(adopted_body)begin state<=BODY_WAIT;adopted_body<=0;end
                        else begin
                            body_more<=client_next_write && !last_word;
                            following_low<=client_next_write_data[7:0];state<=BODY_ISSUE;
                        end
                    end
                end
                BODY_ISSUE:if(word_ready)state<=BODY_WAIT;
                BODY_WAIT:if(response_valid)begin
                    if(body_more)begin
                        carry<=write_mode ? following_low : response_data[15:8];
                        carry_address<=base+20'd2;carry_valid<=1;
                    end
                    if(!write_mode)begin data[15:8]<=response_data[7:0];state<=READ_LOW;end
                    else if(client_valid && client_ready)state<=LOW;
                    else state<=WRITE_ACK;
                    if(last_word)started<=0;
                end
                READ_LOW:if(client_valid && client_ready)begin
                    if(client_address!=base || client_write)faulted<=1;
                    else state<=READ_HIGH;
                end
                READ_HIGH,WRITE_ACK:if(client_valid)begin
                    if(!high_matches || (write_mode && client_write_data!=data[15:8]))faulted<=1;
                    else if(client_ready)state<=LOW;
                end
                default:begin state<=LOW;faulted<=1;end
            endcase
        end
    end
endmodule
