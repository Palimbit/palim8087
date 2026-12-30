// SPDX-License-Identifier: GPL-3.0-or-later
// Synchronous digital pin profile: phase strobes must already meet setup/hold.
`timescale 1ns/1ps
module palim8087_cpu_pin_sampler(
    input wire clk,initialize,cpu_rise,cpu_fall,cpu_owned,
    input wire [15:0] ad,
    input wire [3:0] a_status,
    input wire bhe_status,
    input wire [2:0] status,
    input wire [1:0] qs,
    output reg observed_step,cycle_start,cycle_complete,
    output reg [19:0] address,
    output reg [2:0] kind,
    output reg bhe_n,
    output reg [15:0] data,
    output reg [1:0] queue_status,
    output reg faulted
);
    localparam [1:0] IDLE=0,ADDRESS=1,ACTIVE=2;
    reg [1:0] state;
    reg start_pending,passive_seen;
    always @(posedge clk)begin
        observed_step<=0;cycle_start<=0;cycle_complete<=0;
        if(initialize)begin
            state<=IDLE;start_pending<=0;passive_seen<=0;address<=0;kind<=7;bhe_n<=1;data<=0;queue_status<=0;faulted<=0;
        end else if(!faulted)begin
            if(cpu_rise && cpu_fall)faulted<=1;
            // A waited cycle may show passive status only around its last
            // sampling rise; remember it so the next fall still ends T3/Tw.
            if(cpu_rise && state==ACTIVE && status==7)passive_seen<=1;
            if(cpu_rise && cpu_owned)begin
                if(state==IDLE && status!=7 && status!=3)begin kind<=status;state<=ADDRESS;end
                else if(state==ADDRESS)begin
                    address<={a_status,ad};bhe_n<=bhe_status;start_pending<=1;state<=ACTIVE;
                end
            end
            if(cpu_fall)begin
                observed_step<=1;queue_status<=qs;
                cycle_start<=start_pending;start_pending<=0;
                if(state==ACTIVE && (status==7 || passive_seen))begin
                    passive_seen<=0;
                    if(!cpu_owned)faulted<=1;
                    else begin cycle_complete<=1;data<=ad;state<=IDLE;end
                end
                if(state!=IDLE && !cpu_owned)faulted<=1;
            end
        end
    end
endmodule
