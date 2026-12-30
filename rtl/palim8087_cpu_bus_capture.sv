// SPDX-License-Identifier: GPL-3.0-or-later
// CPU bus observations at qualified T1/completion events, not a pad sampler.
`timescale 1ns/1ps
module palim8087_cpu_bus_capture #(parameter bit CPU_8088=1'b0)(
    input wire clk,initialize,cpu_step,
    input wire cpu_bus_owned,cycle_start,cycle_complete,cycle_error,
    input wire [2:0] bus_status,
    input wire [1:0] queue_status,
    input wire [19:0] bus_address,
    input wire bus_bhe_n,
    input wire [15:0] bus_read_data,
    output wire fetch_valid,read_valid,
    output wire [19:0] observed_address,
    output wire [1:0] observed_lanes,
    output wire [15:0] observed_data,
    output reg faulted
);
    reg active,stale;
    reg [2:0] kind;
    reg [19:0] address;
    reg [1:0] lanes;
    wire enabled=cpu_step && !initialize && !faulted;
    wire finish=enabled && active && cycle_complete && cpu_bus_owned && !cycle_error;
    wire read_kind=kind==3'b100 || kind==3'b101;
    assign fetch_valid=finish && kind==3'b100 && !stale;
    assign read_valid=finish && kind==3'b101;
    assign observed_address=address;
    assign observed_lanes=lanes;
    assign observed_data=bus_read_data;
    wire [1:0] incoming_lanes=CPU_8088 ? 2'b01 : {!bus_bhe_n,!bus_address[0]};
    always @(posedge clk)begin
        if(initialize)begin active<=0;stale<=0;kind<=0;address<=0;lanes<=0;faulted<=0;end
        else if(enabled)begin
            if(cycle_complete && cpu_bus_owned && !active)faulted<=1;
            if(active && queue_status==2'b10)stale<=1;
            if(active && cycle_complete)begin
                active<=0;
                if(!cpu_bus_owned || cycle_error || (read_kind && lanes==0))faulted<=1;
            end
            if(cycle_start && cpu_bus_owned)begin
                if(active && !cycle_complete)faulted<=1;
                active<=1;stale<=0;kind<=bus_status;address<=bus_address;lanes<=incoming_lanes;
                if((bus_status==3'b100 || bus_status==3'b101) && incoming_lanes==0)faulted<=1;
            end
        end
    end
endmodule
