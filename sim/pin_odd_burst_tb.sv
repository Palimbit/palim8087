// SPDX-License-Identifier: GPL-3.0-or-later
// Own public-pin memory scoreboard; no imported CPU/chip vectors.
`timescale 1ns/1ps
module pin_odd_burst_tb #(parameter integer EXTRA_SERVICE=0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cancel=0,cpu_rise=0,cpu_fall=0,session=0;
    reg client_valid=0,client_write=0,client_last_word=0,client_next_read=0,client_next_write=0;
    reg [15:0] client_next_write_data=0;
    reg client_next_last=0,client_after_next_read=0,client_after_next_write=0;
    reg [15:0] client_after_next_write_data=0;
    reg client_header_validated=0;
    wire prepare_valid,prepare_ready,prepare_write,prepare_last,prepare_byte;
    wire [15:0] prepare_data;
    wire [19:0] prepare_address;
    reg [19:0] client_address=0,base=0;
    reg [7:0] client_write_data=0;
    wire client_ready,client_error,client_preview_valid;
    wire [7:0] client_read_data;
    wire [15:0] client_preview_data;
    wire word_valid,word_ready,word_write,word_last,word_byte,response_valid,response_ready,need_bus;
    wire [19:0] word_address;
    wire [15:0] word_data,response_data,ad_out,ad_oe;
    wire word_preview_valid;
    wire [15:0] word_preview_data;
    wire working,bus_safe,last_cycle,bridge_fault,master_fault;
    wire [3:0] a_status_out;
    wire a_status_oe,bhe_out,bhe_oe,status_oe,controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire [2:0] status_out;
    reg ready_pin=1,allow_ready=1,continue_granted=1;
    reg [7:0] memory[0:1048575];
    reg [19:0] latched_address;
    reg [1:0] lanes;
    wire [15:0] ad_in=lanes==3 ? {memory[20'(latched_address+1)],memory[latched_address]} :
        lanes==2 ? {memory[latched_address],8'd0} : {8'd0,memory[latched_address]};
    integer checks=0,cases=0,profile=0,direction=0,wrap=0,length_index=0,stalls=0;
    integer length=0,barrier=0,index=0,phase=0,falls=0,cycles=0,physical_bytes=0,committed=0,limit=0,j=0;
    integer final_cycles=0,target_cycle=0,wait_counter=0,preparations=0;
    integer commit_end[0:93];
    reg old_ale=0,old_read=1,old_write=1,admitted=1,monitor=0,cancelled=0,paused_final=0,reserved=0,handoff_tested=0,terminal_seen=0;
    function [7:0] value_at(input integer offset);value_at=8'(offset*37+19);endfunction
    palim8087_pin_odd_bridge bridge(.terminal_complete(last_cycle && cpu_fall),.faulted(bridge_fault),.*);
    palim8087_pin_word_master master(
        .request_byte(word_byte),.granted(1'b1),
        .read_sample_valid(word_preview_valid),.read_sample_data(word_preview_data),
        .request_valid(word_valid),.request_ready(word_ready),.request_write(word_write),.request_last(word_last),
        .request_address(word_address),.request_data(word_data),.faulted(master_fault),.*);
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"profile %0d write %0d wrap %0d length %0d stall %0d byte %0d cycle %0d: %s",profile,direction,wrap,length,stalls,index,cycles,why);end
    endtask
    always @(posedge clk)if(!initialize && monitor)begin
        if(cpu_fall)falls=falls+1;
        if(terminal_seen && !cancelled)check(!need_bus,"adopting a physically finished prepared tail cannot reacquire a lease");
        if(last_cycle && cpu_fall && !cancel)terminal_seen=1;
        if(cancel)reserved=0;
        if(prepare_valid && prepare_ready)begin preparations=preparations+1;reserved=1;end
        if(reserved && !cancel)check(response_ready,"preparation reserves current reply until T4 ends");
        if(cpu_fall)reserved=0;
        if(client_valid && client_ready)begin
            check(!cancelled,"no acknowledgement after cancel");
            if(!client_write || index[0])begin
                check(commit_end[index|1]>0 && falls>=commit_end[index|1],"logical word waits for complete physical T4");
                if(!client_write)check(client_read_data==value_at(index),"logical byte order including carry");
            end
            index=index+1;
        end
    end
    task tick;
        integer offset,remaining,bytes_this_cycle;
        begin
            cpu_rise=phase==0;cpu_fall=phase==3+EXTRA_SERVICE;
            if(cpu_rise)begin ready_pin=allow_ready && (!stalls || wait_counter%4!=0);wait_counter=wait_counter+1;end
            @(posedge clk);#1;
            if(!initialize && monitor)begin
                check(!bridge_fault && !master_fault,"transport stays healthy");
                if(controller_ale && !old_ale)begin
                    latched_address={a_status_out,ad_out};lanes={!bhe_out,!ad_out[0]};
                    offset=physical_bytes;remaining=(barrier>offset ? barrier : length)-offset;
                    bytes_this_cycle=(offset==0 || offset==barrier || remaining==1) ? 1 : 2;
                    check(latched_address==20'(base+offset),"physical addresses increment by actual transfer width");
                    check(lanes==(bytes_this_cycle==2 ? 3 : latched_address[0] ? 2 : 1),"byte head/tail and aligned word lanes");
                    check(admitted || offset+bytes_this_cycle<=barrier,"no payload byte before header admission");
                    physical_bytes=physical_bytes+bytes_this_cycle;cycles=cycles+1;
                end
                if((!old_read && controller_mrdc_n) || (!old_write && controller_mwtc_n))begin
                    offset=int'(20'(latched_address-base));
                    if(lanes[0])begin
                        if(direction)memory[latched_address]=ad_out[7:0];
                        commit_end[offset]=falls+1;committed=committed+1;
                    end
                    if(lanes[1])begin
                        if(direction)memory[lanes[0] ? 20'(latched_address+1) : latched_address]=ad_out[15:8];
                        commit_end[offset+(lanes[0] ? 1 : 0)]=falls+1;committed=committed+1;
                    end
                end
            end
            old_ale=controller_ale;old_read=controller_mrdc_n;old_write=controller_mwtc_n;
            phase=(phase+1)%(8+2*EXTRA_SERVICE);
        end
    endtask
    task offer;
        begin
            client_valid=1;client_write=direction!=0;client_address=base+20'(index);client_write_data=value_at(index);
            client_last_word=index>=length-2;
            client_next_read=!index[0] && index<length-2 && index!=barrier-2;
            client_next_write=index<length-2;
            client_next_write_data={value_at((index/2)*2+3),value_at((index/2)*2+2)};
            client_next_last=(index/2)*2==length-4;
            client_after_next_read=(index/2)*2<length-4 && (index/2)*2!=barrier-4;
            client_after_next_write=(index/2)*2<length-4;
            client_after_next_write_data={value_at((index/2)*2+5),value_at((index/2)*2+4)};
        end
    endtask
    initial begin
        $dumpfile("waves.vcd");$dumpvars(0,clk,cpu_rise,cpu_fall,controller_ale,controller_mrdc_n,controller_mwtc_n,
            ad_out,ad_oe,a_status_out,bhe_out,ready_pin,client_valid,client_ready,client_address,cancel,profile,length,direction,wrap,stalls);
        for(profile=0;profile<7;profile=profile+1)for(direction=0;direction<2;direction=direction+1)
        for(wrap=0;wrap<2;wrap=wrap+1)for(length_index=0;length_index<7;length_index=length_index+1)
        for(stalls=0;stalls<2;stalls=stalls+1)begin
            length=length_index==6 ? 94 : length_index==5 ? 14 : 2*(length_index+1);
            barrier=profile==0 && !direction && length==94 && stalls ? 14 : 0;
            final_cycles=length/2+1+(barrier>0 ? 1 : 0);
            monitor=0;initialize=1;tick();initialize=0;cancel=0;cancelled=0;session=1;allow_ready=1;ready_pin=1;continue_granted=1;
            base=wrap ? 20'hfffff : 20'h10001;index=0;cycles=0;falls=0;physical_bytes=0;committed=0;
            admitted=barrier==0;paused_final=0;wait_counter=0;client_valid=0;
            preparations=0;reserved=0;handoff_tested=0;terminal_seen=0;
            for(j=0;j<length;j=j+1)begin memory[20'(base+j)]=direction ? 8'ha5 : value_at(j);commit_end[j]=0;end
            old_ale=0;old_read=1;old_write=1;monitor=1;cases=cases+1;
            target_cycle=profile==1 ? 1 : profile==2 ? 2 : final_cycles;
            limit=0;
            while(index<length && !cancelled && limit<30000)begin
                offer();tick();limit=limit+1;
                if(profile>=1 && profile<=3 && cycles==target_cycle && (!controller_mrdc_n || !controller_mwtc_n))begin
                    allow_ready=0;repeat(32)tick();cancel=1;cancelled=1;client_valid=0;tick();cancel=0;
                    repeat(24)tick();check(!(client_valid && client_ready) && !response_valid,"cancel suppresses retained acknowledgements while READY stalls");
                    allow_ready=1;repeat(160)tick();
                    check(!working && !need_bus && !response_valid && cycles==target_cycle,"only already announced cycle drains");
                end else if((profile==4 || profile==5) && preparations>=(profile==4 || length==2 ? 1 : 2))begin
                    // Cancel after accepting/announcing the next transfer but
                    // before current T4 ends. Captured next data must survive.
                    target_cycle=profile==4 || length==2 ? 2 : 3;
                    cancel=1;cancelled=1;client_valid=0;tick();cancel=0;repeat(200)tick();
                    check(!working && !need_bus && !response_valid && cycles==target_cycle,"late cancellation drains the announced prepared prefix only");
                end else if(profile==6 && preparations>=(length==2 ? 1 : 2) && !handoff_tested)begin
                    handoff_tested=1;continue_granted=0;client_valid=0;repeat(160)tick();
                    check(cycles==(length==2 ? 2 : 3),"late announcement permission removal preserves exactly the announced next cycle");
                    continue_granted=1;
                end else if(profile==0 && stalls && cycles==final_cycles && !paused_final)begin
                    paused_final=1;client_valid=0;repeat(200)tick();
                    check(!working && !need_bus && index<length,"terminal physical cycle returns independently of held logical tail");
                end
                if(!admitted && index==barrier)begin
                    client_valid=0;repeat(80)tick();check(physical_bytes==barrier,"header barrier stops exact byte boundary");admitted=1;
                end
                if(profile==0 && stalls && index==3 && index<length-2)begin client_valid=0;repeat(40)tick();end
            end
            client_valid=0;session=0;repeat(40)tick();
            if(!cancelled)check(index==length && cycles==final_cycles && committed==length,"exact packed transfer and complete logical data");
            if(direction)for(j=0;j<length;j=j+1)
                check(memory[20'(base+j)]==(j<committed ? value_at(j) : 8'ha5),"exact physical write prefix; no duplicate/missing lane");
            if(cancelled)begin
                // Instruction cancellation must permit a new stream without a
                // power reset, including when a carry/response was retained.
                monitor=0;cancelled=0;session=1;length=4;barrier=0;admitted=1;terminal_seen=0;
                base=20'h23451;index=0;cycles=0;falls=0;physical_bytes=0;committed=0;
                for(j=0;j<length;j=j+1)begin memory[20'(base+j)]=direction ? 8'ha5 : value_at(j);commit_end[j]=0;end
                monitor=1;limit=0;
                while(index<length && limit<1000)begin offer();tick();limit=limit+1;end
                check(index==length && cycles==3,"cancelled carry/response cannot block or contaminate restarted stream");
                client_valid=0;session=0;repeat(40)tick();
            end
        end
        $display("PASS pin odd burst: %0d checks, %0d cases extra %0d",checks,cases,EXTRA_SERVICE);$finish;
    end
endmodule
