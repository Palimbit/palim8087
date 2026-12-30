// SPDX-License-Identifier: GPL-3.0-or-later
// Own pin/phase contracts from Intel205835-007 pp3-91/92,3-107.
// Synthetic peers, not native CPU/chip captures or an FNINIT collision oracle.
`timescale 1ns/1ps
module rqgt_timing_tb #(parameter bit MODE_8088=0,parameter integer EXTRA_SERVICE=0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cpu_rise=0,cpu_fall=0,cancel=0,need_bus=0,cpu_low=0,other_low=0,ready_pin=1;
    wire rq0_drive_low,rq1_drive_low,self_granted,cpu_owned,other_granted,continue_granted,rq_fault;
    wire rq0_n=!(cpu_low || rq0_drive_low),rq1_n=!(other_low || rq1_drive_low);
    reg request_valid=0,request_write=0,request_last=1,response_ready=0;
    reg [19:0] request_address=0;
    reg [15:0] request_data=16'hc179;
    wire request_ready,response_valid,working,bus_safe,last_cycle,master_fault;
    wire [15:0] response_data,ad_out,ad_oe;
    wire [3:0] a_status_out;
    wire a_status_oe,bhe_out,bhe_oe,status_oe,controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire [2:0] status_out;
    wire [15:0] ad_in=16'hb25c;
    reg [15:0] cpu_ad=0;
    reg [3:0] cpu_a=0;
    reg [2:0] cpu_status=7;
    wire observed_step,cycle_start,cycle_complete,bhe_n,sample_fault;
    wire [19:0] address;
    wire [2:0] kind;
    wire [15:0] data;
    wire [1:0] queue_status;
    reg old_ale=0,old_read=1,old_write=1,old_rq=0,old_gt1=0;
    reg [2:0] old_status=7;
    integer checks=0,cases=0,test_case=0,direction=0,delay_clocks=0,falls=0,cycles=0,first_t1=0,last_t4=0;
    integer request_start=-1,request_end=-1,return_start=-1,return_end=-1,gt1_start=-1,grant_fall=0;
    integer cpu_starts=0,cpu_completions=0,limit=0,stamp=0,expected_cycles=0;
    palim8087_rqgt arbiter(.need_bus((need_bus || working) && !last_cycle),.faulted(rq_fault),.*);
    palim8087_pin_word_master #(.CPU_8088(MODE_8088)) master(.prepare_byte(1'b0),.request_byte(1'b0),
        .read_sample_valid(),.read_sample_data(),.prepare_valid(1'b0),.prepare_last(1'b0),
        .prepare_write(1'b0),.prepare_data(16'd0),.prepare_address(20'd0),.prepare_ready(),
        .granted(self_granted),.faulted(master_fault),.*);
    palim8087_cpu_pin_sampler sampler(.clk(clk),.initialize(initialize),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),
        .cpu_owned(cpu_owned),.ad(cpu_ad),.a_status(cpu_a),.bhe_status(1'b0),.status(cpu_status),.qs(2'b00),
        .faulted(sample_fault),.*);
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d direction %0d fall %0d: %s",test_case,direction,falls,why);end
    endtask
    task tick;
        begin
            @(posedge clk);#1;
            if(!initialize)begin
                if(cpu_fall)falls=falls+1;
                check(!rq_fault && !master_fault && !sample_fault,"phase and ownership remain synchronized");
                check(!(cpu_owned && self_granted) && !(other_granted && self_granted),"exclusive ownership");
                if(rq0_drive_low && return_start>=0)check(!cpu_owned,"CPU observation waits until return pulse ends");
                if(other_granted || rq1_drive_low)check(ad_oe==0 && !a_status_oe && !status_oe,"float for alternate owner including grant pulse");
                if(controller_ale && !old_ale)begin cycles=cycles+1;if(cycles==1)first_t1=falls;check(cpu_fall && self_granted,"T1 after ownership");end
                if(status_oe && status_out!=7 && old_status!=status_out)check(cpu_rise,"status announced at rise");
                if((!old_read && controller_mrdc_n) || (!old_write && controller_mwtc_n))last_t4=falls;
                if(rq0_drive_low && !old_rq)begin
                    check(cpu_fall,"RQ0 pulse starts on fall");
                    if(request_start<0)request_start=falls;else return_start=falls;
                end
                if(!rq0_drive_low && old_rq)begin
                    check(cpu_fall,"RQ0 pulse ends on fall");
                    if(return_start<0)begin request_end=falls;check(request_end-request_start==1,"request width one clock");end
                    else begin return_end=falls;check(return_end-return_start==1,"return width one clock");end
                end
                if(rq1_drive_low && !old_gt1)begin gt1_start=falls;check(cpu_fall,"RQ1 grant starts on fall");end
                if(!rq1_drive_low && old_gt1)check(cpu_fall && falls-gt1_start==1,"RQ1 grant width one clock");
                if(cycle_start)begin cpu_starts=cpu_starts+1;check(address==20'h76543 && kind==5,"first CPU T1 address retained after return");end
                if(cycle_complete)begin cpu_completions=cpu_completions+1;check(data==16'h9abc,"first CPU data retained after return");end
                old_ale=controller_ale;old_read=controller_mrdc_n;old_write=controller_mwtc_n;
                old_rq=rq0_drive_low;old_gt1=rq1_drive_low;old_status=status_oe ? status_out : 3'd7;
            end
        end
    endtask
    task rise;begin cpu_rise=1;tick();cpu_rise=0;repeat(2+EXTRA_SERVICE)tick();end endtask
    task fall;begin cpu_fall=1;tick();cpu_fall=0;repeat(4+EXTRA_SERVICE)tick();end endtask
    task cycle;begin rise();fall();end endtask
    task reset;
        begin
            initialize=1;tick();cancel=0;need_bus=0;cpu_low=0;other_low=0;ready_pin=1;request_valid=0;response_ready=0;cpu_status=7;
            falls=0;cycles=0;first_t1=0;last_t4=0;request_start=-1;request_end=-1;return_start=-1;return_end=-1;gt1_start=-1;
            old_ale=0;old_read=1;old_write=1;old_rq=0;old_gt1=0;old_status=7;cpu_starts=0;cpu_completions=0;
            initialize=0;cycle();cases=cases+1;
        end
    endtask
    task wait_request;
        begin limit=0;while(!rq0_drive_low && limit<20)begin cycle();limit=limit+1;end
            check(rq0_drive_low && !self_granted,"request without fabricated grant");cycle();
        end
    endtask
    task grant;
        begin
            repeat(delay_clocks)begin cycle();check(ad_oe==0 && !self_granted,"arbitrary CPU grant delay remains passive");end
            cpu_low=1;cycle();cpu_low=0;grant_fall=falls;
            check(!self_granted && ad_oe==0 && !status_oe,"float through accepted grant clock");
        end
    endtask
    task wait_return;
        begin
            need_bus=0;limit=0;while(return_end<0 && limit<100)begin cycle();limit=limit+1;end
            check(return_end>=0 && cpu_owned && ad_oe==0,"CPU observable as return pulse ends");
            check(!rq0_drive_low && !rq1_drive_low,"no repeated exchange pulse");
        end
    endtask
    task immediate_cpu;
        begin
            // Status at first rise after release ends; address at next T1.
            cpu_status=5;cpu_ad=0;cycle();cpu_ad=16'h6543;cpu_a=7;cycle();
            cpu_ad=16'h1111;cycle();cpu_status=7;cpu_ad=16'h9abc;cycle();cycle();
            check(cpu_starts==1 && cpu_completions==1,"observe first CPU cycle without extra idle padding");
        end
    endtask
    initial begin
        $dumpfile("waves.vcd");
        $dumpvars(0,clk,initialize,cpu_rise,cpu_fall,cpu_low,other_low,rq0_drive_low,rq1_drive_low,
            controller_ale,controller_mrdc_n,controller_mwtc_n,status_out,test_case,direction);
        for(direction=0;direction<2;direction=direction+1)for(test_case=0;test_case<8;test_case=test_case+1)begin
            reset();request_write=direction!=0;request_address=test_case==0 || test_case==6 ? 20'h10000 : 20'hfffff;
            need_bus=1;request_valid=1;tick();check(request_ready==0,"word request captured");request_valid=0;wait_request();
            delay_clocks=test_case%4;
            if(test_case==2)begin cancel=1;need_bus=0;tick();cancel=0;end
            grant();
            if(test_case==3)begin cancel=1;need_bus=0;tick();end
            if(test_case==2 || test_case==3)begin
                wait_return();cancel=0;check(cycles==0 && !response_valid,"cancelled late grant returns without transfer/publication");
                check(return_start-grant_fall==2,"bounded no-transfer return profile");
            end else begin
                cycle();check(cycles==1 && first_t1-grant_fall==1,"first T1 in clock following grant");
                if(test_case==6)begin
                    ready_pin=0;cycle();cycle();cancel=1;need_bus=0;
                    repeat(3)begin cycle();check(return_start<0 && self_granted,"cancel cannot release a READY-stalled cycle");end
                    ready_pin=1;cycle();cancel=0;
                end else begin
                    cycle();cycle();cycle();
                    if(test_case==4)begin cancel=1;need_bus=0;tick();end
                    if(test_case==5)begin rise();cancel=1;need_bus=0;tick();fall();end
                    if(test_case==7)begin
                        other_low=1;cycle();other_low=0;check(rq1_drive_low && cycles==1,"handoff before unannounced split remainder");
                        cycle();cycle();stamp=falls;other_low=1;cycle();other_low=0;
                        check(!self_granted,"return input cannot cause immediate drive");cycle();
                        check(cycles==2 && falls-stamp==2,"reclaimed T1 follows downstream release clock");
                    end
                end
                limit=0;while(working && limit<100)begin cycle();limit=limit+1;end
                check(!working,"physical operation drains before return");cancel=0;
                expected_cycles=test_case==4 || test_case==6 ? 1 : (MODE_8088 || request_address[0]) ? 2 : 1;
                check(cycles==expected_cycles,"exact physical prefix on cancellation");
                if(test_case>=4 && test_case<=6)check(!response_valid,"cancel suppresses logical response");
                else check(response_valid,"normal/handed-off response retained");
                wait_return();check(return_start-last_t4==2,"terminal/cancel return one clock after last T4 end");
            end
            immediate_cpu();
            $display("TIMING case=%0d write=%0d cycles=%0d grant_to_t1=%0d return_after_t4=%0d",test_case,direction,cycles,
                cycles ? first_t1-grant_fall : -1,cycles ? return_start-last_t4-1 : -1);
        end
        // Forwarding delays measured from external assertion falls, not from
        // the later input-sampling fall: request1, grant2, release1 clocks.
        test_case=8;
        for(delay_clocks=0;delay_clocks<4;delay_clocks=delay_clocks+1)begin
            reset();stamp=falls;other_low=1;cycle();other_low=0;
            check(rq0_drive_low && request_start-stamp==1,"downstream request relay one clock");cycle();
            repeat(delay_clocks)cycle();stamp=falls;cpu_low=1;cycle();cpu_low=0;
            check(!rq1_drive_low && !self_granted,"forwarding keeps our drivers passive");cycle();
            check(rq1_drive_low && gt1_start-stamp==2,"grant relay two clocks from input assertion");cycle();cycle();
            stamp=falls;other_low=1;cycle();other_low=0;
            check(rq0_drive_low && return_start-stamp==1,"release relay one clock");
            wait_return();check(cycles==0 && !self_granted,"forwarding emits no local cycles");immediate_cpu();
        end
        $display("PASS RQGT timing: %0d checks, %0d cases mode %0d extra %0d",checks,cases,MODE_8088,EXTRA_SERVICE);$finish;
    end
endmodule
