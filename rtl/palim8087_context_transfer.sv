// SPDX-License-Identifier: GPL-3.0-or-later
// Normalized 14/94-byte context transport, NOT a CPU instruction executor.
// Caller owns exclusive RAM access and architectural side effects; see docs.
`timescale 1ns/1ps
module palim8087_context_transfer #(parameter bit PREPARE_WRITES=1'b0) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire request_load,request_full,request_supported,
    input wire [111:0] request_environment,
    // Ordered little-endian words. No addresses or physical bus protocol.
    output wire next_write_valid,
    output wire [15:0] next_write_data,
    output wire after_next_write_valid,
    output wire [15:0] after_next_write_data,
    output wire memory_write_valid,
    input wire memory_write_ready,
    output wire [15:0] memory_write_data,
    output wire [5:0] memory_word_index,
    input wire memory_read_valid,
    output wire memory_read_ready,
    input wire [15:0] memory_read_data,
    // Directly compatible with the project's compact register-store port.
    output wire register_request_valid,
    input wire register_request_ready,
    output wire register_request_write,
    output wire [2:0] register_slot,register_limb,
    output wire [15:0] register_write_data,
    input wire register_response_valid,
    output wire register_response_ready,
    input wire [15:0] register_read_data,
    input wire register_response_error,
    // Admission after receiving all seven environment words, before payload.
    output wire header_valid,
    input wire header_ready,header_supported,
    // Restore environment only after the full input and all payload writes.
    output wire restore_valid,
    input wire restore_ready,
    output wire [111:0] restored_environment,
    // One enabled-edge pulse: apply mask-all (environment) or INIT (full).
    output wire save_committed,
    output reg context_full,
    output wire response_valid,
    input wire response_ready,
    output reg response_error,
    output reg response_rejected,
    output wire working
);
    localparam [3:0] IDLE=0,SAVE_ENV=1,SAVE_REQUEST=2,SAVE_WAIT=3,SAVE_WORD=4,
        LOAD_WORD=5,LOAD_REQUEST=6,LOAD_WAIT=7,RESTORE=8,REPORT=9,HEADER=10;
    reg [3:0] state;
    reg [111:0] environment;
    reg [15:0] staged_payload [0:39];
    reg [15:0] output_word;
    reg [5:0] word_index,payload_index;
    reg [2:0] logical_slot,limb;
    reg [2:0] saved_top;
    reg look_inflight,look_valid,look_error;
    reg [15:0] look_data;
    reg look_second,look2_valid,look2_error;
    reg [15:0] look2_data;
    wire enabled=step_enable && !initialize;
    wire last_word=context_full ? word_index==6'd46 : word_index==6'd6;
    assign request_ready=enabled && state==IDLE;
    assign working=state!=IDLE;
    assign memory_write_valid=enabled && (state==SAVE_ENV || state==SAVE_WORD);
    assign memory_write_data=state==SAVE_ENV ? environment[16*word_index +: 16] : output_word;
    assign memory_word_index=word_index;
    assign memory_read_ready=enabled && state==LOAD_WORD;
    // The legacy path starts a local read on outgoing-word acknowledgement.
    // Optional preparation may read ahead, retaining data/errors separately
    // without advancing the outgoing index or publishing a save effect.
    wire advance_save=memory_write_valid && memory_write_ready && context_full &&
        ((state==SAVE_ENV && word_index==6'd6) || (state==SAVE_WORD && !last_word));
    wire second_look=look_valid && !look_error && !look2_valid &&
        ((state==SAVE_ENV && word_index==6'd6) || (state==SAVE_WORD && word_index<6'd45));
    wire look_request=PREPARE_WRITES && enabled && context_full && !look_inflight &&
        ((!look_valid && ((state==SAVE_ENV && word_index>=6'd5) || (state==SAVE_WORD && !last_word))) || second_look);
    wire advance_request=advance_save && !PREPARE_WRITES;
    wire advance_limb=(advance_request || look_request) && state==SAVE_WORD;
    assign next_write_valid=PREPARE_WRITES && enabled && memory_write_valid && !last_word &&
        ((state==SAVE_ENV && word_index<6'd6) || (look_valid && !look_error));
    assign next_write_data=state==SAVE_ENV && word_index<6'd6 ? environment[16*(32'(word_index)+1) +: 16] : look_data;
    assign after_next_write_valid=PREPARE_WRITES && enabled && memory_write_valid &&
        (context_full ? word_index<6'd45 : word_index<6'd5) &&
        ((state==SAVE_ENV && word_index<6'd5) ||
         (state==SAVE_ENV && word_index==6'd5 && look_valid && !look_error) ||
         (look_valid && !look_error && look2_valid && !look2_error));
    assign after_next_write_data=state==SAVE_ENV && word_index<6'd5 ? environment[16*(32'(word_index)+2) +: 16] :
        state==SAVE_ENV && word_index==6'd5 ? look_data : look2_data;
    wire [3:0] ahead_limb={1'b0,limb}+(second_look ? 4'd2 : 4'd1);
    assign register_request_valid=enabled && (state==SAVE_REQUEST || state==LOAD_REQUEST || advance_request || look_request);
    assign register_request_write=state==LOAD_REQUEST;
    assign register_slot=saved_top+logical_slot+3'(advance_limb && ahead_limb>=4'd5);
    assign register_limb=advance_limb ? 3'(ahead_limb>=4'd5 ? ahead_limb-4'd5 : ahead_limb) :
        (look_request && state==SAVE_ENV && second_look) ? 3'd1 : limb;
    assign register_write_data=staged_payload[payload_index];
    // RAM replies drain on service-clock edges even during a step pause.
    // A consumed reply changes the FSM once; publication remains step gated.
    assign register_response_ready=!initialize && (state==SAVE_WAIT || state==LOAD_WAIT || look_inflight);
    assign restore_valid=enabled && state==RESTORE;
    assign header_valid=enabled && state==HEADER;
    assign restored_environment=environment;
    assign save_committed=memory_write_valid && memory_write_ready && last_word;
    assign response_valid=state==REPORT && !initialize;

    task advance_output;
        begin
            look_valid<=look2_valid;look_error<=look2_error;look_data<=look2_data;look2_valid<=0;
            // An outstanding second reply becomes the first lookahead after
            // advancing the outgoing word, including same-edge admission/reply.
            if((look_inflight && look_second) || (look_request && register_request_ready && second_look))look_second<=0;
            if(look_inflight && look_second && register_response_valid)begin
                look_valid<=1;look_error<=register_response_error;look_data<=register_read_data;
            end
            if(PREPARE_WRITES && (look_valid || (look_inflight && register_response_valid)))begin
                if(look_valid ? look_error : register_response_error)begin response_error<=1;state<=REPORT;end
                else begin output_word<=look_valid ? look_data : register_read_data;state<=SAVE_WORD;end
            end else state<=(look_inflight || (register_request_valid && register_request_ready)) ? SAVE_WAIT : SAVE_REQUEST;
        end
    endtask

    always @(posedge clk) begin
        if (initialize) begin
            state<=IDLE;
            context_full<=0;
            response_error<=0;
            response_rejected<=0;
            environment<=0;
            word_index<=0;
            payload_index<=0;
            logical_slot<=0;
            limb<=0;
            saved_top<=0;
            output_word<=0;look_inflight<=0;look_valid<=0;look_error<=0;look_data<=0;
            look_second<=0;look2_valid<=0;look2_error<=0;look2_data<=0;
        end else begin
            if (state==REPORT && response_ready) state<=IDLE;
            if(look_request && register_request_ready)look_inflight<=1;
            if(look_request && register_request_ready)look_second<=second_look;
            if(look_inflight && register_response_valid)begin
                look_inflight<=0;
                if(state==SAVE_ENV || state==SAVE_WORD)begin
                    if(look_second)begin look2_valid<=1;look2_error<=register_response_error;look2_data<=register_read_data;end
                    else begin look_valid<=1;look_error<=register_response_error;look_data<=register_read_data;end
                end
            end
            if ((state==SAVE_WAIT || state==LOAD_WAIT) && register_response_valid) begin
                if (register_response_error) begin
                    response_error<=1;
                    state<=REPORT;
                end else if (state==SAVE_WAIT) begin
                    output_word<=register_read_data;
                    state<=SAVE_WORD;
                end else if (payload_index==6'd39) state<=RESTORE;
                else begin
                    payload_index<=payload_index+6'd1;
                    if (limb==3'd4) begin limb<=0;logical_slot<=logical_slot+3'd1;end
                    else limb<=limb+3'd1;
                    state<=LOAD_REQUEST;
                end
            end
            if (enabled) begin
                case (state)
                    IDLE: if (request_valid) begin
                        context_full<=request_full;
                        response_error<=0;
                        response_rejected<=0;
                        word_index<=0;
                        payload_index<=0;
                        logical_slot<=0;
                        limb<=0;
                        environment<=request_environment;
                        saved_top<=request_environment[29:27];
                        if(!request_supported) begin
                            response_error<=1;response_rejected<=1;state<=REPORT;
                        end else state<=request_load ? LOAD_WORD : SAVE_ENV;
                    end
                    SAVE_ENV: if (memory_write_ready) begin
                        if (word_index==6'd6) begin
                            if (context_full) begin word_index<=7;advance_output();end
                            else state<=REPORT;
                        end else word_index<=word_index+6'd1;
                    end
                    SAVE_REQUEST: if (register_request_ready) state<=SAVE_WAIT;
                    SAVE_WORD: if (memory_write_ready) begin
                        if (last_word) state<=REPORT;
                        else begin
                            word_index<=word_index+6'd1;
                            if (limb==3'd4) begin limb<=0;logical_slot<=logical_slot+3'd1;end
                            else limb<=limb+3'd1;
                            advance_output();
                        end
                    end
                    LOAD_WORD: if (memory_read_valid) begin
                        if (word_index<6'd7) environment[16*word_index +: 16]<=memory_read_data;
                        else staged_payload[word_index-6'd7]<=memory_read_data;
                        if (word_index==6'd1) saved_top<=memory_read_data[13:11];
                        if (word_index==6'd6) begin
                            if (context_full) word_index<=7;
                            state<=HEADER;
                        end else if (last_word) state<=LOAD_REQUEST;
                        else word_index<=word_index+6'd1;
                    end
                    HEADER: if (header_ready) begin
                        if (!header_supported) begin
                            response_error<=1;
                            response_rejected<=1;
                            state<=REPORT;
                        end else state<=context_full ? LOAD_WORD : RESTORE;
                    end
                    LOAD_REQUEST: if (register_request_ready) state<=LOAD_WAIT;
                    RESTORE: if (restore_ready) state<=REPORT;
                    default: ;
                endcase
            end
        end
    end
endmodule
