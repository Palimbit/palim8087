// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pin_slice_tb #(parameter bit MODE_8088=1'b0,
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
    initial begin
        if(PHASE_COUNT<1 || PHASE_COUNT>8 || START_PHASE<0 || START_PHASE>=PHASE_COUNT)$fatal(1,"invalid clock profile");
        for(i=0;i<PHASE_COUNT;i=i+1)if(HIGH_PATTERN[8*i+:8]==0 || LOW_PATTERN[8*i+:8]==0)$fatal(1,"zero phase length");
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors required");$readmemh(path,vectors);
        tick();initialize=0;pointer_power_initialize=0;clock_cycle();
        if(NUMERIC_SPECIAL_ONLY)begin
            numeric_special_cases();
            $display("PASS pin numeric special: %0d checks, %0d scenarios, %0d commands mode %0d",checks,special_count,commands,MODE_8088);$finish;
        end
        for(i=0;i<2;i=i+1)for(k=0;k<7;k=k+1)begin
            init_command();base=i ? 20'hfffff : 20'h10000;
            case(k)
                0:begin code=16'hdf00;store_code=16'hdf18;number=7;size=2;end
                1:begin code=16'hdb00;store_code=16'hdb18;number=7;size=4;end
                2:begin code=16'hdf28;store_code=16'hdf38;number=7;size=8;end
                3:begin code=16'hd900;store_code=16'hd918;number=80'h40e00000;size=4;end
                4:begin code=16'hdd00;store_code=16'hdd18;number=80'h401c000000000000;size=8;end
                5:begin code=16'hdb28;store_code=16'hdb38;number=80'h4001e000000000000000;size=10;end
                default:begin code=16'hdf20;store_code=16'hdf30;number=7;size=10;end
            endcase
            operand_command(code,number,size,0);check(stack_top==7 && instruction_address==20'h80000 && operand_address==base,"pin-acquired numeric pointers/TOP");
            operand_command(store_code,number,size,1);check(stack_top==0 && tag_word==16'hffff,"pop after physical store completion");
        end
        init_command();base=20'h10000;operand_command(16'hd928,80'h037f,2,0);operand_command(16'hd938,80'h037f,2,1);
        // Full context and CPU first-word reuse through the actual pin master.
        image=vectors[0];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];base=20'h10000;
        for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +: 8];
        cycles=0;expected_cycles=46*(MODE_8088 ? 2 : 1);observed_command(16'hdd20);finish(0);
        check(control_word===image[15:0] && tag_word===image[47:32],"physical FRSTOR metadata");
        base=20'h30000;pause_final=1;cycles=0;expected_cycles=47*(MODE_8088 ? 2 : 1);observed_command(16'hdd30);finish(0);
        for(j=0;j<94;j=j+1)check(memory[20'(base+j)]===image[8*j +: 8],"physical FNSAVE image");
        check(control_word==16'h03ff && tag_word==16'hffff,"physical FNSAVE post-INIT");
        base=20'hfffff;for(j=0;j<14;j=j+1)memory[20'(base+j)]=image[8*j +: 8];
        cycles=0;expected_cycles=bus_cycles(12);observed_command(16'hd920);finish(0);
        base=20'h40001;cycles=0;expected_cycles=bus_cycles(14);observed_command(16'hd930);finish(0);
        for(j=0;j<14;j=j+1)check(memory[20'(base+j)]===image[8*j +: 8],"physical seven-word environment");
        init_command();base=20'hfffff;operand_command(16'hdf28,80'd7,8,0);
        pause_final=1;operand_command(16'hdf38,80'd7,8,1);
        check(stack_top==0 && tag_word==16'hffff,"paused store pops only after resumed retirement");
        // A rejected full-context header must never trigger a payload read.
        // A checked complete rejection closes the physical lease, not its acks.
        for(k=0;k<17;k=k+1)begin
            saved_context_state={stack_top,tag_word,control_word,status_word,status_defined_mask,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
            image=vectors[0];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];
            case(k)
                0:image[22]=1;
                1:image[31]=1;
                2:image[23]=1;
                3:begin image[31]=1;image[23]=1;image[21:16]=0;end
                4:image[75]=1;
                default:image[96+k-5]=1;
            endcase
            base=k[0] ? 20'hfffff : 20'h10000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +: 8];
            cycles=0;observed_command(16'hdd20);limit=0;
            if(k==0 || k==15)begin
                pause_on_reject=1;
                if(k==15)begin
                    while(cycles<bus_cycles(12) && limit<3000)begin idle_cycle();limit=limit+1;end
                    ready_control=0;repeat(5)idle_cycle();
                    check(!rejection_seen && !header_end_seen && !host_owns,"READY stall cannot validate or release last header word");
                    ready_control=1;
                end
                limit=0;while(pause_on_reject && limit<3000)begin idle_cycle();limit=limit+1;end
                check(!pause_on_reject && !step_enable && rejection_pause_before_return,"pause on first checked rejection precedes physical lease close");
                // Changing backing memory cannot replace bytes already captured.
                memory[20'(base+2)]=0;memory[20'(base+3)]=0;
                memory[20'(base+12)]=0;memory[20'(base+13)]=0;
                step_enable=0;repeat(12)idle_cycle();
                check(host_owns && !rq0_drive_low && ad_oe==0,"checked rejection returns bus even with logical header paused");
                check(!response_valid && dut.tracked.core.accepted_bytes==12,"no early byte acknowledgement or rejected response while paused");
                check(busy && status_word[15],"paused context rejection retains visible BUSY/B until logical retirement");
                check({stack_top,tag_word,control_word,(status_word & 16'h7fff),status_defined_mask,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===saved_context_state,"paused rejection preserves all architectural metadata except active B");
                step_enable=1;
            end
            limit=0;
            while(!response_valid && limit<3000)begin idle_cycle();limit=limit+1;end
            check(response_valid && response_code==1 && !response_numeric,"unsupported header rejects safely");
            check(cycles==bus_cycles(12),"rejected header never reads first payload word");
            check({stack_top,tag_word,control_word,status_word,status_defined_mask,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===saved_context_state,"rejection preserves complete architectural metadata and pointers");
            response_ready=1;tick();response_ready=0;limit=0;
            while((!host_owns || grant_pending || rq0_drive_low) && limit<200)begin idle_cycle();limit=limit+1;end
            idle_cycle();idle_cycle();check(host_owns && ad_oe==0 && !memory_faulted,"rejected header returns bus without quarantine");
            check(last_release_fall==last_t4_start+2 && rejection_seen,"checked rejected header returns one clock after T4 end");
            $display("REJECT_RETURN header=%0d clocks_after_t4=%0d",k,last_release_fall-last_t4_start-1);
        end
        normal_return=1;init_command();
        for(i=0;i<2;i=i+1)begin
            image=vectors[0];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];
            image[95:80]=0;image[111:96]=16'ha000;
            if(i==0)begin image[15:0]=16'h03fe;image[31:16]=16'h8081;end
            base=i ? 20'hfffff : 20'h10000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +: 8];
            cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);observed_command(16'hdd20);
            if(i==0)begin
                // The unmasked flag must use the CPU-captured control word.
                memory[base]=8'hff;memory[20'(base+1)]=8'h03;poison_header=1;
            end else pause_header=1;
            finish(0);
            check(control_word===image[15:0] && tag_word===image[47:32],"captured/paused header restores correctly");
            if(i==0)check(validation_seen,"canonical pending header validates before preparation");
            init_command();
        end
        $display("PASS pin slice: %0d checks, %0d commands mode %0d",checks,commands,MODE_8088);$finish;
    end
endmodule
