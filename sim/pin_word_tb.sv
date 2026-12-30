// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pin_word_tb #(parameter bit MODE_8088=1'b0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cancel=0,cpu_rise=0,cpu_fall=0,granted=0,ready_pin=1,session=0;
    reg client_valid=0,client_write=0;
    reg [19:0] client_address=0;
    reg [7:0] client_write_data=0;
    wire client_ready,client_error,word_valid,word_ready,word_write,response_valid,response_ready,need_bus,working,bus_safe;
    wire [7:0] client_read_data;
    wire [19:0] word_address;
    wire [15:0] word_data,response_data,ad_out,ad_oe;
    wire [3:0] a_status_out;
    wire a_status_oe,bhe_out,bhe_oe,status_oe,controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire [2:0] status_out;
    wire bridge_fault,master_fault,word_last,last_cycle;
    reg [7:0] memory[0:1048575];
    reg [19:0] latched_address;
    reg [1:0] latched_lanes;
    wire [15:0] ad_in=MODE_8088 ? {8'd0,memory[latched_address]} :
        latched_lanes==3 ? {memory[20'(latched_address+1)],memory[latched_address]} :
        latched_lanes==2 ? {memory[latched_address],8'd0} : {8'd0,memory[latched_address]};
    reg old_ale=0,old_write=1,old_read=1;
    integer fall_count=0,last_t4_fall=0;
    integer checks=0,case_index=0,physical_cycles=0,writes=0,phase=0,service=0,wait_count=0,limit=0,byte_index=0,i,j,k;
    reg [19:0] base;
    reg [15:0] value,expected;
    reg wr=0,sampled_ready=1;
    reg [31:0] rng=32'h8087face;
    palim8087_pin_word_bridge bridge(
        .word_preview_valid(1'b0),.word_preview_data(16'd0),.client_preview_valid(),.client_preview_data(),.client_header_validated(1'b0),
        .clk(clk),.initialize(initialize),.cancel(cancel),.session(session),.client_next_write(1'b0),.client_next_write_data(16'd0),.client_next_read(1'b0),.client_next_last(1'b0),.terminal_complete(last_cycle && cpu_fall),
        .prepare_valid(),.prepare_ready(1'b0),.prepare_address(),.prepare_last(),.prepare_write(),.prepare_data(),.client_last_word(1'b1),.client_valid(client_valid),.client_write(client_write),
        .client_address(client_address),.client_write_data(client_write_data),.client_ready(client_ready),.client_read_data(client_read_data),.client_error(client_error),
        .word_valid(word_valid),.word_ready(word_ready),.word_write(word_write),.word_last(word_last),.word_address(word_address),.word_data(word_data),
        .response_valid(response_valid),.response_ready(response_ready),.response_data(response_data),.need_bus(need_bus),.faulted(bridge_fault));
    palim8087_pin_word_master #(.CPU_8088(MODE_8088)) master(.prepare_byte(1'b0),.request_byte(1'b0),
        .read_sample_valid(),.read_sample_data(),.clk(clk),.initialize(initialize),.cancel(cancel),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),.granted(granted),.continue_granted(granted),.ready_pin(ready_pin),
        .prepare_valid(1'b0),.prepare_last(1'b0),.prepare_write(1'b0),.prepare_data(16'd0),.prepare_address(20'd0),.prepare_ready(),.request_valid(word_valid),.request_ready(word_ready),.request_write(word_write),.request_last(word_last),.request_address(word_address),.request_data(word_data),
        .response_valid(response_valid),.response_ready(response_ready),.response_data(response_data),.working(working),.bus_safe(bus_safe),.last_cycle(last_cycle),
        .ad_in(ad_in),.ad_out(ad_out),.ad_oe(ad_oe),.a_status_out(a_status_out),.a_status_oe(a_status_oe),.bhe_out(bhe_out),.bhe_oe(bhe_oe),
        .status_out(status_out),.status_oe(status_oe),.controller_ale(controller_ale),.controller_den(controller_den),.controller_dt_r(controller_dt_r),
        .controller_mrdc_n(controller_mrdc_n),.controller_mwtc_n(controller_mwtc_n),.faulted(master_fault));
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d mode %0d: %s",case_index,MODE_8088,why);end endtask
    // Memory model uses only external ALE/strobes/pin data, not master phase.
    always @(posedge clk)begin
        if(initialize)begin old_ale<=0;old_write<=1;old_read<=1;fall_count=0;last_t4_fall=0;end
        else begin
            if(cpu_fall)fall_count=fall_count+1;
            if(controller_ale && !old_ale)begin
                latched_address={a_status_out,ad_out};latched_lanes=MODE_8088 ? 2'b01 : {!bhe_out,!ad_out[0]};
                check(latched_address===20'(base+physical_cycles),"physical address and split order");
                check(latched_lanes===(MODE_8088 ? 2'b01 : base[0] ? (physical_cycles==0 ? 2'b10 : 2'b01) : 2'b11),"physical bank enables");
                physical_cycles=physical_cycles+1;wait_count=case_index%4;
                check(ad_oe==16'hffff,"address pins driven in T1");
            end
            if(!old_write && controller_mwtc_n)begin
                if(latched_lanes[0])memory[latched_address]=ad_out[7:0];
                if(latched_lanes[1])memory[latched_lanes[0] ? 20'(latched_address+1) : latched_address]=ad_out[15:8];
                writes=writes+1;
            end
            if((!old_read && controller_mrdc_n) || (!old_write && controller_mwtc_n))
                begin
                    check(sampled_ready && wait_count==0,"no transfer before synchronized READY");last_t4_fall=fall_count;
                end
            old_ale<=controller_ale;old_write<=controller_mwtc_n;old_read<=controller_mrdc_n;
            if(!granted)check(ad_oe==0 && !a_status_oe && !bhe_oe && !status_oe,"no drive before grant or after release");
            if(granted && !controller_mrdc_n)check(ad_oe===(MODE_8088 ? 16'hff00 : 16'h0000),"read floats data lane;8088 retains upper address");
            if(granted && MODE_8088 && (!controller_mrdc_n || !controller_mwtc_n))check(ad_out[15:8]===latched_address[15:8],"8088 upper address retained");
            check(!(cpu_rise && cpu_fall),"separate phase strobes");
        end
    end
    task tick;
        begin
            cpu_rise=phase==0;cpu_fall=phase==3;
            if(cpu_rise)begin
                ready_pin=wait_count==0;sampled_ready=ready_pin;
                if((!controller_mrdc_n || !controller_mwtc_n) && wait_count>0)wait_count=wait_count-1;
            end
            if(phase==1 && case_index[3])ready_pin=~sampled_ready;
            #1;
            if(client_valid && client_ready)begin
                if(!client_write || byte_index==1)
                    check(physical_cycles>0 && fall_count+(cpu_fall ? 1 : 0)>=last_t4_fall+1 &&
                        controller_mrdc_n && controller_mwtc_n,"word acknowledgements cannot precede final T4 end");
                if(!client_write)check(client_read_data===(byte_index==0 ? expected[7:0] : expected[15:8]),"logical read assembly");
                byte_index=byte_index+1;
            end
            @(posedge clk);#1;phase=(phase+1)%8;service=service+1;
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
        end
    endtask
    task reset;
        begin initialize=1;tick();initialize=0;client_valid=0;session=0;cancel=0;granted=0;byte_index=0;physical_cycles=0;writes=0;wait_count=0;tick();end
    endtask
    initial begin
        reset();
        for(case_index=0;case_index<512;case_index=case_index+1)begin
            reset();base=case_index<4 ? (case_index==0 ? 20'd0 : case_index==1 ? 20'd1 : case_index==2 ? 20'hffffe : 20'hfffff) : rng[19:0];
            wr=case_index[0];value=rng[31:16];expected={8'(base+1)^8'ha5,base[7:0]^8'h5a};
            memory[base]=expected[7:0];memory[20'(base+1)]=expected[15:8];session=1;limit=0;
            while(byte_index<2 && limit<600)begin
                client_write=wr;client_address=base+20'(byte_index);client_write_data=byte_index==0 ? value[7:0] : value[15:8];
                client_valid=rng[0] || rng[2];if(limit>case_index%13+5)granted=1;
                tick();limit=limit+1;
            end
            client_valid=0;check(byte_index==2 && !master_fault && !bridge_fault,"word completes without protocol fault");
            repeat(4)tick();check(physical_cycles==((MODE_8088 || base[0]) ? 2 : 1),"one aligned8086 word, two split/8088 cycles");
            check(writes==(wr ? physical_cycles : 0),"one write side effect per physical cycle");
            if(wr)check({memory[20'(base+1)],memory[base]}===value,"external bytes written exactly");
            session=0;repeat(3)tick();check(!need_bus,"session releases lease");granted=0;tick();
        end
        // A staged low write cancelled before its high byte has no pin write.
        reset();base=20'h12345;session=1;client_write=1;client_address=base;client_write_data=8'h12;client_valid=1;
        tick();client_valid=0;cancel=1;tick();cancel=0;repeat(12)tick();check(writes==0 && physical_cycles==0,"cancel staged write before bus transaction");
        // Cancel an announced cycle while READY stalls: finish that cycle only.
        for(k=0;k<2;k=k+1)begin
            reset();base=20'h12345;session=1;granted=1;client_write=1'(k);client_valid=1;client_address=base;client_write_data=8'h12;
            tick();if(k)begin client_address=base+20'd1;client_write_data=8'h34;end limit=0;
            while(controller_mwtc_n && controller_mrdc_n && limit<100)begin tick();limit=limit+1;end
            check(!controller_mwtc_n || !controller_mrdc_n,"active transfer reached");cancel=1;client_valid=0;tick();cancel=0;session=0;
            limit=0;while(working && limit<200)begin tick();limit=limit+1;end
            check(!working && !response_valid && physical_cycles==1 && writes==k,"cancel finishes active cycle, aborts unstarted split byte");
        end
        initialize=1;#1;check(ad_oe==0 && !status_oe && controller_mrdc_n && controller_mwtc_n,"reset disables drivers/strobes");
        $display("PASS pin word: %0d checks mode %0d",checks,MODE_8088);$finish;
    end
endmodule
