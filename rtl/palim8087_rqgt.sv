// SPDX-License-Identifier: GPL-3.0-or-later
// Three-pulse RQ/GT0 requester and RQ/GT1 relay; open-drain enables only.
`timescale 1ns/1ps
module palim8087_rqgt(
    input wire clk,initialize,cpu_rise,cpu_fall,
    input wire rq0_n,rq1_n,need_bus,bus_safe,
    output wire rq0_drive_low,rq1_drive_low,self_granted,cpu_owned,
    output wire other_granted,continue_granted,
    output reg faulted
);
    localparam [3:0] IDLE=0,REQUEST=1,WAIT_GRANT=2,GUARD=3,SELF=4,
        GRANT_OTHER=5,OTHER=6,RECLAIM=7,RELEASE_DELAY=8,RELEASE=9,DEAD=10,FWD1=11;
    reg [3:0] state;
    reg rq0_sample,rq1_sample,last1,other_pending,release_armed,forwarded;
    assign rq0_drive_low=!initialize && (state==REQUEST || state==RELEASE);
    assign rq1_drive_low=!initialize && state==GRANT_OTHER;
    assign self_granted=!initialize && state==SELF;
    // rq1_n is inspected at the same rise that may announce the next cycle.
    // A request after that rise waits for the already announced cycle.
    // A sampled CPU grant enters GUARD at the fall. At the following rise
    // ownership and the master's status announcement may start together;
    // the first T1 is the following fall, not one whole clock later.
    assign continue_granted=!initialize && (state==SELF || state==GUARD || state==RECLAIM) && need_bus && !other_pending && rq1_n;
    assign other_granted=!initialize && state==OTHER;
    // DEAD still prevents a new exchange, but our release pulse has ended:
    // the CPU can announce its next cycle and must already be observable.
    assign cpu_owned=!initialize && (state==IDLE || state==REQUEST || state==WAIT_GRANT || state==DEAD);
    always @(posedge clk)begin
        if(initialize)begin
            state<=IDLE;rq0_sample<=1;rq1_sample<=1;last1<=1;other_pending<=0;release_armed<=0;forwarded<=0;faulted<=0;
        end else begin
            if(cpu_rise && cpu_fall)faulted<=1;
            if(cpu_rise)begin
                if(state==GUARD || (state==RECLAIM && need_bus))state<=SELF;
                rq0_sample<=rq0_n;rq1_sample<=rq1_n;last1<=rq1_n;
                if(!rq1_n && last1 && !rq1_drive_low && state!=OTHER && state!=RECLAIM)other_pending<=1;
            end
            if(cpu_fall)begin
                case(state)
                    IDLE:if((need_bus || other_pending) && rq0_sample)begin state<=REQUEST;forwarded<=other_pending;end
                    REQUEST:state<=WAIT_GRANT;
                    WAIT_GRANT:if(!rq0_sample)state<=forwarded ? FWD1 : GUARD;
                    // Sampling the incoming grant already consumes one clock
                    // from its assertion edge. One further clock gives the
                    // documented two-clock input-to-output forwarding delay.
                    FWD1:begin state<=GRANT_OTHER;other_pending<=0;release_armed<=0;end
                    SELF:if(bus_safe)begin
                        if(other_pending)begin state<=GRANT_OTHER;other_pending<=0;release_armed<=0;forwarded<=0;end
                        else if(!need_bus)state<=RELEASE_DELAY;
                    end
                    GRANT_OTHER:state<=OTHER;
                    OTHER:begin
                        if(rq1_sample)release_armed<=1;
                        else if(release_armed)begin state<=forwarded ? RELEASE : RECLAIM;release_armed<=0;end
                    end
                    RECLAIM:state<=need_bus ? SELF : RELEASE_DELAY;
                    RELEASE_DELAY:state<=RELEASE;
                    RELEASE:state<=DEAD;
                    DEAD:state<=IDLE;
                    default:begin state<=IDLE;faulted<=1;end
                endcase
            end
        end
    end
endmodule
