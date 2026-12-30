// SPDX-License-Identifier: GPL-3.0-or-later
// Original project adaptation of pin_control_collision_tb at018a070.
// Full-context cancellation and quiet WAIT; no native abort-edge oracle.
// FNINIT is decoded from real queued bytes, never forced into the RTL.
`timescale 1ns/1ps
module pin_context_control_tb #(parameter bit MODE_8088=0,parameter integer EXTRA_SERVICE=0,parameter bit FNSTENV_ONLY=0,parameter bit RESTORE_ONLY=0);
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
    reg [751:0] frame_a,frame_b,expected_image;
    integer env_flag=0,env_iem=0;
    integer restore_old_kind=0,restore_new_kind=0,restore_iem=0,restore_bad=-1,restore_rejections=0;
    reg restore_expected_pending=0;
    integer phase,full_image,target_offset,lane_bytes,expected_offset;
    integer cycles_before_cancel,cycles_after_cancel,normal_cases=0,cancel_cases=0,retained_acks,held_cycles;
    reg transfer_monitor=0,old_public_ale=0;
    always @(posedge clk)if(monitor && !initialize && dut.cancel)cycles_before_cancel=cycles;
    // Public address/bank scoreboard; the CPU-captured first read word is not
    // a second external transfer. No DUT state or word index supplies expected data.
    always @(posedge clk)begin
        #2;
        if(transfer_monitor && controller_ale && !old_public_ale)begin
            lane_bytes=MODE_8088 ? 1 : (latched_lanes==3 ? 2 : 1);
            check(20'(latched_address-base)==expected_offset,"context external addresses form exact byte prefix");
            expected_offset=expected_offset+lane_bytes;
            check(expected_offset<=(full_image ? 94 : 14),"no read/write beyond context end");
        end
        old_public_ale=controller_ale;
    end
    function automatic [751:0] frame(input integer top,input integer id);
        reg [751:0] value;
        integer limb;
        begin
            value=0;value[15:0]=id==0 ? 16'h0395 : 16'h03aa;
            value[31:16]=16'(top<<11)|(id==0 ? 16'h0200 : 16'h4100);
            value[47:32]=id==0 ? 16'he4e4 : 16'h1b1b;
            value[63:48]=id==0 ? 16'h2345 : 16'habcd;
            value[79:64]=id==0 ? 16'h1345 : 16'hb321;
            value[95:80]=id==0 ? 16'h5678 : 16'hcdef;
            value[111:96]=id==0 ? 16'h4000 : 16'hd000;
            for(limb=0;limb<40;limb=limb+1)value[112+16*limb +:16]=16'h6000^16'(id<<10)^16'(limb*37);
            frame=value;
        end
    endfunction
    task prepare_context;
        begin
            transfer_monitor=0;reset();inspect_valid=0;inspect_response_ready=0;
            frame_a=frame(phase&7,0);frame_b=frame((7-phase)&7,1);
            if(FNSTENV_ONLY)begin
                frame_a[21:16]=env_flag==6 ? 6'h3f : 6'(1<<env_flag);
                frame_a[15:0]=16'h0200|{10'd0,frame_a[21:16]}|(env_iem ? 16'h0080 : 16'h0000);
            end
            base=20'h20000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=frame_a[8*j +:8];
            instruction(16'hdd20);dummy();allow_grant=1;report(0);
            check(control_word==frame_a[15:0] && !busy && !interrupt_pending,"quiet initial context restored");
            saved_ip=instruction_address;saved_dp=operand_address;saved_opcode=instruction_opcode;saved_mask=pointer_defined_mask;
            allow_grant=0;base=alignment ? 20'hfffff : 20'h40000;
            expected_image=direction ? frame_a : frame_b;
            for(j=0;j<96;j=j+1)memory[20'(base+j)]=direction ? 8'ha5 : (j<94 ? frame_b[8*j +:8] : 8'ha5);
        end
    endtask
    task begin_target(input reg wait_only);
        begin
            instruction(full_image ? (direction ? 16'hdd30 : 16'hdd20) : (direction ? 16'hd930 : 16'hd920));
            if(wait_only)fetch(20'h80002,8'h9b);
            else begin
                fetch(20'h80002,8'hdb);fetch(20'h80003,8'he3);
                fetch(20'h80004,8'hd9);fetch(20'h80005,8'he8);
            end
            dummy();cycles=0;written=0;releases=0;last_t4=0;monitor=1;
            expected_offset=direction ? 0 : 2;transfer_monitor=1;
            consume(1); // DB or WAIT, independently observed QS consumption
            if(wait_only)cpu_waiting=1;
            limit=0;while(!grant_pending && limit<200)begin idle();limit=limit+1;end
            check(grant_pending && cycles==0,"context waits for upstream grant");
            check(busy && status_word[15],"quiet context must hold BUSY/B before bus acquisition");
        end
    endtask
    task wait_for_offset(input integer last_byte);
        begin
            allow_grant=1;limit=0;
            while(limit<1000)begin
                idle();
                lane_bytes=MODE_8088 ? 1 : (latched_lanes==3 ? 2 : 1);
                target_offset=int'(20'(latched_address-base));
                if(controller_ale && target_offset<=last_byte && target_offset+lane_bytes>last_byte)begin
                    limit=1001;
                end else limit=limit+1;
            end
            check(limit==1001,"target context byte cycle reached");
        end
    endtask
    task take_response(input reg numeric);
        begin
            limit=0;while(!response_valid && limit<200)begin idle();limit=limit+1;end
            check(response_valid && response_code==0 && response_numeric==numeric,"exact INIT/fresh instruction response");
            response_ready=1;tick();response_ready=0;
        end
    endtask
    task inspect_fresh_one;
        integer limb,guard;
        begin
            for(limb=0;limb<5;limb=limb+1)begin
                inspect_slot=7;inspect_limb=3'(limb);inspect_valid=1;inspect_response_ready=0;guard=0;
                while(!inspect_ready && guard<100)begin tick();guard=guard+1;end
                check(inspect_ready,"fresh payload inspection admitted");tick();inspect_valid=0;guard=0;
                while(!inspect_response_valid && guard<100)begin tick();guard=guard+1;end
                check(inspect_response_valid && !inspect_response_error && inspect_response_data==
                    (limb==3 ? 16'h8000 : limb==4 ? 16'h3fff : 16'd0),"old context cannot overwrite new FLD1 payload");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task cancel_context;
        begin
            prepare_context();begin_target(0);
            if(phase==0)begin end // queued request, grant delayed
            else if(phase==4)begin:announced_cancel
                wait_for_offset(14);idle();idle();limit=0;
                while(limit<30)begin
                    rise();
                    if(status_oe && status_out==(direction ? 6 : 5))begin
                        qs_in=3;fall();qs_in=0;disable announced_cancel;
                    end
                    fall();limit=limit+1;
                end
                check(0,"next context cycle must announce");
            end else if(phase==7)begin
                wait_for_offset(14);other_low=1;idle();other_low=0;limit=0;
                while(!rq1_drive_low && limit<100)begin idle();limit=limit+1;end
                check(rq1_drive_low,"peer grant inside context transfer");idle();idle();
            end else if(phase==6 || phase==8)begin
                wait_for_offset(full_image ? 93 : 13);
                if(phase==6)step_enable=0;
                limit=0;while(!host_owns && limit<100)begin idle();limit=limit+1;end
                check(host_owns,"terminal physical cycle returns ownership");
                if(phase==6)begin
                    check(busy && status_word[15] && !response_valid,"quiet context stays BUSY while final retirement paused");
                    consume(3);check(cancels==0,"paused service retains decoded FNINIT for later admission");step_enable=1;
                end else check(!response_valid && busy && status_word[15] && instruction_address==saved_ip,"FRSTOR stays BUSY while publishing payload after physical return");
            end else begin
                wait_for_offset(phase==1 ? (direction ? 0 : 2) : phase==2 ? 13 : phase==3 ? 14 : (full_image ? 93 : 13));
                ready_pin=0;held_cycles=cycles;repeat(5)idle();
                check(cycles==held_cycles && (!controller_mrdc_n || !controller_mwtc_n),"READY holds announced context cycle without completion");
                check(busy && status_word[15],"WAIT cannot escape quiet context during READY stall");
            end
            if(phase!=4 && phase!=6)consume(3);
            limit=0;while(cancels==0 && limit<100)begin idle();limit=limit+1;end
            check(cancels==1 && control_word==16'h03ff && tag_word==16'hffff && stack_top==0,"FNINIT cancels context once and initializes banks");
            check(instruction_address==saved_ip && operand_address==saved_dp && instruction_opcode==saved_opcode && pointer_defined_mask==saved_mask,"cancelled context never replaces persistent pointers");
            take_response(0);check(tracked_queue_count==2,"following prefetched FLD1 survives context cancellation");
            consume(1);consume(3);take_response(1);idle();
            check(stack_top==7 && tag_word==16'h3fff && instruction_address==20'h80004,"fresh prefetched instruction retires while old transport drains");
            inspect_fresh_one();
            if(phase==7)begin
                repeat(3)begin idle();check(!host_owns && ad_oe==0 && !a_status_oe && !status_oe,"context INIT preserves peer ownership");end
                other_low=1;idle();other_low=0;
            end
            ready_pin=1;allow_grant=1;limit=0;
            while((!host_owns || grant_pending || rq0_drive_low) && limit<300)begin idle();limit=limit+1;end
            check(host_owns && ad_oe==0 && cancels==1,"cancelled context returns bus once");
            cycles_after_cancel=cycles-cycles_before_cancel;
            check(cycles_after_cancel<=1,"only an already announced next cycle may follow cancel");
            if(phase==0)check(cycles==0,"cancel before grant creates no physical cycle");
            retained_acks=acks;repeat(30)begin idle();check(!response_valid && acks==retained_acks,"no stale context completion or ack after new instruction");end
            check(releases==1,"one upstream exchange per cancelled context");
            if(direction)for(j=0;j<96;j=j+1)
                check(memory[20'(base+j)]===(j<written ? expected_image[8*j +:8] : 8'ha5),"cancelled context writes exact committed prefix only");
            else check(written==0,"cancelled FRSTOR cannot write external memory");
            check(instruction_address==20'h80004 && operand_address==saved_dp && control_word==16'h03ff && tag_word==16'h3fff,"late context drain preserves new architectural state");
            inspect_fresh_one();transfer_monitor=0;monitor=0;cancel_cases=cancel_cases+1;
        end
    endtask
    task quiet_wait;
        begin
            prepare_context();begin_target(1);
            check(waits==1 && cancels==0,"CPU WAIT is observed without cancelling context");
            wait_for_offset(direction ? 0 : 2);ready_pin=0;repeat(3)begin idle();check(busy && status_word[15] && !response_valid,"quiet WAIT holds throughout stalled context cycle");end
            ready_pin=1;wait_for_offset(full_image ? 93 : 13);step_enable=0;
            limit=0;while(!host_owns && limit<100)begin idle();limit=limit+1;end
            repeat(4)begin idle();check(host_owns && busy && status_word[15] && !response_valid,"physical return alone cannot release context WAIT");end
            if(FNSTENV_ONLY)check(control_word==frame_a[15:0] && status_word[14:0]==frame_a[30:16] && tag_word==frame_a[47:32],"FNSTENV final physical T4 does not mask before logical retirement");
            if(FNSTENV_ONLY)begin
                step_enable=1;limit=0;while(!response_valid && limit<200)begin idle();limit=limit+1;end
                check(response_valid && response_code==0 && !response_numeric,"masked-flag FNSTENV completes");
                repeat(6)begin idle();check(response_valid && !busy && !status_word[15] && control_word==(frame_a[15:0]|16'h003f),"held diagnostic response cannot prolong completed FNSTENV WAIT");end
            end
            step_enable=1;report(0);idle();check(!busy && !status_word[15] && !interrupt_pending && !interrupt_pin,"quiet WAIT releases on completed instruction");
            if(direction)begin
                for(j=0;j<(full_image ? 94 : 14);j=j+1)check(memory[20'(base+j)]===frame_a[8*j +:8],"saved frame uses pre-command status, independent of BUSY overlay");
                check(control_word==(full_image ? 16'h03ff : (frame_a[15:0]|16'h003f)),"post-save effect follows final retirement");
            end else check(control_word==frame_b[15:0] && tag_word==frame_b[47:32] && stack_top==frame_b[29:27],"quiet restore publishes complete new metadata");
            check(cancels==0 && waits==1 && releases==1,"normal context WAIT completes single exchange");
            cpu_waiting=0;transfer_monitor=0;monitor=0;normal_cases=normal_cases+1;
        end
    endtask
    task inspect_saved_payload;
        integer index,guard;
        begin
            for(index=0;index<40;index=index+1)begin
                inspect_slot=3'(frame_a[29:27]+3'(index/5));inspect_limb=3'(index%5);
                inspect_valid=1;inspect_response_ready=0;guard=0;
                while(!inspect_ready && guard<100)begin tick();guard=guard+1;end
                check(inspect_ready,"FNSTENV retained payload inspection ready");tick();inspect_valid=0;guard=0;
                while(!inspect_response_valid && guard<100)begin tick();guard=guard+1;end
                check(inspect_response_valid && !inspect_response_error && inspect_response_data==frame_a[112+16*index +:16],"FNSTENV preserves all physical payload including empty tags");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task inspect_restore_payload(input [751:0] expected_frame);
        integer index,guard;
        begin
            for(index=0;index<40;index=index+1)begin
                inspect_slot=3'(expected_frame[29:27]+3'(index/5));inspect_limb=3'(index%5);
                inspect_valid=1;inspect_response_ready=0;guard=0;
                while(!inspect_ready && guard<100)begin tick();guard=guard+1;end
                check(inspect_ready,"restored payload inspection ready");tick();inspect_valid=0;guard=0;
                while(!inspect_response_valid && guard<100)begin tick();guard=guard+1;end
                check(inspect_response_valid && !inspect_response_error && inspect_response_data==expected_frame[112+16*index +:16],"FLDENV retains old physical payload, FRSTOR uses new logical TOP without conversion");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task verify_old_restore_metadata;
        begin
            check(control_word==frame_a[15:0] && status_word[14:0]==frame_a[30:16] && tag_word==frame_a[47:32] &&
                instruction_address==saved_ip && operand_address==saved_dp && instruction_opcode==saved_opcode && pointer_defined_mask==saved_mask,
                "restore retains complete previous metadata/IR until paired publication");
        end
    endtask
    task prepare_restore_context;
        begin
            transfer_monitor=0;reset();inspect_valid=0;inspect_response_ready=0;
            frame_a=frame(restore_new_kind,0);frame_b=frame(7-restore_new_kind,1);
            frame_a[15:0]=restore_old_kind==0 ? 16'h03ff : restore_old_kind==1 ? 16'h03fe : 16'h037e;
            frame_a[21:16]=1;base=20'h20000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=frame_a[8*j +:8];
            instruction(16'hdd20);dummy();allow_grant=1;report(0);
            if(restore_old_kind!=0)frame_a[31:16]=frame_a[31:16]|16'h8080;
            check(interrupt_pending==(restore_old_kind!=0) && control_word==frame_a[15:0],"old pending/quiet state established independently");
            saved_ip=instruction_address;saved_dp=operand_address;saved_opcode=instruction_opcode;saved_mask=pointer_defined_mask;
            frame_b[21:16]=restore_new_kind==0 ? 6'd0 : restore_new_kind==1 ? 6'd21 : 6'd42;
            frame_b[15:0]=16'h0200|16'(restore_new_kind==0 ? 63 : 21)|(restore_iem ? 16'h0080 : 16'h0000);
            if(restore_new_kind==3)frame_b[31:16]=frame_b[31:16]|16'h8080;
            restore_expected_pending=restore_new_kind>=2;
            if(restore_bad>=0)begin
                if(restore_bad<4)begin
                    frame_b[21:16]=1;
                    frame_b[31:16]=frame_b[31:16]|(restore_bad==0 ? 16'h8000 : restore_bad==1 ? 16'h0080 : restore_bad==2 ? 16'h8080 : 16'h0040);
                end else if(restore_bad==4)frame_b[75]=1;else frame_b[91+restore_bad]=1;
            end
            allow_grant=0;base=alignment ? 20'hfffff : 20'h40000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=frame_b[8*j +:8];
        end
    endtask
    task begin_restore_target;
        begin
            instruction(full_image ? 16'hdd20 : 16'hd920);fetch(20'h80002,8'h9b);dummy();
            // The CPU-captured first word must not be fetched again.
            memory[base]=8'h5a;memory[20'(base+1)]=8'ha5;
            cycles=0;written=0;releases=0;last_t4=0;monitor=1;expected_offset=2;transfer_monitor=1;
            consume(1);cpu_waiting=1;limit=0;
            while(!grant_pending && limit<200)begin idle();limit=limit+1;end
            check(grant_pending && cycles==0 && busy && status_word[15],"restore waits for bus grant with BUSY asserted");
            verify_old_restore_metadata();
        end
    endtask
    task restore_wait;
        begin
            prepare_restore_context();begin_restore_target();wait_for_offset(2);ready_pin=0;
            held_cycles=cycles;
            repeat(3)begin idle();verify_old_restore_metadata();check(!response_valid && cycles==held_cycles && !controller_mrdc_n,"READY-stalled restore keeps announced read active without another cycle");end
            ready_pin=1;wait_for_offset(full_image ? 93 : 13);step_enable=0;limit=0;
            while(!host_owns && limit<100)begin idle();limit=limit+1;end
            repeat(4)begin idle();check(host_owns && busy && !response_valid,"physical completion alone cannot retire restore");verify_old_restore_metadata();end
            step_enable=1;limit=0;
            while(dut.tracked.core.core.control.byte_backend.transfer.engine.state!=8 && limit<1000)begin tick();limit=limit+1;end
            check(limit<1000,"pin restore reaches publication after final RAM response");step_enable=0;
            repeat(4)begin tick();verify_old_restore_metadata();check(!response_valid,"paused final publisher cannot report restore");end
            step_enable=1;limit=0;while(!response_valid && limit<300)begin idle();limit=limit+1;end
            check(response_valid && response_code==0 && !response_numeric,"restore completes once after publication");
            frame_b[31:16]=(frame_b[31:16]&16'h7f7f)|(restore_expected_pending ? 16'h8080 : 16'h0000);
            repeat(6)begin idle();check(response_valid && busy==restore_expected_pending && interrupt_pending==restore_expected_pending &&
                control_word==frame_b[15:0] && status_word==frame_b[31:16] && tag_word==frame_b[47:32],"held restore reply retains new state without old IR or extra BUSY");end
            check(interrupt_pin==restore_expected_pending,"restored pending WAIT selects INT independently of IEM");
            report(0);check(written==0 && waits==1 && cancels==0 && releases==1,"one restore exchange and no external writes");
            check(instruction_address=={frame_b[79:76],frame_b[63:48]} && operand_address=={frame_b[111:108],frame_b[95:80]} &&
                instruction_opcode==frame_b[74:64] && pointer_defined_mask==7,"restored pointer/opcode publication uses incoming image");
            cpu_waiting=0;idle();idle();check(interrupt_pin==(restore_expected_pending && !restore_iem),"incoming IEM controls INT after restored WAIT exits");
            transfer_monitor=0;monitor=0;inspect_restore_payload(full_image ? frame_b : frame_a);normal_cases=normal_cases+1;
        end
    endtask
    task rejected_restore;
        begin
            prepare_restore_context();begin_restore_target();wait_for_offset(13);ready_pin=0;
            held_cycles=cycles;
            repeat(3)begin idle();verify_old_restore_metadata();check(!response_valid && cycles==held_cycles && !controller_mrdc_n,"complete READY-qualified header required even for unsupported state");end
            ready_pin=1;limit=0;while(!response_valid && limit<300)begin idle();limit=limit+1;end
            check(response_valid && response_code==1 && !response_numeric && !memory_faulted,"unsupported restore rejects without backend fault");
            repeat(6)begin idle();verify_old_restore_metadata();check(response_valid && busy && interrupt_pending,"rejected restore retains old IR and diagnostic response");end
            response_ready=1;tick();response_ready=0;limit=0;
            while((!host_owns || grant_pending || rq0_drive_low) && limit<300)begin idle();limit=limit+1;end
            check(host_owns && written==0 && releases==1 && expected_offset==14,"rejected FRSTOR consumes header only and returns bus once");
            cpu_waiting=0;idle();idle();check(!interrupt_pin && interrupt_pending,"old IEM still governs rejected restore");
            transfer_monitor=0;monitor=0;inspect_restore_payload(frame_a);restore_rejections=restore_rejections+1;
        end
    endtask
    initial begin
        $dumpfile("waves.vcd");
        $dumpvars(0,clk,initialize,cpu_rise,cpu_fall,cpu_gt,other_low,qs_in,ready_pin,cpu_waiting,busy,status_word,
            controller_ale,controller_mrdc_n,controller_mwtc_n,rq0_drive_low,rq1_drive_low,
            ad_out,ad_oe,a_status_out,a_status_oe,bhe_out,bhe_oe,status_out,status_oe,
            monitor,scenario,direction,alignment,cancel_seen,response_valid,response_numeric);
        if(RESTORE_ONLY)begin
            $dumpvars(0,control_word,interrupt_pin,interrupt_pending,full_image,restore_old_kind,restore_new_kind,restore_iem,restore_bad);
            direction=0;restore_bad=-1;
            for(restore_old_kind=0;restore_old_kind<3;restore_old_kind=restore_old_kind+1)
            for(restore_new_kind=0;restore_new_kind<4;restore_new_kind=restore_new_kind+1)
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(full_image=0;full_image<2;full_image=full_image+1)
            for(alignment=0;alignment<2;alignment=alignment+1)begin scenario=50;restore_wait();end
            restore_old_kind=1;restore_new_kind=0;
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(full_image=0;full_image<2;full_image=full_image+1)
            for(alignment=0;alignment<2;alignment=alignment+1)
            for(restore_bad=0;restore_bad<17;restore_bad=restore_bad+1)begin scenario=51;rejected_restore();end
            $display("PASS pin restore: %0d checks, %0d admitted, %0d bounded rejections mode %0d extra %0d",checks,normal_cases,restore_rejections,MODE_8088,EXTRA_SERVICE);$finish;
        end
        if(FNSTENV_ONLY)begin
            full_image=0;direction=1;
            for(env_flag=0;env_flag<7;env_flag=env_flag+1)
            for(env_iem=0;env_iem<2;env_iem=env_iem+1)
            for(alignment=0;alignment<2;alignment=alignment+1)begin
                phase=env_flag;scenario=45;quiet_wait();inspect_saved_payload();
            end
            env_flag=0;
            for(env_iem=0;env_iem<2;env_iem=env_iem+1)
            for(alignment=0;alignment<2;alignment=alignment+1)
            for(phase=0;phase<7;phase=phase+1)if(phase!=3 && phase!=4)begin scenario=20+phase;cancel_context();end
            $display("PASS pin FNSTENV: %0d checks, %0d normal cases, %0d cancellation cases mode %0d extra %0d",checks,normal_cases,cancel_cases,MODE_8088,EXTRA_SERVICE);$finish;
        end
        full_image=1;
        for(direction=0;direction<2;direction=direction+1)for(alignment=0;alignment<2;alignment=alignment+1)
        for(phase=0;phase<9;phase=phase+1)if(phase!=8 || !direction)begin scenario=20+phase;cancel_context();end
        phase=0;
        for(full_image=0;full_image<2;full_image=full_image+1)
        for(direction=0;direction<2;direction=direction+1)for(alignment=0;alignment<2;alignment=alignment+1)begin scenario=40+full_image;quiet_wait();end
        $display("PASS pin context control: %0d checks, %0d cancellation cases, %0d quiet WAIT cases mode %0d extra %0d",checks,cancel_cases,normal_cases,MODE_8088,EXTRA_SERVICE);$finish;
    end
    initial begin #500000000;$fatal(1,"pin context control watchdog");end
endmodule
