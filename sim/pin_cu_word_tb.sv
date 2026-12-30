// SPDX-License-Identifier: GPL-3.0-or-later
// Original project adaptation of own pin_context_control_tb at8229417.
// CU word WAIT/completion and cancellation; no native timing oracle.
// FNINIT is decoded from real queued bytes, never forced into the RTL.
`timescale 1ns/1ps
module pin_cu_word_tb #(parameter bit MODE_8088=0,parameter integer EXTRA_SERVICE=0);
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
    reg inspect_valid=0,inspect_response_ready=0;
    reg [2:0] inspect_slot=0,inspect_limb=0;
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
    reg [111:0] environment_image;
    reg [15:0] seed_cw,seed_sw,target_cw,expected_word;
    integer operation,flag_case,pause_case,phase,normal_cases=0,cancel_cases=0;
    integer held_cycles,guard,limb;
    reg expected_pending;
    task prepare_word;
        begin
            direction=operation!=0;reset();inspect_valid=0;inspect_response_ready=0;
            seed_cw=flag_case==0 ? 16'h0395 : flag_case==2 ? 16'h03fb : 16'h03ff;
            seed_sw=16'h4500|16'(((operation+alignment+pause_case)&7)<<11)|
                (flag_case==0 ? 16'd0 : 16'h0004)|(flag_case==2 ? 16'h8080 : 16'd0);
            environment_image={16'h4000,16'h5678,16'h1345,16'h2345,16'hffff,seed_sw,seed_cw};
            base=20'h20000;
            for(j=0;j<14;j=j+1)memory[20'(base+j)]=environment_image[8*j +:8];
            instruction(16'hd920);dummy();allow_grant=1;report(0);
            check(control_word==seed_cw && status_word==seed_sw && interrupt_pending==(flag_case==2),"known CU source state prepared");
            saved_ip=instruction_address;saved_dp=operand_address;saved_opcode=instruction_opcode;saved_mask=pointer_defined_mask;
            target_cw=flag_case==0 ? 16'h0fff : flag_case==1 ? 16'h03fb : flag_case==2 ? 16'h03ff : 16'h037b;
            expected_pending=operation==0 ? flag_case!=0 : flag_case==2;
            expected_word=operation==1 ? seed_cw : seed_sw;
            base=alignment ? 20'hfffff : 20'h60000;allow_grant=0;
            memory[20'(base-1)]=8'h5a;memory[base]=operation==0 ? target_cw[7:0] : 8'h69;
            memory[20'(base+1)]=operation==0 ? target_cw[15:8] : 8'h96;memory[20'(base+2)]=8'ha5;
        end
    endtask
    task begin_word(input reg cancelling);
        begin
            instruction(operation==0 ? 16'hd928 : operation==1 ? 16'hd938 : 16'hdd38);
            if(cancelling)begin
                fetch(20'h80002,8'hdb);fetch(20'h80003,8'he3);
                fetch(20'h80004,8'hd9);fetch(20'h80005,8'he8);
            end else fetch(20'h80002,8'h9b);
            // Retain a real decoded descriptor until one explicit enabled edge
            // admits it; the CPU dummy word is already complete and immutable.
            step_enable=0;dummy();cycles=0;written=0;releases=0;last_t4=0;
            check(!response_valid && control_word==seed_cw,"no CU effect before admission");
            step_enable=1;tick();step_enable=0;monitor=1;
            memory[base]=8'h5a;memory[20'(base+1)]=8'ha5;
            consume(1); // WAIT or DB from prefetch, not a forced internal command
            if(!cancelling)cpu_waiting=1;
            repeat(2)begin idle();check(busy && status_word[15] && !response_valid,"CU word BUSY/B must cover admitted paused instruction");end
            check(control_word==seed_cw && instruction_address==saved_ip && operand_address==saved_dp,"paused CU admission cannot publish CW or pointers");
            if(!cancelling)check(waits==1 && cancels==0,"WAIT observes CU without cancelling or dispatching ESC");
        end
    endtask
    task verify_old_pointers;
        begin check(instruction_address==saved_ip && operand_address==saved_dp && instruction_opcode==saved_opcode && pointer_defined_mask==saved_mask,"CU words preserve all persistent pointers");end
    endtask
    task take_response(input reg numeric);
        begin
            limit=0;while(!response_valid && limit<300)begin idle();limit=limit+1;end
            check(response_valid && response_code==0 && response_numeric==numeric,"exact CU/INIT/fresh instruction completion");
            response_ready=1;tick();response_ready=0;
        end
    endtask
    task inspect_one;
        begin
            for(limb=0;limb<5;limb=limb+1)begin
                inspect_slot=7;inspect_limb=3'(limb);inspect_valid=1;inspect_response_ready=0;guard=0;
                while(!inspect_ready && guard<100)begin tick();guard=guard+1;end
                check(inspect_ready,"fresh payload inspection ready");tick();inspect_valid=0;guard=0;
                while(!inspect_response_valid && guard<100)begin tick();guard=guard+1;end
                check(inspect_response_valid && !inspect_response_error && inspect_response_data==
                    (limb==3 ? 16'h8000 : limb==4 ? 16'h3fff : 16'd0),"old CU transport cannot corrupt new FLD1");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task normal_word;
        begin
            prepare_word();begin_word(0);step_enable=1;
            if(operation==0)begin
                if(pause_case)begin
                    limit=0;while(dut.tracked.core.accepted_bytes<2 && limit<100)begin tick();limit=limit+1;end
                    step_enable=0;
                    check(dut.tracked.core.accepted_bytes==2 && control_word==seed_cw,"captured FLDCW word still awaits architectural commit");
                    repeat(4)begin idle();check(busy && status_word[15] && !response_valid && control_word==seed_cw,"FLDCW stays BUSY after captured bytes before CW commit");end
                    step_enable=1;
                end
                limit=0;while(!response_valid && limit<200)begin idle();limit=limit+1;end
                check(control_word==target_cw,"FLDCW uses CPU-captured word despite poisoned memory");
                check(cycles==0 && written==0 && !grant_pending && releases==0,"FLDCW does not reread memory or acquire RQGT");
            end else begin
                limit=0;while(!grant_pending && limit<100)begin idle();limit=limit+1;end
                check(grant_pending && cycles==0 && busy,"CU store remains BUSY before delayed grant");
                allow_grant=1;limit=0;while(!controller_ale && limit<200)begin idle();limit=limit+1;end
                ready_pin=0;held_cycles=cycles;
                repeat(5)begin idle();check(busy && status_word[15] && !response_valid && cycles==held_cycles && written==0,"CU store WAIT holds through READY with no physical commit");end
                ready_pin=1;
                if(pause_case)begin
                    // Last physical T1 is the first aligned word, otherwise
                    // the byte at offset1. Pause only logical service.
                    if(MODE_8088 || alignment)begin
                        limit=0;while(!(controller_ale && latched_address==20'(base+1)) && limit<100)begin idle();limit=limit+1;end
                        check(limit<100,"last CU write byte cycle reached");
                    end
                    step_enable=0;limit=0;
                    while(!host_owns && limit<100)begin idle();limit=limit+1;end
                    repeat(4)begin idle();check(host_owns && busy && status_word[15] && !response_valid,"CU store BUSY survives physical return until final ack retires");end
                    step_enable=1;
                end
                limit=0;while(!response_valid && limit<300)begin idle();limit=limit+1;end
                check(cycles==(MODE_8088 || alignment ? 2 : 1) && written==2,"exact two-byte CU store and bank count");
                check(memory[base]==expected_word[7:0] && memory[20'(base+1)]==expected_word[15:8],"CU store snapshot ignores CPU dummy data and own BUSY overlay");
                check(control_word==seed_cw,"CU store cannot modify CW");
            end
            check(response_valid && response_code==0 && !response_numeric,"CU word completed without numeric classification");
            verify_old_pointers();
            check(interrupt_pending==expected_pending,"word completion retains or creates selected pending state");
            repeat(6)begin idle();check(response_valid && busy==expected_pending && status_word[15]==expected_pending,"held diagnostic response does not prolong CU BUSY; IR still holds it");end
            check(interrupt_pin==expected_pending,"selected WAIT/IR profile exposed independently of CU transfer");
            take_response(0);idle();verify_old_pointers();
            check(memory[20'(base-1)]==8'h5a && memory[20'(base+2)]==8'ha5,"CU word never touches guard bytes");
            check(waits==1 && cancels==0 && releases==(operation==0 ? 0 : 1),"one WAIT and exact CU exchange count");
            cpu_waiting=0;idle();
            check(interrupt_pin==(expected_pending && !(control_word & 16'h0080)) && busy==expected_pending,
                "after WAIT exits, loaded IEM controls INT while retained IR controls BUSY");
            monitor=0;normal_cases=normal_cases+1;
        end
    endtask
    task fast_fldcw;
        begin
            flag_case=0;pause_case=0;prepare_word();
            instruction(16'hd928);fetch(20'h80002,8'h9b);dummy();
            cycles=0;written=0;releases=0;monitor=1;
            memory[base]=8'h5a;memory[20'(base+1)]=8'ha5;
            consume(1);cpu_waiting=1;limit=0;
            while(!response_valid && limit<100)begin
                if(control_word!=target_cw)check(busy && status_word[15],"unstalled FLDCW cannot release WAIT before CW commit");
                idle();limit=limit+1;
            end
            check(response_valid && control_word==target_cw && cycles==0 && written==0 && !grant_pending,"unstalled captured FLDCW completes without external cycles");
            repeat(4)begin idle();check(!busy && !status_word[15] && response_valid,"no fabricated minimum BUSY pulse after completed FLDCW");end
            verify_old_pointers();take_response(0);cpu_waiting=0;monitor=0;normal_cases=normal_cases+1;
        end
    endtask
    task cancel_word;
        begin
            flag_case=0;prepare_word();begin_word(1);
            if(operation==0)begin
                if(phase)begin
                    step_enable=1;limit=0;while(dut.tracked.core.accepted_bytes<2 && limit<100)begin tick();limit=limit+1;end
                    step_enable=0;check(control_word==seed_cw,"cancel captured FLDCW before commit");
                end
                consume(3);step_enable=1;
            end else begin
                step_enable=1;
                if(phase==0)begin
                    limit=0;while(!grant_pending && limit<100)begin idle();limit=limit+1;end
                    check(grant_pending && cycles==0,"cancel CU only after upstream request was issued");
                end
                if(phase!=0)begin
                    allow_grant=1;limit=0;while(!controller_ale && limit<100)begin idle();limit=limit+1;end
                    if(phase==1)begin ready_pin=0;repeat(5)idle();end
                    else if(phase==2)begin
                        if(MODE_8088 || alignment)begin limit=0;while(!(controller_ale && latched_address==20'(base+1)) && limit<100)begin idle();limit=limit+1;end end
                        ready_pin=0;repeat(5)idle();
                    end else begin
                        if(MODE_8088 || alignment)begin
                            limit=0;while(!(controller_ale && latched_address==20'(base+1)) && limit<100)begin idle();limit=limit+1;end
                            check(limit<100,"cancel after final CU physical cycle is launched");
                        end
                        step_enable=0;limit=0;while(!host_owns && limit<100)begin idle();limit=limit+1;end
                        check(host_owns && !response_valid && busy,"cancel CU after physical word while retirement paused");
                    end
                end
                consume(3);step_enable=1;
            end
            limit=0;while(cancels==0 && limit<100)begin idle();limit=limit+1;end
            check(cancels==1 && control_word==16'h03ff && tag_word==16'hffff && stack_top==0,"FNINIT cancels CU word and resets banks once");
            verify_old_pointers();take_response(0);check(tracked_queue_count==2,"CU cancellation preserves prefetched following instruction");
            consume(1);consume(3);take_response(1);idle();inspect_one();
            ready_pin=1;allow_grant=1;limit=0;
            while((!host_owns || grant_pending || rq0_drive_low) && limit<200)begin idle();limit=limit+1;end
            repeat(12)begin idle();check(!response_valid && control_word==16'h03ff && tag_word==16'h3fff && instruction_address==20'h80004 && operand_address==saved_dp,"old CU drain cannot clobber fresh state or report again");end
            inspect_one();check(written<=2 && cycles<=(MODE_8088 || alignment ? 2 : 1),"cancelled CU has no extra physical byte/cycle");
            if(operation==0)check(cycles==0 && written==0 && releases==0,"cancelled FLDCW still never rereads captured word");
            else begin
                check(releases==1,"cancelled CU store completes one upstream exchange");
                for(j=0;j<2;j=j+1)check(memory[20'(base+j)]===(j<written ? expected_word[8*j +:8] : (j==0 ? 8'h5a : 8'ha5)),"cancelled CU store preserves exact physical prefix");
            end
            monitor=0;cancel_cases=cancel_cases+1;
        end
    endtask
    initial begin
        $dumpfile("waves.vcd");
        $dumpvars(0,clk,initialize,step_enable,cpu_rise,cpu_fall,cpu_gt,ready_pin,cpu_waiting,busy,status_word,control_word,interrupt_pin,interrupt_pending,
            controller_ale,controller_mrdc_n,controller_mwtc_n,rq0_drive_low,
            ad_out,ad_oe,a_status_out,bhe_out,status_out,status_oe,monitor,scenario,operation,alignment,
            flag_case,pause_case,phase,response_valid,response_numeric,cancel_seen);
        for(operation=0;operation<3;operation=operation+1)
        for(flag_case=0;flag_case<(operation==0 ? 4 : 3);flag_case=flag_case+1)
        for(alignment=0;alignment<2;alignment=alignment+1)for(pause_case=0;pause_case<2;pause_case=pause_case+1)begin scenario=50+operation;normal_word();end
        operation=0;for(alignment=0;alignment<2;alignment=alignment+1)begin scenario=70;fast_fldcw();end
        pause_case=0;
        for(operation=0;operation<3;operation=operation+1)
        for(alignment=0;alignment<2;alignment=alignment+1)
        for(phase=0;phase<(operation==0 ? 2 : 4);phase=phase+1)begin scenario=60+operation;cancel_word();end
        $display("PASS pin CU word: %0d checks, %0d normal cases, %0d cancellation cases mode %0d extra %0d",checks,normal_cases,cancel_cases,MODE_8088,EXTRA_SERVICE);$finish;
    end
    initial begin #500000000;$fatal(1,"pin CU word watchdog");end
endmodule
