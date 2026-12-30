// SPDX-License-Identifier: GPL-3.0-or-later
// Own synthetic CPU prefetch/QS, alternate master and public pin memory.
// FNINIT is decoded from real queued bytes, never forced into the RTL.
`timescale 1ns/1ps
module pin_control_collision_tb #(parameter bit MODE_8088=0,parameter integer EXTRA_SERVICE=0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,cpu_rise=0,cpu_fall=0,pointer_power_initialize=1,cpu_waiting=0,response_ready=0;
    reg [15:0] cpu_ad=0,cpu_read_word=0;
    reg [3:0] cpu_a=0;
    reg cpu_bhe=1,cpu_drive=0,cpu_data=0,cpu_gt=0,other_low=0,allow_grant=0;
    reg [2:0] cpu_status=7;
    reg [1:0] qs_in=0;
    reg ready_pin=1;
    wire [15:0] ad_in,ad_out,ad_oe;
    wire [3:0] a_status_out,a_status_in;
    wire a_status_oe,bhe_out,bhe_oe,bhe_in,status_oe,rq0_drive_low,rq1_drive_low;
    wire [2:0] status_out,status_in;
    wire controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    wire rq0_n=!(cpu_gt || rq0_drive_low),rq1_n=!(other_low || rq1_drive_low);
    wire pin_faulted,tracking_faulted,memory_faulted,wait_decoded;
    wire [2:0] tracked_queue_count,stack_top,pointer_defined_mask;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire response_valid,response_numeric,response_cycles_saturated;
    wire [1:0] response_code;
    wire [15:0] response_word,response_defined_mask,tag_word,control_word,status_word,status_defined_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    wire busy,interrupt_pin,interrupt_pending;
    wire inspect_valid=0,inspect_response_ready=1;
    wire [2:0] inspect_slot=0,inspect_limb=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    wire [15:0] inspect_response_data;
    reg [7:0] memory[0:1048575];
    reg [19:0] latched_address=0,base=0;
    reg [1:0] latched_lanes=1;
    wire [15:0] mem_word=MODE_8088 ? {8'd0,memory[latched_address]} : latched_lanes==3 ?
        {memory[20'(latched_address+1)],memory[latched_address]} : latched_lanes==2 ? {memory[latched_address],8'd0} : {8'd0,memory[latched_address]};
    wire [15:0] read_drive=cpu_data ? cpu_read_word : !controller_mrdc_n ? mem_word : 16'd0;
    assign ad_in=cpu_drive ? cpu_ad : (ad_out & ad_oe) | (read_drive & ~ad_oe);
    assign a_status_in=a_status_oe ? a_status_out : cpu_a;
    assign bhe_in=bhe_oe ? bhe_out : cpu_bhe;
    assign status_in=status_oe ? status_out : cpu_status;
    reg old_ale=0,old_read=1,old_write=1,old_rq=0,old_busy=0,old_irq=0;
    reg host_owns=1,grant_pending=0,monitor=0,cancel_seen=0,restarted=0;
    integer checks=0,cases=0,scenario=0,direction=0,alignment=0,cycles=0,falls=0,last_t4=0;
    integer cancels=0,waits=0,acks=0,written=0,releases=0,limit=0,j=0;
    reg [19:0] saved_ip,saved_dp;
    reg [10:0] saved_opcode;
    reg [2:0] saved_mask;
    reg [63:0] operand_image=64'h401c000000000000;
    reg [111:0] pending_image=112'h0000000000000000ffff808103fe;
    palim8087_pin_slice #(.CPU_8088(MODE_8088)) dut(.*);
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"scenario %0d write %0d odd %0d cycles %0d: %s",scenario,direction,alignment,cycles,why);end
    endtask
    // Sample actual handshakes at their accepting edge, before register updates.
    always @(posedge clk)if(!initialize && monitor)begin
        if(dut.cancel)begin
            cancels=cancels+1;cancel_seen=1;
            check(!(dut.front_valid && dut.front_ready) && !dut.response_valid_word,"FNINIT cannot acknowledge cancelled data");
        end
        if(wait_decoded)waits=waits+1;
        if(dut.front_valid && dut.front_ready)begin
            check(!cancel_seen,"no old byte acknowledgement after FNINIT");acks=acks+1;
            if(dut.front_write && 20'(dut.front_address-base)%2==1)
                check(20'(dut.front_address-base)+1<=written,"high write byte requires the physically committed prefix");
        end
        if(dut.response_valid_word && dut.response_ready_word)
            check(falls+(cpu_fall ? 1 : 0)>=last_t4+1,"word acknowledgement cannot precede final T4 end");
    end
    task tick;
        begin
            @(posedge clk);#1;
            if(!initialize)begin
                if(cpu_fall)falls=falls+1;
                if(pin_faulted || tracking_faulted || memory_faulted)$display("FAULT pin=%b track=%b mem=%b bridge=%b master=%b rq=%b front=%h data=%h",pin_faulted,tracking_faulted,memory_faulted,dut.bridge_fault,dut.master_fault,dut.rq_fault,dut.front_address,dut.front_write_data);
                check(!pin_faulted && !tracking_faulted && !memory_faulted,"pin/queue/transport remain synchronized");
                check(!(cpu_drive && ad_oe!=0),"no CPU/data contention");
                if(busy!=old_busy || interrupt_pin!=old_irq)check(cpu_rise,"BUSY/INT change on CPU rise");
                if(controller_ale && !old_ale)begin
                    latched_address={a_status_out,ad_out};latched_lanes=MODE_8088 ? 1 : {!bhe_out,!ad_out[0]};cycles=cycles+1;
                    check(!host_owns,"no local cycle before CPU grant");
                end
                if(!old_write && controller_mwtc_n)begin
                    if(latched_lanes[0])begin memory[latched_address]=ad_out[7:0];written=written+1;end
                    if(latched_lanes[1])begin memory[latched_lanes[0] ? 20'(latched_address+1) : latched_address]=ad_out[15:8];written=written+1;end
                end
                if((!old_read && controller_mrdc_n) || (!old_write && controller_mwtc_n))last_t4=falls;
                if(rq0_drive_low && !old_rq)begin
                    if(host_owns)grant_pending=1;
                    else begin host_owns=1;releases=releases+1;end
                end
                if(rq1_drive_low)check(ad_oe==0 && !a_status_oe && !status_oe,"float throughout downstream grant");
                old_ale=controller_ale;old_read=controller_mrdc_n;old_write=controller_mwtc_n;old_rq=rq0_drive_low;
                old_busy=busy;old_irq=interrupt_pin;
            end
        end
    endtask
    task rise;begin cpu_rise=1;tick();cpu_rise=0;repeat(2+EXTRA_SERVICE)tick();end endtask
    task fall;begin cpu_fall=1;tick();cpu_fall=0;repeat(4+EXTRA_SERVICE)tick();end endtask
    task cycle;begin rise();fall();end endtask
    task idle;
        begin
            cpu_drive=0;cpu_data=0;cpu_status=7;
            if(allow_grant && grant_pending && !rq0_drive_low)begin
                cpu_gt=1;cycle();cpu_gt=0;grant_pending=0;host_owns=0;
            end else cycle();
        end
    endtask
    task read_cpu(input [2:0] kind,input [19:0] addr,input reg pair,input [15:0] value);
        begin
            check(host_owns && ad_oe==0,"CPU reads only with bus ownership");
            cpu_status=kind;cpu_drive=0;cpu_data=0;rise();fall();
            cpu_ad=addr[15:0];cpu_a=addr[19:16];cpu_bhe=MODE_8088 ? 1'b1 : !(pair || addr[0]);cpu_drive=1;
            rise();fall();cpu_drive=0;cpu_data=1;cpu_read_word=value;
            rise();fall();rise();cpu_status=7;fall();cpu_data=0;
        end
    endtask
    task fetch(input [19:0] addr,input [7:0] value);
        begin read_cpu(4,addr,0,!MODE_8088 && addr[0] ? {value,8'd0} : {8'd0,value});end
    endtask
    task consume(input [1:0] marker);
        begin qs_in=marker;idle();qs_in=0;end
    endtask
    task instruction(input [15:0] code);
        begin fetch(20'h80000,code[15:8]);consume(1);fetch(20'h80001,code[7:0]);consume(3);end
    endtask
    task dummy;
        begin
            if(MODE_8088 || base[0])begin
                read_cpu(5,base,0,MODE_8088 ? {8'd0,memory[base]} : {memory[base],8'd0});
                read_cpu(5,base+20'd1,0,{8'd0,memory[20'(base+1)]});
            end else read_cpu(5,base,1,{memory[20'(base+1)],memory[base]});
        end
    endtask
    task other_turn;
        begin
            idle();check(ad_oe==0,"alternate ownership floats our bus");idle();
            other_low=1;idle();other_low=0;
        end
    endtask
    task report(input reg numeric);
        begin
            limit=0;while(!response_valid && limit<3000)begin idle();limit=limit+1;end
            check(response_valid && response_code==0 && response_numeric==numeric,"only expected instruction response");
            response_ready=1;tick();response_ready=0;
            limit=0;while((!host_owns || grant_pending || rq0_drive_low) && limit<300)begin idle();limit=limit+1;end
            check(host_owns && ad_oe==0,"CPU bus ownership recovered");idle();idle();
        end
    endtask
    task reset;
        begin
            monitor=0;initialize=1;tick();initialize=0;pointer_power_initialize=0;step_enable=1;
            qs_in=0;cpu_status=7;cpu_drive=0;cpu_data=0;cpu_gt=0;other_low=0;ready_pin=1;allow_grant=0;
            old_ale=0;old_read=1;old_write=1;old_rq=0;old_busy=0;old_irq=0;
            host_owns=1;grant_pending=0;cpu_waiting=0;response_ready=0;cycles=0;written=0;releases=0;falls=0;last_t4=0;
            cancel_seen=0;restarted=0;cancels=0;waits=0;acks=0;cases=cases+1;idle();
        end
    endtask
    initial begin
        $dumpfile("waves.vcd");
        $dumpvars(0,clk,initialize,cpu_rise,cpu_fall,cpu_gt,other_low,qs_in,ready_pin,cpu_waiting,busy,interrupt_pin,
            controller_ale,controller_mrdc_n,controller_mwtc_n,rq0_drive_low,rq1_drive_low,response_valid,response_numeric,
            ad_out,ad_oe,a_status_out,a_status_oe,bhe_out,bhe_oe,status_out,status_oe,
            monitor,scenario,direction,alignment);
        for(direction=0;direction<2;direction=direction+1)for(alignment=0;alignment<2;alignment=alignment+1)
        for(scenario=0;scenario<9;scenario=scenario+1)begin
            reset();
            if(direction)begin instruction(16'hd9e8);report(1);end // store an exact1
            base=alignment ? 20'hfffff : 20'h10000;
            for(j=0;j<8;j=j+1)memory[20'(base+j)]=direction ? 8'ha5 : operand_image[8*j +: 8];
            instruction(direction ? 16'hdf38 : 16'hdd00);
            // Prefetched bytes fit both CPU queues; no bus fetch during grant.
            if(scenario==0)fetch(20'h80002,8'h9b);
            else begin
                fetch(20'h80002,8'hdb);fetch(20'h80003,8'he3);
                fetch(20'h80004,8'hd9);fetch(20'h80005,8'he8);
            end
            // Issue a forwarded peer request before our operand is accepted.
            // CPU still owns the bus until its later grant, so dummy reads are legal.
            if(scenario==8)begin other_low=1;idle();other_low=0;idle();end
            dummy();
            cycles=0;written=0;releases=0;monitor=1;
            if(scenario!=0)consume(1); // DB only; E3 remains prefetched
            if(scenario==1)begin
                limit=0;while(!grant_pending && limit<200)begin idle();limit=limit+1;end
                check(grant_pending && cycles==0,"cancel only after an upstream request was issued");
                consume(3);check(cancels==1,"no-wait init decoded before late grant");allow_grant=1;
            end else if(scenario==8)begin
                saved_ip=instruction_address;saved_dp=operand_address;saved_opcode=instruction_opcode;saved_mask=pointer_defined_mask;
                allow_grant=1;limit=0;
                while(!rq1_drive_low && limit<200)begin idle();limit=limit+1;end
                check(rq1_drive_low && cycles==0,"forwarded grant precedes any self cycle");
                idle();idle(); // peer owns bus and return detector is rearmed
                consume(3);
                repeat(3)begin idle();check(ad_oe==0 && !a_status_oe && !status_oe && !host_owns && cycles==0,"FNINIT cannot revoke forwarded peer ownership");end
                check(cancels==1,"FNINIT accepted during forwarded ownership");
                other_low=1;idle();other_low=0;
            end else begin
                allow_grant=1;limit=0;
                while(!controller_ale && limit<200)begin idle();limit=limit+1;end
                check(cycles==1,"first physical T1 reached");
                saved_ip=instruction_address;saved_dp=operand_address;saved_opcode=instruction_opcode;saved_mask=pointer_defined_mask;
                if(scenario==0)begin
                    ready_pin=0;cpu_waiting=1;consume(1);
                    repeat(4)begin idle();check(busy && status_word[15],"WAIT must see BUSY throughout operand transfer");end
                    check(waits==1 && cancels==0 && !response_valid,"WAIT observes but never cancels/dispatches an ESC");
                    other_low=1;idle();other_low=0;ready_pin=1;
                end else if(scenario==2)begin
                    // QS on the next fall is within the first active cycle.
                    consume(3);
                end else if(scenario==3)begin
                    ready_pin=0;idle();idle();other_low=1;consume(3);other_low=0;
                    repeat(3)begin idle();check(!host_owns && !rq1_drive_low && (!response_valid || !response_numeric),"cancelled READY cycle retains ownership without numeric completion");end
                    check(cancels==1 && control_word==16'h03ff && tag_word==16'hffff && stack_top==0,"INIT state precedes restart while old bus cycle drains");
                    check(instruction_address==saved_ip && operand_address==saved_dp && instruction_opcode==saved_opcode && pointer_defined_mask==saved_mask,"INIT keeps pointers before restarted instruction");
                    check(response_valid && response_code==0 && !response_numeric && tracked_queue_count==2,"INIT response and following prefetch retained during READY stall");
                    response_ready=1;tick();response_ready=0;consume(1);consume(3);
                    limit=0;while(!response_valid && limit<100)begin idle();limit=limit+1;end
                    check(response_valid && response_numeric && stack_top==7 && instruction_address==20'h80004,"new prefetched instruction completes before old physical cycle drains");
                    restarted=1;
                    ready_pin=1;
                end else if(scenario==6 || scenario==7)begin
                    other_low=1;idle();other_low=0;limit=0;
                    while(!rq1_drive_low && limit<200)begin idle();limit=limit+1;end
                    check(rq1_drive_low && cycles==1,"peer grant waits for first cycle and prevents another announcement");
                    if(scenario==6)begin idle();idle();end
                    // Scenario7 accepts E3 as the grant pulse ends;6 is already OTHER.
                    consume(3);idle();idle();
                    repeat(3)begin idle();check(ad_oe==0 && !a_status_oe && !status_oe && !host_owns && cycles==1,"FNINIT cannot steal bus or produce data cycles during peer ownership");end
                    check(cancels==1,"FNINIT decoded during peer grant/ownership");
                    other_low=1;idle();other_low=0;
                end else begin
                    idle();idle();
                    if(scenario==5)begin:cancel_announced
                        // Observe the actual announcement: odd packing has a
                        // descriptor boundary instead of the old split-half path.
                        limit=0;
                        while(limit<30)begin
                            rise();
                            if(status_oe && status_out==(direction ? 6 : 5))begin
                                qs_in=3;fall();qs_in=0;disable cancel_announced;
                            end
                            fall();limit=limit+1;
                        end
                        check(0,"next cycle must announce before late cancellation");
                    end else begin qs_in=3;idle();qs_in=0;end
                end
            end
            // Respond to any pending alternate-master grant and release once.
            limit=0;
            while((!response_valid || !host_owns) && limit<1000)begin
                if(rq1_drive_low)other_turn();else idle();
                limit=limit+1;
            end
            if(scenario==0)begin
                cpu_waiting=0;check(cancels==0 && waits==1,"WAIT preserved transfer");report(1);
                check(stack_top==(direction ? 0 : 7),"normal WAIT transfer retires once");
            end else begin
                idle(); // BUSY/INT pads sample the accepted INIT at a CPU rise.
                check(cancels==1 && control_word==16'h03ff,"decoded FNINIT accepted once");
                if(!restarted)check(tag_word==16'hffff && stack_top==0,"INIT empties old stack");
                else check(stack_top==7 && tag_word!=16'hffff,"late cancelled transfer cannot empty restarted stack");
                check(!busy && !interrupt_pin && !interrupt_pending,"INIT/restarted completion clears BUSY/IR/INT");report(restarted);
                repeat(8)idle();check(!response_valid,"cancelled numeric operation cannot report later");
                if(scenario==1 || scenario==8)check(cycles==0,"cancelled ungranted/forwarded request produces no transfer");
                else begin
                    check(cycles==(scenario==5 ? 2 : 1),"cancel completes only the physical prefix already announced");
                    if(!restarted)check(instruction_address==saved_ip && operand_address==saved_dp && instruction_opcode==saved_opcode && pointer_defined_mask==saved_mask,"FNINIT preserves original pointers");
                end
                if(direction)check(written==((scenario==1 || scenario==8) ? 0 : (MODE_8088 ? (scenario==5 ? 2 : 1) : base[0] ? (scenario==5 ? 3 : 1) : (scenario==5 ? 4 : 2))),"complete exactly the already announced write lanes");
                if(!restarted)begin
                    check(tracked_queue_count==2,"FNINIT preserves prefetched following instruction");
                    consume(1);consume(3);report(1);
                end
                check(stack_top==7 && instruction_address==20'h80004,"execute prefetched FLD1 after FNINIT without refetch");
            end
            if(direction)for(j=0;j<8;j=j+1)
                check(memory[20'(base+j)]===(j<written ? (j==0 ? 8'd1 : 8'd0) : 8'ha5),"physical write prefix only; no rollback or extra write");
            check(releases==1,"one upstream exchange completes despite WAIT/init");
            $display("COLLISION scenario=%0d write=%0d odd=%0d cycles=%0d acks=%0d",scenario,direction,alignment,cycles,acks);
        end
        // Pending IRQ masked by IEM, then CPU WAIT during FNSAVE and RQ/GT1.
        // Saving the pending context is supported; post-save INIT waits for ack.
        direction=1;
        for(scenario=9;scenario<=10;scenario=scenario+1)
        for(alignment=0;alignment<2;alignment=alignment+1)begin
            reset();base=alignment ? 20'hfffff : 20'h10000;
            for(j=0;j<14;j=j+1)memory[20'(base+j)]=pending_image[8*j +: 8];
            instruction(16'hd920);dummy();allow_grant=1;report(0);idle();
            check(interrupt_pending && busy && !interrupt_pin,"IEM masks the restored pending IRQ before WAIT");
            if(scenario==10)begin
                allow_grant=0;base=20'h50000;memory[base]=8'hff;memory[base+1]=3;
                instruction(16'hd928);dummy();allow_grant=1;report(0);idle();
                check(control_word==16'h03ff && interrupt_pending && status_word[5:0]==1,
                    "CPU FLDCW remasks error without clearing pending state before save");
            end
            allow_grant=0;base=alignment ? 20'hfffff : 20'h30000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=8'ha5;
            instruction(16'hdd30);fetch(20'h80002,8'h9b);dummy();
            cycles=0;written=0;releases=0;monitor=1;allow_grant=1;
            limit=0;while(!controller_ale && limit<200)begin idle();limit=limit+1;end
            ready_pin=0;cpu_waiting=1;consume(1);idle();idle();
            check(waits==1 && cancels==0 && interrupt_pin && busy,"WAIT exposes pending IRQ while memory transfer remains active");
            other_low=1;idle();other_low=0;ready_pin=1;
            limit=0;while(cycles<(MODE_8088 ? 94 : 47+int'(base[0])) && limit<1000)begin
                if(rq1_drive_low)other_turn();else idle();limit=limit+1;
            end
            check(cycles==(MODE_8088 ? 94 : 47+int'(base[0])),"pending FNSAVE reaches last physical cycle");
            step_enable=0;repeat(20)idle();
            check(host_owns && ad_oe==0 && !response_valid,"pending save returns physical bus while retirement paused");
            check(interrupt_pending && busy && interrupt_pin && control_word==(scenario==10 ? 16'h03ff : 16'h03fe) && dut.tracked.core.accepted_bytes<94,"no early high-byte ack/post-save INIT or IRQ clear");
            step_enable=1;report(0);idle();cpu_waiting=0;
            check(!interrupt_pending && !busy && !interrupt_pin && control_word==16'h03ff,"post-save INIT clears IRQ only after retirement");
            check(memory[base]==(scenario==10 ? 8'hff : 8'hfe) && memory[20'(base+1)]==3 && memory[20'(base+2)]==8'h81 && memory[20'(base+3)]==8'h80,"saved image contains pre-INIT pending state");
            check(releases==1,"WAIT and alternate owner preserve one save lease");
        end
        $display("PASS pin control collision: %0d checks, %0d cases mode %0d extra %0d",checks,cases,MODE_8088,EXTRA_SERVICE);$finish;
    end
endmodule
