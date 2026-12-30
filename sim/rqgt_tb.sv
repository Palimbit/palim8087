// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module rqgt_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cpu_rise=0,cpu_fall=0,need_bus=0,bus_safe=1,cpu_low=0,other_low=0;
    wire continue_granted;
    wire rq0_drive_low,rq1_drive_low,self_granted,other_granted,cpu_owned,faulted;
    wire rq0_n=!(cpu_low || rq0_drive_low),rq1_n=!(other_low || rq1_drive_low);
    integer checks=0,i,j,limit;
    palim8087_rqgt dut(.*);
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d: %s",i,why);end endtask
    task tick;begin @(posedge clk);#1;end endtask
    task cycle;
        begin cpu_rise=1;tick();cpu_rise=0;repeat(2)tick();cpu_fall=1;tick();cpu_fall=0;repeat(4)tick();
            check(!(self_granted && other_granted) && !(self_granted && cpu_owned),"exclusive ownership");end
    endtask
    task reset;
        begin initialize=1;tick();initialize=0;cpu_low=0;other_low=0;need_bus=0;bus_safe=1;cycle();check(cpu_owned && !faulted && !rq0_drive_low && !rq1_drive_low,"reset passive");end
    endtask
    task acquire;
        begin
            need_bus=1;limit=0;while(!rq0_drive_low && limit<10)begin cycle();limit=limit+1;end
            check(rq0_drive_low && !self_granted,"one request, no self grant");cycle();check(!rq0_drive_low,"request one clock");
            for(j=0;j<i%7;j=j+1)begin cycle();check(!self_granted,"wait CPU grant");end
            cpu_low=1;cycle();check(!self_granted,"grant turnaround guard");cpu_low=0;cycle();check(self_granted,"grant accepted after guard");
        end
    endtask
    task release_cpu;
        begin
            need_bus=0;bus_safe=0;repeat(3)begin cycle();check(self_granted && !rq0_drive_low,"cannot release an active cycle");end
            bus_safe=1;cycle();check(!self_granted && !rq0_drive_low,"release delay floats bus");
            cycle();check(rq0_drive_low,"release pulse after delay");cycle();check(!rq0_drive_low && cpu_owned,"observe CPU during dead exchange clock");
            cycle();check(cpu_owned,"CPU ownership returns");
        end
    endtask
    initial begin
        reset();
        for(i=0;i<32;i=i+1)begin acquire();release_cpu();end
        for(i=0;i<16;i=i+1)begin
            reset();acquire();bus_safe=0;other_low=1;cycle();other_low=0;
            repeat(3)begin cycle();check(self_granted && !rq1_drive_low,"defer downstream during cycle");end
            bus_safe=1;cycle();check(rq1_drive_low && !self_granted,"downstream grant floats our bus");
            cycle();check(other_granted && !rq1_drive_low,"downstream grant one clock");cycle();
            other_low=1;cycle();other_low=0;check(!self_granted && !other_granted,"downstream release turnaround");cycle();
            check(self_granted,"reclaim without a second CPU request");release_cpu();
        end
        // Relay while CPU owns: request delay, two-clock grant delay, release.
        reset();other_low=1;cycle();other_low=0;check(rq0_drive_low,"forward downstream request");cycle();
        cpu_low=1;cycle();cpu_low=0;check(!rq1_drive_low,"first clock of forwarded grant delay");
        cycle();check(rq1_drive_low,"forward grant two clocks from incoming pulse assertion");cycle();cycle();other_low=1;cycle();other_low=0;
        check(rq0_drive_low,"forward downstream release");cycle();cycle();check(cpu_owned,"forwarded exchange returns CPU");
        // A cancelled requester cannot retract an issued request pulse.
        reset();need_bus=1;cycle();cycle();need_bus=0;repeat(3)cycle();check(!self_granted,"cancelled request still waits for CPU");
        cpu_low=1;cycle();cpu_low=0;cycle();cycle();check(rq0_drive_low,"late grant is returned without data cycles");
        initialize=1;#1;check(!rq0_drive_low && !rq1_drive_low && !self_granted,"reset gates outputs");tick();
        $display("PASS RQGT: %0d checks",checks);$finish;
    end
endmodule
