// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pin_nan_c2_tb #(parameter bit MODE_8088=1'b0,
    parameter integer PHASE_COUNT=1,parameter integer START_PHASE=0,
    parameter [63:0] HIGH_PATTERN=64'h3,parameter [63:0] LOW_PATTERN=64'h5,
    parameter bit FREE_RUNNING_CLOCK=1'b0,parameter bit READY_STRESS=1'b0,
    parameter [31:0] READY_SEED=32'h8087c047,parameter bit NUMERIC_SPECIAL_ONLY=1'b0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,cpu_rise=0,cpu_fall=0,pointer_power_initialize=1,cpu_waiting=0,response_ready=0;
    reg [15:0] cpu_ad=0;
    reg [3:0] cpu_a=0;
    reg cpu_bhe=1,cpu_drive=0,cpu_data=0,cpu_gt=0;
    reg [2:0] cpu_status=7;
    reg [1:0] qs_in=0;
    wire [15:0] ad_in,ad_out,ad_oe;
    wire [3:0] a_status_out,a_status_in;
    wire a_status_oe,bhe_out,bhe_oe,bhe_in,status_oe,rq0_drive_low,rq1_drive_low;
    wire [2:0] status_out,status_in;
    wire controller_ale,controller_den,controller_dt_r,controller_mrdc_n,controller_mwtc_n;
    reg ready_control=1,pause_final=0,normal_return=1,pause_header=0,poison_header=0;
    reg [31:0] ready_lfsr=READY_SEED;
    integer free_ratio_index=START_PHASE,free_phase_remaining=0;
    wire ready_pattern=free_ratio_index%7==6 || ready_lfsr[0] || ready_lfsr[3];
    // CPU dummy reads keep their original non-waited model. During our bus
    // ownership, vary READY even between its sample rise and terminal fall.
    // One forced-ready CPU rise every seven clocks bounds generated waits.
    wire ready_pin=ready_control && (!READY_STRESS || !status_oe || ready_pattern);
    reg checking_frstor=0,header_end_seen=0,validation_seen=0,rejection_seen=0,logical_admission_seen=0;
    reg header_capture_preceded=0;
    reg pause_on_reject=0;
    reg rejection_pause_before_return=0;
    reg [34:0] saved_arch;
    reg [120:0] saved_context_state;
    wire rq0_n=!(cpu_gt || rq0_drive_low),rq1_n=!rq1_drive_low;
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
    reg inspect_valid=0,inspect_response_ready=1;
    reg [2:0] inspect_slot=0,inspect_limb=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    wire [15:0] inspect_response_data;
    reg [7:0] memory[0:1048575];
    reg [19:0] latched_address=0,base=0;
    reg [1:0] latched_lanes=1;
    reg [15:0] cpu_read_word=0;
    wire [15:0] mem_word=MODE_8088 ? {8'd0,memory[latched_address]} : latched_lanes==3 ?
        {memory[20'(latched_address+1)],memory[latched_address]} : latched_lanes==2 ? {memory[latched_address],8'd0} : {8'd0,memory[latched_address]};
    wire [15:0] read_drive=cpu_data ? cpu_read_word : !controller_mrdc_n ? mem_word : 16'd0;
    assign ad_in=cpu_drive ? cpu_ad : (ad_out & ad_oe) | (read_drive & ~ad_oe);
    assign a_status_in=a_status_oe ? a_status_out : cpu_a;
    assign bhe_in=bhe_oe ? bhe_out : cpu_bhe;
    assign status_in=status_oe ? status_out : cpu_status;
    reg old_ale=0,old_write=1,old_read=1,old_rq=0,host_owns=1,grant_pending=0,old_busy=0,old_irq=0,last_rise=0;
    integer falls=0,last_t4_start=0,last_release_fall=0;
    integer last_t4_cycle_number=0;
    integer checks=0,commands=0,cycles=0,requests=0,limit=0,i,j,k,size=0,expected_cycles;
    reg [15:0] code,store_code,word_value;
    reg [79:0] number;
    reg [751:0] image;
    reg [79:0] payload;
    reg [4095:0] path;
    reg [751:0] vectors[0:31];
    palim8087_pin_slice #(.CPU_8088(MODE_8088)) dut(.*);
    function integer bus_cycles(input integer bytes);bus_cycles=bytes==0 ? 0 : MODE_8088 ? bytes : bytes/2+int'(base[0]);endfunction
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"command %0d mode %0d cycles %0d: %s",commands,MODE_8088,cycles,why);end endtask
    always @(posedge clk)if(!initialize)begin
        header_capture_preceded=header_end_seen;
        if(cpu_fall)falls=falls+1;
        if(busy!=old_busy || interrupt_pin!=old_irq)check(last_rise,"BUSY/INT update only on CPU rise");
        old_busy<=busy;old_irq<=interrupt_pin;last_rise<=cpu_rise;
        check(!(cpu_drive && ad_oe!=0),"no CPU/coprocessor AD contention");
        check(!pin_faulted && !tracking_faulted && !memory_faulted,"pin/queue/word contracts remain synchronized");
        if(controller_ale && !old_ale)begin
            latched_address={a_status_out,ad_out};latched_lanes=MODE_8088 ? 2'b01 : {!bhe_out,!ad_out[0]};cycles=cycles+1;
            check(!host_owns,"no address drive until CPU grant");
            if(checking_frstor && 20'(latched_address-base)>=14)
                check(validation_seen || logical_admission_seen,"payload cycle requires a previously validated complete header");
        end
        if(!old_write && controller_mwtc_n)begin
            if(latched_lanes[0])memory[latched_address]=ad_out[7:0];
            if(latched_lanes[1])memory[latched_lanes[0] ? 20'(latched_address+1) : latched_address]=ad_out[15:8];
        end
        if((!old_write && controller_mwtc_n) || (!old_read && controller_mrdc_n))begin last_t4_start=falls;last_t4_cycle_number=cycles;end
        if(checking_frstor && !old_read && controller_mrdc_n && cycles==bus_cycles(12))header_end_seen=1;
        if(checking_frstor && dut.front_header_validated)begin
            check(header_end_seen,"validation waits for physical capture of final header word");
            check(dut.tracked.core.preview_environment===image[111:0],"validation uses acknowledged prefix and captured final word");
            validation_seen=1;
        end
        if(dut.front_header_rejected)begin
            check(checking_frstor,"only a full-context read can signal checked rejection");
            check(header_end_seen,"rejection waits for physical capture of complete header");
            check(header_capture_preceded,"complete captured header must pass a registered check before rejection is exposed");
            check(dut.tracked.core.preview_environment===image[111:0],"rejection checks captured full image");
            check(!dut.front_header_validated,"supported header cannot signal rejection");
            rejection_seen=1;
        end
        if(checking_frstor && dut.rejected_last_cycle)
            check(rejection_seen && header_end_seen && cpu_fall,"rejected lease terminates only at checked final T4 end");
        if(checking_frstor && dut.front_valid && dut.front_ready && 20'(dut.front_address-base)>=12 && 20'(dut.front_address-base)<14)
            check(header_end_seen && falls>=last_t4_start+1,"header byte acknowledgement waits for T4 end");
        if(checking_frstor && dut.tracked.core.core.control.unused_header_valid &&
            dut.tracked.core.core.control.header_supported && step_enable)logical_admission_seen=1;
        if(rq0_drive_low && !old_rq)begin
            if(host_owns)begin grant_pending=1;requests=requests+1;end
            else begin
                last_release_fall=falls;
                if(normal_return)check(falls==last_t4_start+2,"RQ/GT release one clock after final T4 end");host_owns=1;
            end
        end
        old_ale<=controller_ale;old_write<=controller_mwtc_n;old_read<=controller_mrdc_n;old_rq<=rq0_drive_low;
    end
    task tick;
        begin
            @(posedge clk);#1;
            if(pause_on_reject && dut.front_header_rejected)begin
                // Check the first observed registered verdict here, before
                // the enclosing CPU-cycle task finishes its remaining phases.
                // At shorter service ratios that task may include the return.
                check(header_end_seen && !dut.front_header_validated && !rq0_drive_low && !host_owns,
                    "first registered complete-header rejection is observed before physical return");
                rejection_pause_before_return=1;
                step_enable=0;pause_on_reject=0;
            end
        end
    endtask
    integer ratio_index=START_PHASE;
    reg free_next_rise=1;
    always @(negedge clk)begin
        if(initialize)ready_lfsr=READY_SEED;
        else ready_lfsr={ready_lfsr[30:0],ready_lfsr[31]^ready_lfsr[21]^ready_lfsr[1]^ready_lfsr[0]};
    end
    always @(negedge clk)if(FREE_RUNNING_CLOCK)begin
        cpu_rise=0;cpu_fall=0;
        if(initialize)begin free_ratio_index=START_PHASE;free_phase_remaining=0;free_next_rise=1;end
        else if(free_phase_remaining!=0)free_phase_remaining=free_phase_remaining-1;
        else if(free_next_rise)begin
            cpu_rise=1;free_next_rise=0;free_phase_remaining=int'(HIGH_PATTERN[8*(free_ratio_index%PHASE_COUNT)+:8])-1;
        end else begin
            cpu_fall=1;free_next_rise=1;free_phase_remaining=int'(LOW_PATTERN[8*(free_ratio_index%PHASE_COUNT)+:8])-1;
            free_ratio_index=free_ratio_index+1;
        end
    end
    task rise;
        begin
            if(FREE_RUNNING_CLOCK)begin tick();while(!cpu_rise)tick();end
            else begin cpu_rise=1;tick();cpu_rise=0;repeat(int'(HIGH_PATTERN[8*(ratio_index%PHASE_COUNT)+:8])-1)tick();end
        end
    endtask
    task fall;
        begin
            if(FREE_RUNNING_CLOCK)begin tick();while(!cpu_fall)tick();end
            else begin cpu_fall=1;tick();cpu_fall=0;repeat(int'(LOW_PATTERN[8*(ratio_index%PHASE_COUNT)+:8])-1)tick();ratio_index=ratio_index+1;end
        end
    endtask
    task clock_cycle;begin rise();fall();end endtask
    task idle_cycle;
        begin
            cpu_drive=0;cpu_data=0;cpu_status=7;qs_in=0;
            if(grant_pending && !rq0_drive_low)begin
                cpu_gt=1;clock_cycle();cpu_gt=0;grant_pending=0;host_owns=0;
            end else clock_cycle();
        end
    endtask
    task cpu_read(input [2:0] kind,input [19:0] addr,input reg pair,input [15:0] data);
        begin
            check(host_owns && ad_oe==0,"CPU starts only while owned");
            cpu_status=kind;cpu_drive=0;cpu_data=0;rise();fall();
            cpu_ad=addr[15:0];cpu_a=addr[19:16];cpu_bhe=MODE_8088 ? 1'b1 : !(pair || addr[0]);cpu_drive=1;
            rise();fall();cpu_drive=0;cpu_data=1;cpu_read_word=data;
            rise();fall();rise();cpu_status=7;fall();cpu_data=0;
        end
    endtask
    task byte_code(input [19:0] addr,input [7:0] value,input [1:0] marker);
        begin
            cpu_read(4,addr,0,!MODE_8088 && addr[0] ? {value,8'd0} : {8'd0,value});
            qs_in=marker;rise();fall();qs_in=0;
        end
    endtask
    task observed_command(input [15:0] instruction);
        begin
            checking_frstor=instruction==16'hdd20;header_end_seen=0;validation_seen=0;rejection_seen=0;logical_admission_seen=0;rejection_pause_before_return=0;
            commands=commands+1;
            byte_code(20'h80000,instruction[15:8],1);byte_code(20'h80001,instruction[7:0],3);
            if(instruction[7:6]!=3)begin
                word_value={memory[20'(base+1)],memory[base]};
                if(MODE_8088 || base[0])begin
                    cpu_read(5,base,0,MODE_8088 ? {8'd0,word_value[7:0]} : {word_value[7:0],8'd0});
                    cpu_read(5,base+20'd1,0,{8'd0,word_value[15:8]});
                end else cpu_read(5,base,1,word_value);
            end
        end
    endtask
    task finish_expected(input [1:0] expected_code,input reg numeric);
        begin
            if(pause_header)begin
                saved_arch={stack_top,tag_word,control_word};limit=0;
                while(cycles<bus_cycles(12) && limit<3000)begin idle_cycle();limit=limit+1;end
                step_enable=0;repeat(12)idle_cycle();
                check(cycles==bus_cycles(12) && !validation_seen && !response_valid,"pause blocks early validation and first payload");
                check({stack_top,tag_word,control_word}===saved_arch,"paused header cannot restore architectural state");
                step_enable=1;pause_header=0;
            end
            if(poison_header)begin
                limit=0;while(!header_end_seen && limit<3000)begin idle_cycle();limit=limit+1;end
                check(header_end_seen,"last header word physically captured");
                memory[20'(base+12)]=8'hff;memory[20'(base+13)]=8'h0f;poison_header=0;
            end
            if(pause_final)begin
                saved_arch={stack_top,tag_word,control_word};limit=0;while(cycles<expected_cycles && limit<3000)begin idle_cycle();limit=limit+1;end
                check(cycles==expected_cycles,"last physical word launched before pause");
                step_enable=0;repeat(24)idle_cycle();
                check(host_owns && !rq0_drive_low && ad_oe==0,"physical bus returned while sequencer paused");
                check(!response_valid && {stack_top,tag_word,control_word}===saved_arch,"store retirement/pop/post-save still held by sequencer pause");
                step_enable=1;pause_final=0;
            end
            limit=0;while(!response_valid && limit<3000)begin idle_cycle();limit=limit+1;end
            check(response_valid && response_code==expected_code && response_numeric==numeric,"pin-level instruction completion");
            check(cycles==expected_cycles,"documented packing per admitted segment/8088 cycle count");
            response_ready=1;tick();response_ready=0;
            limit=0;while((!host_owns || grant_pending || rq0_drive_low) && limit<200)begin idle_cycle();limit=limit+1;end
            idle_cycle();idle_cycle();check(host_owns && ad_oe==0,"bus returned after completed transfer");
        end
    endtask
    task finish(input reg numeric);begin finish_expected(0,numeric);end endtask
    task init_command;
        begin cycles=0;expected_cycles=0;observed_command(16'hdbe3);finish(0);end
    endtask
    task operand_command(input [15:0] instruction,input [79:0] value,input integer length,input reg writing);
        begin
            for(j=0;j<length;j=j+1)memory[20'(base+j)]=value[8*j +: 8] ^ (writing ? 8'hff : 8'd0);
            cycles=0;expected_cycles=bus_cycles(writing ? length : length-2);
            observed_command(instruction);finish(instruction!=16'hd928 && instruction!=16'hd938);
            if(writing)for(j=0;j<length;j=j+1)check(memory[20'(base+j)]===value[8*j +: 8],"physical writeback bytes");
        end
    endtask
    reg [319:0] special_vectors[0:16383];
    reg [79:0] special_a,special_source,special_expected;
    reg [15:0] special_opcode,special_cw,special_old_tags;
    reg [1:0] special_tag,special_code;
    reg [5:0] special_flags;
    reg [3:0] special_cc,special_cc_mask;
    reg special_empty,special_pop,special_monitor=0;
    integer special_count,special_index,special_length,special_part;
    wire special_physical_done=expected_cycles==0 || (last_t4_cycle_number==expected_cycles && falls>=last_t4_start+1);
    always @(posedge clk)if(special_monitor && !initialize)begin
        if(!special_physical_done)begin
            check(!response_valid,"numeric result cannot precede final physical T4 end");
            check(stack_top==7 && tag_word==special_old_tags && status_word[5:0]==0 && !interrupt_pending,
                "numeric flags/tags/IRQ cannot precede final physical T4 end");
        end
    end
    task inspect_special_result;
        begin
            for(special_part=0;special_part<5;special_part=special_part+1)begin
                inspect_slot=stack_top;inspect_limb=3'(special_part);inspect_response_ready=0;inspect_valid=1;#1;limit=0;
                while(!inspect_ready && limit<100)begin tick();limit=limit+1;end
                check(inspect_ready,"physical numeric inspection admitted");tick();inspect_valid=0;
                limit=0;while(!inspect_response_valid && limit<100)begin tick();limit=limit+1;end
                check(inspect_response_valid && !inspect_response_error && inspect_response_data===special_expected[16*special_part+:16],
                    $sformatf("physical numeric payload limb%0d got%04x expected%04x",special_part,inspect_response_data,special_expected[16*special_part+:16]));
                inspect_response_ready=1;tick();
            end
        end
    endtask
    task numeric_special_cases;
        begin
            if(!$value$plusargs("special=%s",path) || !$value$plusargs("count=%d",special_count))$fatal(1,"special fixtures missing");
            if(special_count<1 || special_count>16384)$fatal(1,"special count");
            $readmemh(path,special_vectors,0,special_count-1);
            for(special_index=0;special_index<special_count;special_index=special_index+1)begin
                {special_a,special_opcode,special_source,special_cw,special_empty,special_expected,special_tag,special_code,
                    special_flags,special_pop,special_cc,special_cc_mask}=special_vectors[special_index][291:0];
                check(!special_empty && !special_pop,"physical special fixture is nonempty arithmetic without pop");
                // The model supplies actual CPU bus addresses; use BX+SI
                // without displacement so each ESC remains two observed bytes.
                special_opcode={special_opcode[15:8],2'b00,special_opcode[5:3],3'b000};
                special_length=special_opcode[15:8]==8'hdc ? 8 : special_opcode[15:8]==8'hde ? 2 : 4;
                init_command();base=20'h20000;operand_command(16'hdb28,special_a,10,0);
                base=20'h30001;operand_command(16'hd928,{64'd0,special_cw},2,0);
                base=special_index[0] ? 20'hfffff : 20'h40000;
                for(special_part=0;special_part<special_length;special_part=special_part+1)memory[20'(base+special_part)]=special_source[8*special_part+:8];
                cycles=0;expected_cycles=bus_cycles(special_length-2);last_t4_cycle_number=0;special_old_tags=tag_word;special_monitor=1;
                observed_command(special_opcode);
                // Challenge first-word reuse after the actual CPU capture.
                memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
                finish_expected(special_code,1);special_monitor=0;
                check(response_exceptions===special_flags && status_word[5:0]===special_flags && interrupt_pending===(special_code==2),
                    "physical numeric source-D and before/after exception report");
                check(stack_top==7 && tag_word===(16'h3fff|{special_tag,14'd0}),"physical numeric destination tag/TOP");
                check(instruction_address==20'h80000 && operand_address==base && instruction_opcode==special_opcode[10:0] && pointer_defined_mask==7,
                    "physical numeric instruction and actual CPU operand pointers");
                inspect_special_result();
            end
        end
    endtask
    localparam PAIR_CAPACITY=1024;
    reg [868:0] empty_vectors[0:PAIR_CAPACITY-1];
    reg [15:0] pair_opcode,pair_mask;reg [79:0] pair_result;reg [3:0] pair_reads,pair_cc,pair_cm;integer pair_count;
    reg [1:0] empty_code;reg [5:0] empty_flags;reg empty_write;
    reg [15:0] empty_tags,empty_sw;reg [2:0] empty_top;
    reg [79:0] empty_expected;
    integer empty_case,empty_slot,empty_limb,empty_logical;
    initial begin
        if(!$value$plusargs("empty=%s",path) || !$value$plusargs("count=%d",pair_count))$fatal(1,"empty fixtures missing");
        if(pair_count<1 || pair_count>PAIR_CAPACITY)$fatal(1,"invalid pin fixture count");
        $readmemh(path,empty_vectors,0,pair_count-1);
        tick();initialize=0;pointer_power_initialize=0;clock_cycle();
        for(empty_case=0;empty_case<pair_count;empty_case=empty_case+1)begin
            init_command();
            {image,pair_opcode,pair_result,empty_code,empty_flags,empty_write,pair_reads,pair_cc,pair_cm}=empty_vectors[empty_case];
            base=empty_case[0] ? 20'hfffff : 20'h50000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j+:8];
            cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);observed_command(16'hdd20);
            memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
            finish(0);
            check(control_word===image[15:0] && tag_word===image[47:32],"CPU captured CW and complete context");
            empty_top=image[29:27];empty_tags=image[47:32];
            if(empty_write)empty_tags[2*empty_top+:2]=2;
            empty_sw=image[31:16]|{10'd0,empty_flags}|(empty_code==2 ? 16'h8080 : 16'd0);
            pair_mask={1'b0,pair_cm[3],3'b0,pair_cm[2:0],8'd0};
            empty_sw=(empty_sw&~pair_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&pair_mask);
            cycles=0;expected_cycles=0;observed_command(pair_opcode);finish_expected(empty_code,1);
            check(response_exceptions===empty_flags && status_word===empty_sw,"pin NaN/C2 flags/status");
            check((status_defined_mask&16'h4700)===pair_mask,"pin original CC qualification");
            check(stack_top===empty_top && tag_word===empty_tags && control_word===image[15:0],"pin FSCALE EMPTY CW/TOP/tags");
            check(instruction_address==20'h80000 && instruction_opcode==pair_opcode[10:0] && operand_address==20'h23456,"register instruction IP and retained DP");
            check(interrupt_pending===(empty_code==2) && interrupt_pin===(empty_code==2 && !control_word[7]),"pending and IEM pin routing");
            for(empty_slot=0;empty_slot<8;empty_slot=empty_slot+1)begin
                empty_logical=(empty_slot+8-empty_top)%8;
                empty_expected=image[112+80*empty_logical+:80];
                if(empty_write && empty_slot==empty_top)empty_expected=pair_result;
                for(empty_limb=0;empty_limb<5;empty_limb=empty_limb+1)begin
                    inspect_slot=3'(empty_slot);inspect_limb=3'(empty_limb);inspect_response_ready=0;inspect_valid=1;#1;limit=0;
                    while(!inspect_ready && limit<100)begin tick();limit=limit+1;end
                    check(inspect_ready,"physical empty inspection admitted");tick();inspect_valid=0;
                    limit=0;while(!inspect_response_valid && limit<100)begin tick();limit=limit+1;end
                    check(inspect_response_valid && !inspect_response_error && inspect_response_data===empty_expected[16*empty_limb+:16],"all physical register payloads preserved or indefinite ST0");
                    inspect_response_ready=1;tick();
                end
            end
        end
        $display("PASS pin NaN C2: %0d checks, %0d scenarios, %0d commands mode %0d",checks,pair_count,commands,MODE_8088);$finish;
    end
endmodule
