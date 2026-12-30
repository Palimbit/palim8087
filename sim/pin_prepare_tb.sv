// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pin_prepare_tb #(parameter bit MODE_8088=1'b0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cancel=0,cpu_rise=0,cpu_fall=0;
    reg session=0,client_valid=0,client_write=0,client_last_word=0,client_next_read=0,client_next_last=0;
    reg [19:0] client_address=0,base=0;
    reg [7:0] client_write_data=0;
    wire client_ready,client_error,word_valid,word_ready,word_write,word_last,response_valid,response_ready,need_bus;
    wire [7:0] client_read_data;
    wire [19:0] word_address,prepare_address;
    wire [15:0] word_data,response_data,ad_out,ad_oe;
    wire client_next_write=0;
    wire [15:0] client_next_write_data=0;
    wire [15:0] prepare_data;
    wire word_preview_valid,client_preview_valid;
    wire [15:0] word_preview_data,client_preview_data;
    wire client_header_validated=0;
    wire prepare_write;
    wire prepare_valid,prepare_ready,prepare_last,last_cycle,working,bus_safe,bridge_fault,master_fault;
    wire [3:0] a_status_out;
    wire a_status_oe,bhe_out,bhe_oe,status_oe,controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire [2:0] status_out;
    reg cpu_low=0,other_low=0,ready_pin=1;
    wire rq0_drive_low,rq1_drive_low,self_granted,cpu_owned,other_granted,continue_granted,rq_fault;
    wire rq0_n=!(cpu_low || rq0_drive_low),rq1_n=!(other_low || rq1_drive_low);
    integer checks=0,test_case=0,phase=0,falls=0,cycles=0,byte_index=0,limit=0,pulses=0,preparations=0;
    integer waits=0;
    reg sampled_ready=1;
    integer t4_end[0:3];
    reg [19:0] latched_address;
    reg [1:0] lanes;
    reg old_ale=0,old_read=1,old_rq=0,reserved=0,header_admitted=1,requested_other=0;
    function [7:0] byte_at(input [19:0] a);byte_at=a[7:0]^a[15:8]^a[19:12]^8'ha7;endfunction
    wire [15:0] ad_in=MODE_8088 ? {8'd0,byte_at(latched_address)} : lanes==3 ?
        {byte_at(latched_address+20'd1),byte_at(latched_address)} : lanes==2 ?
        {byte_at(latched_address),8'd0} : {8'd0,byte_at(latched_address)};
    palim8087_pin_word_bridge bridge(.terminal_complete(last_cycle && cpu_fall),.faulted(bridge_fault),.*);
    palim8087_pin_word_master #(.CPU_8088(MODE_8088)) master(.prepare_byte(1'b0),.request_byte(1'b0),
        .read_sample_valid(word_preview_valid),.read_sample_data(word_preview_data),.granted(self_granted),.request_valid(word_valid),.request_ready(word_ready),.request_write(word_write),
        .request_last(word_last),.request_address(word_address),.request_data(word_data),.faulted(master_fault),.*);
    palim8087_rqgt arbiter(.need_bus((need_bus || working) && !last_cycle),.faulted(rq_fault),.*);
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d mode %0d byte %0d: %s",test_case,MODE_8088,byte_index,why);end endtask
    always @(posedge clk)if(!initialize)begin
        if(cpu_fall)falls=falls+1;
        if(cancel)reserved=0;
        if(prepare_valid && prepare_ready)begin reserved=1;preparations=preparations+1;end
        if(reserved && !cancel)check(response_ready,"accepted preparation reserves current reply through T4 end");
        if(cpu_fall)reserved=0;
        if(controller_ale && !old_ale)begin
            latched_address={a_status_out,ad_out};lanes=MODE_8088 ? 1 : {!bhe_out,!ad_out[0]};
            check(latched_address===20'(base+cycles*((MODE_8088 || base[0]) ? 1 : 2)),"no skipped/duplicate/out-of-order physical read");
            if(!header_admitted)check(20'(latched_address-base)<4,"no payload read before admitted header");
            cycles=cycles+1;
            waits=test_case==1 ? 2 : 0;
        end
        if(!old_read && controller_mrdc_n)begin
            check(sampled_ready,"prepared stream honors sampled READY");
            if(!(MODE_8088 || base[0]) || cycles%2==0)t4_end[(cycles-1)/((MODE_8088 || base[0]) ? 2 : 1)]=falls+1;
        end
        if(rq0_drive_low && !old_rq)pulses=pulses+1;
        old_ale<=controller_ale;old_read<=controller_mrdc_n;old_rq<=rq0_drive_low;
        check(!bridge_fault && !master_fault && !rq_fault,"no transport or arbitration fault");
    end
    task tick;
        begin
            cpu_rise=phase==0;cpu_fall=phase==3;#1;
            if(cpu_rise)begin
                ready_pin=waits==0;sampled_ready=ready_pin;
                if(!controller_mrdc_n && waits>0)waits=waits-1;
            end
            if(client_valid && client_ready)begin
                check(client_read_data===byte_at(base+20'(byte_index)),"prepared data retained and matched to logical byte");
                check(t4_end[byte_index/2]>0 && falls+(cpu_fall ? 1 : 0)>=t4_end[byte_index/2],"logical ack after complete physical T4");
                byte_index=byte_index+1;
            end
            @(posedge clk);#1;phase=(phase+1)%8;
        end
    endtask
    task offer;
        begin
            client_address=base+20'(byte_index);client_last_word=byte_index>=6;
            client_next_read=!byte_index[0] && byte_index<6 && (test_case!=2 || byte_index!=2);
            client_next_last=byte_index==4;client_valid=1;
        end
    endtask
    task reset;
        begin
            initialize=1;tick();initialize=0;cancel=0;session=1;cpu_low=0;other_low=0;
            client_valid=0;cycles=0;falls=0;pulses=0;preparations=0;byte_index=0;reserved=0;old_ale=0;old_read=1;old_rq=0;
            for(integer i=0;i<4;i=i+1)t4_end[i]=0;
            waits=0;ready_pin=1;sampled_ready=1;
            base=test_case[0] ? 20'hfffff : 20'h1fffc;header_admitted=test_case!=2;requested_other=0;
        end
    endtask
    initial begin
        // Stream, odd/wrap, explicit admission barrier, held cache, cancellation
        // after a next word has been announced, and downstream handoff.
        for(test_case=0;test_case<7;test_case=test_case+1)begin
            reset();offer();limit=0;while(!rq0_drive_low && limit<100)begin tick();limit=limit+1;end
            while(rq0_drive_low)tick();cpu_low=1;repeat(8)tick();cpu_low=0;
            limit=0;
            while(byte_index<8 && limit<1000)begin
                offer();tick();limit=limit+1;
                if(test_case==2 && byte_index==4 && !header_admitted)begin
                    client_valid=0;repeat(40)tick();header_admitted=1;
                end
                if(test_case==3 && byte_index==1)begin
                    client_valid=0;repeat(120)tick();check(cycles==4,"one read ahead only while old cached byte is held");
                end
                if(test_case==3 && byte_index==5)begin
                    client_valid=0;repeat(120)tick();
                    check(cycles==8 && cpu_owned && pulses==2,"terminal prepared read releases bus while older cached byte is held");
                end
                if(test_case==4 && preparations>0)begin
                    cancel=1;client_valid=0;tick();cancel=0;session=0;
                    repeat(140)tick();check(!working && !response_valid && !need_bus,"late cancellation drains announced read without publication");
                    byte_index=8;
                end
                if(test_case==5 && preparations>0 && !requested_other)begin
                    requested_other=1;client_valid=0;
                    other_low=1;repeat(8)tick();other_low=0;client_valid=0;
                    limit=0;while(!other_granted && limit<150)begin tick();limit=limit+1;end
                    check(other_granted && ad_oe==0,"queued downstream request waits for announced cycle");
                    repeat(16)tick();other_low=1;repeat(8)tick();other_low=0;
                    repeat(16)tick();
                end
                if(test_case==6 && !controller_mrdc_n && !requested_other)begin
                    requested_other=1;client_valid=0;other_low=1;repeat(8)tick();other_low=0;
                    limit=0;while(!other_granted && limit<150)begin tick();limit=limit+1;end
                    check(other_granted && preparations==0,"pending downstream request blocks T4 read preparation");
                    repeat(16)tick();other_low=1;repeat(8)tick();other_low=0;repeat(16)tick();
                end
            end
            client_valid=0;session=0;repeat(40)tick();
            check(byte_index==8 && cpu_owned && !need_bus && ad_oe==0,"stream returns bus after final physical word");
            check(pulses==2,"one request and one release, including held cached data");
        end
        $display("PASS pin prepare: %0d checks mode %0d",checks,MODE_8088);$finish;
    end
endmodule
