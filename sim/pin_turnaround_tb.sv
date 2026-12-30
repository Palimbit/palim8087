// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pin_turnaround_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cancel=0,cpu_rise=0,cpu_fall=0,ready_pin=1,need_bus=0,cpu_low=0,other_low=0;
    wire rq0_drive_low,rq1_drive_low,self_granted,cpu_owned,other_granted,continue_granted,rq_fault;
    wire rq0_n=!(cpu_low || rq0_drive_low),rq1_n=!(other_low || rq1_drive_low);
    reg request_valid=0,request_write=0,request_last=1,response_ready=0;
    wire request_ready,response_valid,working,bus_safe,last_cycle,master_fault;
    reg [19:0] request_address=20'hfffff;
    reg [15:0] request_data=16'h1234;
    wire [15:0] response_data,ad_out,ad_oe;
    wire [3:0] a_status_out;
    wire a_status_oe,bhe_out,bhe_oe,status_oe,controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire [2:0] status_out;
    wire [15:0] ad_in=16'h5555;
    integer checks=0,test_case=0,falls=0,cycles=0,last_t1=0,t4_start=0,release_fall=0,limit=0,first_t1=0;
    reg old_ale=0,old_read=1,old_write=1,old_rq=0;
    palim8087_rqgt arbiter(.need_bus(need_bus && !last_cycle),.faulted(rq_fault),.*);
    palim8087_pin_word_master master(.prepare_byte(1'b0),.request_byte(1'b0),.read_sample_valid(),.read_sample_data(),.prepare_write(1'b0),.prepare_data(16'd0),.prepare_valid(1'b0),.prepare_last(1'b0),.prepare_address(20'd0),.prepare_ready(),.granted(self_granted),.faulted(master_fault),.*);
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d: %s",test_case,why);end endtask
    task tick;
        begin
            @(posedge clk);#1;
            if(initialize)begin old_ale=0;old_read=1;old_write=1;old_rq=0;end
            else begin
                if(cpu_fall)falls=falls+1;
                if(controller_ale && !old_ale)begin
                    cycles=cycles+1;last_t1=falls;if(cycles==1)first_t1=falls;
                    check({a_status_out,ad_out}===(cycles==1 ? 20'hfffff : 20'd0),"split address wraps");
                    check(self_granted,"master drives only with ownership");
                end
                if((!old_read && controller_mrdc_n) || (!old_write && controller_mwtc_n))t4_start=falls;
                if(rq0_drive_low && !old_rq && cycles!=0)release_fall=falls;
                check(!rq_fault && !master_fault,"no phase/ownership fault");
                check(!other_granted || ad_oe==0,"data bus floats during downstream ownership");
                old_ale=controller_ale;old_read=controller_mrdc_n;old_write=controller_mwtc_n;old_rq=rq0_drive_low;
            end
        end
    endtask
    task rise;begin cpu_rise=1;tick();cpu_rise=0;repeat(2)tick();end endtask
    task fall;begin cpu_fall=1;tick();cpu_fall=0;repeat(4)tick();end endtask
    task cycle;begin rise();fall();end endtask
    task reset;
        begin
            initialize=1;tick();initialize=0;cancel=0;cpu_low=0;other_low=0;need_bus=1;request_valid=1;
            falls=0;cycles=0;release_fall=0;response_ready=0;request_last=1;request_write=test_case[0];
            tick();request_valid=0;
            limit=0;while(!rq0_drive_low && limit<20)begin cycle();limit=limit+1;end
            check(rq0_drive_low,"request pulse");cycle();cpu_low=1;cycle();cpu_low=0;cycle();
            check(self_granted,"acquired after guard");
            limit=0;while(cycles==0 && limit<20)begin cycle();limit=limit+1;end
            check(cycles==1,"first split cycle T1");
            cycle();cycle();cycle();
            check(controller_mrdc_n && controller_mwtc_n && !controller_ale,"first cycle reaches T4");
        end
    endtask
    task return_other;
        begin
            cycle();check(other_granted && ad_oe==0,"downstream grant completes");cycle();
            other_low=1;cycle();other_low=0;cycle();check(self_granted,"reclaim after dead clock");
        end
    endtask
    initial begin
        // Early downstream request blocks lookahead; a late request must wait
        // for the T1 already announced at the rising edge in T4.
        for(test_case=0;test_case<6;test_case=test_case+1)begin
            reset();
            if(test_case<2)begin
                other_low=1;rise();other_low=0;
                check(status_out==7,"pending request prevents next announcement");fall();
                check(rq1_drive_low && cycles==1,"handoff at first safe T4 end");return_other();
            end else begin
                rise();check(status_out== (request_write ? 6 : 5),"next status announced during T4");
                if(test_case<4)other_low=1;else cancel=1;
                fall();check(cycles==2 && last_t1-first_t1==4,"announced split cycle starts without idle clock");
                check(self_granted && !rq1_drive_low,"late request/cancel cannot steal announced cycle");
                cycle();other_low=0;cancel=0;
            end
            limit=0;while(working && limit<40)begin cycle();limit=limit+1;end
            check(!working && cycles==2,"both announced physical cycles finish");
            need_bus=0;
            if(test_case>=4)check(!response_valid,"cancel suppresses word publication");
            else check(response_valid && response_data==(test_case[0] ? 16'h0000 : 16'h5555),"read word or held write response");
            // Writes do not produce read data.
            if(test_case<4 && test_case[0])check(response_data==0,"write response has no read value");
            if(test_case==2 || test_case==3)begin
                check(rq1_drive_low,"late downstream request granted only after second T4");
                need_bus=0;cycle();cycle();other_low=1;cycle();other_low=0;
                repeat(8)cycle();check(cpu_owned,"downstream release returned to CPU");
            end else begin
                repeat(6)cycle();check(cpu_owned && release_fall==t4_start+2,"release pulse one clock after final T4 end");
            end
            if(test_case<4)check(response_valid,"bus return does not consume held word response");
        end
        $display("PASS pin turnaround: %0d checks",checks);$finish;
    end
endmodule
