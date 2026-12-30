// SPDX-License-Identifier: GPL-3.0-or-later
// Word transfers on multiplexed pins. Digital phases, not analog pad timing.
`timescale 1ns/1ps
module palim8087_pin_word_master #(parameter bit CPU_8088=1'b0)(
    input wire clk,initialize,cancel,cpu_rise,cpu_fall,granted,continue_granted,ready_pin,
    input wire request_valid,
    input wire prepare_valid,prepare_last,prepare_write,prepare_byte,
    input wire [15:0] prepare_data,
    input wire [19:0] prepare_address,
    output wire prepare_ready,
    output wire request_ready,
    input wire request_write,request_last,request_byte,
    input wire [19:0] request_address,
    input wire [15:0] request_data,
    output wire response_valid,
    input wire response_ready,
    output reg [15:0] response_data,
    output wire working,bus_safe,last_cycle,read_sample_valid,
    output wire [15:0] read_sample_data,
    input wire [15:0] ad_in,
    output wire [15:0] ad_out,ad_oe,
    output wire [3:0] a_status_out,
    output wire a_status_oe,bhe_out,bhe_oe,
    output wire [2:0] status_out,
    output wire status_oe,
    output wire controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n,
    output reg faulted
);
    localparam [3:0] IDLE=0,WAIT_BUS=1,ANNOUNCE=2,T1=3,T2=4,T3=5,TW=6,T4=7;
    reg [3:0] state;
    reg write_mode,split,second,byte_mode,ready_sample,aborting,last_word,next_armed,response_pending,next_word,prepared_last,prepared_write;
    reg [15:0] prepared_data;
    reg prepared_byte;
    reg [19:0] prepared_address;
    reg [19:0] address;
    reg [15:0] data;
    reg [7:0] first_read;
    wire driving=granted && !initialize && !faulted;
    wire address_time=state==T1;
    wire transfer_time=state==T2 || state==T3 || state==TW;
    wire upper_byte=!CPU_8088 && ((split && !second) || (byte_mode && address[0]));
    wire [7:0] transfer_byte=second ? data[15:8] : data[7:0];
    wire [15:0] write_bus=!(split || byte_mode) ? data : upper_byte ? {transfer_byte,8'd0} : {8'd0,transfer_byte};
    // Complete on the edge ending final T4; pending retains an unaccepted reply.
    // Data was captured at the terminal T3/Tw fall and remains stable in T4.
    wire completing=state==T4 && cpu_fall && (!split || second) && !cancel && !aborting;
    // Read-only captured sample during final T4, never a completion/ack.
    assign read_sample_valid=!initialize && !cancel && !aborting && !faulted && !write_mode &&
        state==T4 && (!split || second);
    assign read_sample_data=response_data;
    assign response_valid=!initialize && !cancel && (response_pending || completing);
    // The bridge reserves current-reply storage until final T4 completes.
    assign prepare_ready=!initialize && !cancel && !aborting && prepare_write==write_mode && !last_word &&
        state==T4 && (!split || second) && cpu_rise && continue_granted && response_ready;
    assign request_ready=!initialize && !cancel && state==IDLE && !response_valid;
    assign working=state!=IDLE;
    // Once status announces a back-to-back cycle, its T1 must follow even if
    // a cancel or downstream request arrives later in T4.
    assign bus_safe=state==IDLE || state==WAIT_BUS || (state==T4 && cpu_fall && !next_armed);
    assign last_cycle=state==T4 && !next_armed && ((last_word && (!split || second)) || cancel || aborting);
    assign ad_out=address_time ? address[15:0] : CPU_8088 ? {address[15:8],transfer_byte} : write_bus;
    assign ad_oe=!driving ? 16'd0 : address_time || write_mode ? 16'hffff : CPU_8088 ? 16'hff00 : 16'd0;
    assign a_status_out=address_time ? address[19:16] : 4'b1011;
    assign a_status_oe=driving;
    assign bhe_out=address_time ? (CPU_8088 || (byte_mode ? !address[0] : (split && second))) : 1'b1;
    assign bhe_oe=driving;
    assign status_out=(state==ANNOUNCE || (state==T4 && next_armed) || state==T1 || state==T2 ||
        ((state==T3 || state==TW) && !ready_sample)) ? (write_mode ? 3'b110 : 3'b101) : 3'b111;
    assign status_oe=driving;
    assign controller_ale=driving && address_time;
    assign controller_den=driving && (transfer_time || state==T4);
    assign controller_dt_r=write_mode;
    assign controller_mrdc_n=!(driving && !write_mode && transfer_time);
    assign controller_mwtc_n=!(driving && write_mode && (state==T3 || state==TW));
    always @(posedge clk)begin
        if(initialize)begin
            state<=IDLE;response_pending<=0;response_data<=0;write_mode<=0;split<=0;second<=0;byte_mode<=0;
            prepared_byte<=0;
            ready_sample<=0;aborting<=0;last_word<=0;next_armed<=0;next_word<=0;prepared_last<=0;prepared_write<=0;prepared_data<=0;prepared_address<=0;address<=0;data<=0;first_read<=0;faulted<=0;
        end else begin
            if(response_valid && response_ready)response_pending<=0;
            if(cpu_rise && cpu_fall)faulted<=1;
            if(cancel)begin
                response_pending<=0;aborting<=1;
                if(state==IDLE || state==WAIT_BUS)state<=IDLE;
            end
            if(request_valid && request_ready)begin
                address<=request_address;data<=request_data;write_mode<=request_write;
                split<=CPU_8088 || request_address[0];second<=0;aborting<=0;last_word<=request_last;
                if(request_byte)split<=0;
                byte_mode<=request_byte;
                state<=cpu_rise && continue_granted ? ANNOUNCE : WAIT_BUS;response_data<=0;
            end
            if(cpu_rise)begin
                if(state==WAIT_BUS && continue_granted && !cancel && !aborting)state<=ANNOUNCE;
                if(state==T2 || state==T3 || state==TW)ready_sample<=ready_pin;
                if(state==T4 && split && !second && continue_granted && !cancel && !aborting)begin next_armed<=1;next_word<=0;end
                if(prepare_valid && prepare_ready)begin
                    next_armed<=1;next_word<=1;prepared_address<=prepare_address;prepared_last<=prepare_last;prepared_write<=prepare_write;prepared_data<=prepare_data;
                    prepared_byte<=prepare_byte;
                end
            end
            if(cpu_fall)begin
                case(state)
                    ANNOUNCE:begin state<=T1;ready_sample<=0;end
                    T1:state<=T2;
                    T2:state<=T3;
                    T3,TW:if(ready_sample)begin
                        state<=T4;
                        if(!write_mode)begin
                            if(byte_mode)response_data<={8'd0,upper_byte ? ad_in[15:8] : ad_in[7:0]};
                            else if(!split)response_data<=ad_in;
                            else if(!second)first_read<=upper_byte ? ad_in[15:8] : ad_in[7:0];
                            else response_data<={ad_in[7:0],first_read};
                        end
                    end else state<=TW;
                    T4:begin
                        if(next_armed)begin
                            if(next_word)begin
                                address<=prepared_address;last_word<=prepared_last;write_mode<=prepared_write;data<=prepared_data;split<=CPU_8088 || prepared_address[0];second<=0;byte_mode<=0;
                                if(prepared_byte)split<=0;
                                byte_mode<=prepared_byte;
                                if(!cancel && !aborting)response_pending<=!response_ready;
                            end else begin address<=address+20'd1;second<=1;end
                            state<=T1;ready_sample<=0;next_armed<=0;next_word<=0;
                        end else if(cancel || aborting)state<=IDLE;
                        else if(split && !second)begin address<=address+20'd1;second<=1;state<=WAIT_BUS;end
                        else begin state<=IDLE;response_pending<=!response_ready;end
                    end
                    default:;
                endcase
            end
            if(!granted && state!=IDLE && state!=WAIT_BUS)faulted<=1;
        end
    end
endmodule
