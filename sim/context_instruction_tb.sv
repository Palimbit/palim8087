// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_instruction_tb #(parameter bit REMASK_ONLY=1'b0,parameter bit FNSTENV_ONLY=1'b0,parameter bit RESTORE_ONLY=1'b0);
    wire context_next_write_valid;
    wire context_after_next_write_valid;
    wire [15:0] context_after_next_write_data;
    wire [15:0] context_next_write_data;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,response_ready=0,cpu_waiting=0;
    wire request_ready,response_valid;
    reg [7:0] request_opcode=0,request_modrm=0;
    reg [79:0] request_data=0;
    wire [1:0] response_code;
    wire response_numeric;
    wire [15:0] response_word,response_defined_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    wire response_cycles_saturated;
    wire response_memory_write;
    wire [79:0] response_memory_data;
    wire [3:0] response_memory_bytes;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    reg inspect_valid=0,inspect_response_ready=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    reg [2:0] inspect_slot=0,inspect_limb=0;
    wire [15:0] inspect_response_data;
    reg pointer_power_initialize=0;
    reg request_pointer_valid=0;
    reg [19:0] request_instruction_address=0,request_operand_address=0;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire [2:0] pointer_defined_mask;
    wire context_memory_write_valid,context_memory_read_ready,context_faulted;
    reg context_memory_write_ready=0,context_memory_read_valid=0;
    wire [15:0] context_memory_write_data;
    wire [5:0] context_memory_word_index;
    reg [15:0] context_memory_read_data=0;
    wire context_byte_valid,context_byte_write;
    wire [19:0] context_byte_address;
    wire [7:0] context_byte_write_data;
    wire context_byte_ready=1'b0,context_byte_error=1'b0;
    wire [7:0] context_byte_read_data=8'd0;
    palim8087_numeric_slice dut(.*);
    reg [751:0] vectors[0:255];
    reg [639:0] physical[0:255];
    reg [751:0] image,captured;
    reg [1023:0] path;
    reg [31:0] rng=32'h8087abcd;
    reg accepted;
    reg [50:0] saved_pointers;
    reg [2:0] saved_pointer_mask;
    integer checks=0,v=0,i,j,k,m,limit,n,flag_index,mask_index,iem_index,form_index,full_index;
    reg expected_pending,monitor_restore=0,commit_seen;
    reg [101:0] before_restore;
    reg [15:0] prior_status;
    reg save_guard=0;
    reg [101:0] save_metadata;
    integer remask_flags,remask_mask,remask_iem,remask_cases=0;
    reg reject_restore_monitor=0;
    task tick;
        begin @(posedge clk);commit_seen=dut.control.restored_pointer_valid;#1;
            if(reject_restore_monitor)begin
                check(!commit_seen && {status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===before_restore,
                    "rejected restore preserves previous metadata and pending state");
                check(!(dut.control.engine_register_valid && dut.control.engine_register_write),"rejected header never writes payload RAM");
            end
            if(monitor_restore)begin
                if(commit_seen)begin
                    check(interrupt_pending==expected_pending && control_word==image[15:0] && tag_word==image[47:32],"pending publication shares final restore edge");
                    monitor_restore=0;
                end else check({status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===before_restore,"no early metadata/pending publication during load");
            end
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end
    endtask
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d state %0d: %s",v,dut.state,why);end
    endtask
    task quiet_image(input integer index);
        begin image=vectors[index];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];end
    endtask
    task start(input [15:0] code,input [79:0] data);
        begin
            request_opcode=code[15:8];request_modrm=code[7:0];request_data=data;request_valid=1;step_enable=1;#1;
            check(request_ready,"instruction accepted");tick();request_valid=0;
            if((code[15:8]==8'hd9 || code[15:8]==8'hdd) && code[7:6]!=2'b11 && (code[5:3]==4 || code[5:3]==6))begin
                request_opcode=code[15:8]==8'hd9 ? 8'hdd : 8'hd9;request_modrm=code[7:0]^8'h10;request_data=~data;
            end
        end
    endtask
    task finish(input [1:0] code,input reg numerical);
        begin
            context_memory_write_ready=0;context_memory_read_valid=0;step_enable=1;limit=0;
            while(!response_valid && limit<1000)begin tick();limit=limit+1;end
            check(response_valid && response_code==code && response_numeric==numerical && !response_memory_write,"completion classification");
            repeat(3)begin tick();check(response_valid && response_code==code && response_numeric==numerical,"held completion");end
            step_enable=0;response_ready=1;tick();response_ready=0;check(!response_valid,"paused service drain");step_enable=1;
        end
    endtask
    task pointers_match_image;
        begin
            check(instruction_address==={image[79:76],image[63:48]} && operand_address==={image[111:108],image[95:80]} &&
                instruction_opcode===image[74:64] && pointer_defined_mask==7,"persistent restored pointers");
        end
    endtask
    task metadata_match_image;
        begin check(control_word===image[15:0] && status_word===image[31:16] && tag_word===image[47:32],"restored architectural image");pointers_match_image();end
    endtask
    task memory_input(input integer count);
        begin
            i=0;limit=0;
            while(i<count && limit<3000)begin
                step_enable=rng[0] || rng[3];context_memory_read_valid=rng[1] || rng[4];
                context_memory_read_data=image[i*16 +: 16];#1;accepted=context_memory_read_ready && context_memory_read_valid;
                check(!response_valid,"no completion before full input");
                if(context_memory_read_ready)check(context_memory_word_index==i,"input word order");
                tick();if(accepted)i=i+1;limit=limit+1;
            end
            check(i==count,"input complete");context_memory_read_valid=0;step_enable=1;
        end
    endtask
    task memory_output(input integer count);
        begin
            i=0;limit=0;captured=0;
            while(i<count && limit<3000)begin
                step_enable=rng[0] || rng[2];context_memory_write_ready=rng[1] || rng[5];#1;
                accepted=context_memory_write_valid && context_memory_write_ready;
                check(!response_valid,"no completion before accepted final memory word");
                check(control_word===image[15:0],"post-save effect cannot precede memory acceptance");
                if(save_guard)check({status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===save_metadata,
                    "pending save preserves all metadata before final word ack");
                if(context_memory_write_valid)check(context_memory_word_index==i && context_memory_write_data===image[i*16 +: 16],"saved full image and persistent pointers");
                if(accepted)captured[i*16 +: 16]=context_memory_write_data;
                tick();if(accepted)i=i+1;limit=limit+1;
            end
            check(i==count,"output complete");context_memory_write_ready=0;step_enable=1;
        end
    endtask
    task inspect_physical;
        begin
            for(j=0;j<40;j=j+1)begin
                inspect_valid=1;inspect_slot=3'(j/5);inspect_limb=3'(j%5);inspect_response_ready=0;#1;
                check(inspect_ready,"idle inspection ready");tick();inspect_valid=0;
                check(inspect_response_valid && !inspect_response_error && inspect_response_data===physical[v][j*16 +: 16],"physical payload exact");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task retain_pointer_snapshot;
        begin saved_pointers={instruction_address,operand_address,instruction_opcode};saved_pointer_mask=pointer_defined_mask;end
    endtask
    task verify_pointer_snapshot;
        begin check({instruction_address,operand_address,instruction_opcode}===saved_pointers && pointer_defined_mask===saved_pointer_mask,"CU/INIT preserve pointers and knowledge");end
    endtask
    task cold;
        begin initialize=1;pointer_power_initialize=1;tick();initialize=0;pointer_power_initialize=0;request_pointer_valid=0;end
    endtask
    task remasked_saves;
        begin
            // Six isolated flags x64 masks x2 IEM, plus all mixed flag sets
            // completely remasked. Cycle TOP/physical-tag fixtures independently.
            for(remask_flags=1;remask_flags<64;remask_flags=remask_flags+1)
            for(remask_mask=0;remask_mask<64;remask_mask=remask_mask+1)
            if((remask_flags & (remask_flags-1))==0 || remask_mask==63)
            for(remask_iem=0;remask_iem<2;remask_iem=remask_iem+1)begin
                v=((remask_flags+remask_mask+remask_iem)&7)*32;
                quiet_image(v);
                image[15:0]=16'h0300|16'(63^remask_flags)|(remask_iem ? 16'h0080 : 16'h0000);
                image[31:16]=(image[31:16]&16'h7f00)|16'(remask_flags);
                start(16'hdd20,0);memory_input(47);finish(0,0);
                image[31:16]=image[31:16]|16'h8080;
                check(interrupt_pending && !dut.control.execution_active,"pending restored without active execution");
                image[15:0]=16'h0300|16'(remask_mask)|(remask_iem ? 16'h0080 : 16'h0000);
                start(16'hd928,{64'd0,image[15:0]});finish(0,0);retain_pointer_snapshot();
                check(interrupt_pending && status_word[5:0]==6'(remask_flags) && control_word==image[15:0],"FLDCW retains flags and sticky IR before FNSAVE");
                check(interrupt_pin==!remask_iem,"selected IEM profile before pending save");
                save_metadata={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
                save_guard=1;start(16'hdd30,0);memory_output(47);save_guard=0;
                check(captured===image,"remasked pending FNSAVE writes exact old 94-byte image");
                step_enable=0;repeat(4)begin tick();check(!response_valid && interrupt_pending &&
                    {status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===save_metadata,
                    "pending save INIT waits for enabled retirement after final word");end
                finish(0,0);verify_pointer_snapshot();
                check(control_word==16'h03ff && tag_word==16'hffff && stack_top==0 && !busy && !interrupt_pending && !interrupt_pin,
                    "remasked pending FNSAVE initializes only after complete image");
                inspect_physical();remask_cases=remask_cases+1;
            end
        end
    endtask
    integer env_flags,env_masks,env_iem,env_cases=0,env_rejected=0,env_remasked;
    reg [15:0] env_status,env_tags,env_defined;
    task fnstenv_controls;
        begin
            // Every IR=0 flag/mask combination: 3^6 x two IEM settings.
            // Fixtures supply independent raw payload, tags, CC and pointers.
            for(env_flags=0;env_flags<64;env_flags=env_flags+1)
            for(env_masks=0;env_masks<64;env_masks=env_masks+1)
            if((env_flags & ~env_masks)==0)
            for(env_iem=0;env_iem<2;env_iem=env_iem+1)begin
                v=(env_flags*29+env_masks*7+env_iem)&255;quiet_image(v);
                image[15:0]=(image[15:0]&16'h1f00)|16'(env_masks)|(env_iem ? 16'h0080 : 16'h0000);
                image[21:16]=6'(env_flags);
                start(16'hdd20,0);memory_input(47);finish(0,0);metadata_match_image();
                retain_pointer_snapshot();env_status=status_word;env_tags=tag_word;env_defined=status_defined_mask;
                save_metadata={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
                save_guard=1;start(16'hd930,0);
                request_valid=1;context_memory_write_ready=0;
                for(env_remasked=0;env_remasked<4;env_remasked=env_remasked+1)begin
                    request_opcode=env_remasked==3 ? 8'hd9 : 8'hdb;
                    request_modrm=env_remasked==0 ? 8'he2 : env_remasked==1 ? 8'he0 : env_remasked==2 ? 8'he1 : 8'h28;
                    #1;check(!request_ready,"following CU controls wait for FNSTENV complete");tick();
                end
                request_valid=0;memory_output(7);save_guard=0;
                check(captured[111:0]===image[111:0],"FNSTENV saves pre-mask flags/CW/CC/tags/pointers exactly");
                step_enable=0;repeat(4)begin tick();check(!response_valid &&
                    {status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===save_metadata,
                    "FNSTENV mask-all waits for enabled retirement after final accepted word");end
                finish(0,0);verify_pointer_snapshot();
                check(control_word===(image[15:0]|16'h003f) && status_word===env_status &&
                    status_defined_mask===env_defined && tag_word===env_tags && !busy && !interrupt_pending && !interrupt_pin,
                    "FNSTENV masks six classes only, preserving IEM/flags/CC/TOP/tags and validity");
                inspect_physical();
                // Safe following CU controls must neither recreate a pending
                // request from masked flags nor overwrite exception pointers.
                start(16'hdbe0,0);finish(0,0);check(!control_word[7] && !interrupt_pin && status_word===env_status,"FNENI after masked FNSTENV preserves flags without interrupt");
                start(16'hdbe1,0);finish(0,0);check(control_word[7] && !interrupt_pin && status_word===env_status,"FNDISI after masked FNSTENV changes IEM only");
                start(16'hdbe2,0);finish(0,0);verify_pointer_snapshot();
                check(status_word===(env_status&16'hff00) && status_defined_mask===env_defined && tag_word===env_tags &&
                    control_word===((image[15:0]|16'h00bf)),"FNCLEX clears flags only and preserves post-FNSTENV metadata");
                env_cases=env_cases+1;
            end
            // Pending FNSTENV remains an explicitly unsupported project case.
            // Test rejection atomicity without calling it an original-chip rule.
            for(env_flags=0;env_flags<6;env_flags=env_flags+1)
            for(env_iem=0;env_iem<2;env_iem=env_iem+1)
            for(env_remasked=0;env_remasked<2;env_remasked=env_remasked+1)begin
                v=(env_flags*32+env_iem*8+env_remasked)&255;quiet_image(v);
                image[15:0]=16'h0300|16'(63^(1<<env_flags))|(env_iem ? 16'h0080 : 16'h0000);
                image[21:16]=6'(1<<env_flags);
                start(16'hdd20,0);memory_input(47);finish(0,0);
                if(env_remasked)begin start(16'hd928,{64'd0,(image[15:0]|16'h003f)});finish(0,0);end
                retain_pointer_snapshot();
                save_metadata={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
                start(16'hd930,0);limit=0;
                while(!response_valid && limit<100)begin
                    check(!context_memory_write_valid && !context_memory_read_ready,"pending FNSTENV exposes no memory transaction");tick();limit=limit+1;
                end
                finish(1,0);check(!context_faulted && interrupt_pending &&
                    {status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask}===save_metadata,
                    "unsupported pending FNSTENV is inert, without mask-all or quarantine");
                start(16'hdbe2,0);finish(0,0);verify_pointer_snapshot();check(!busy && !interrupt_pending && !interrupt_pin,"FNCLEX recovers after bounded FNSTENV rejection");
                inspect_physical();env_rejected=env_rejected+1;
            end
        end
    endtask
    integer restore_flags,restore_masks,restore_iem,restore_form,restore_full,restore_target,restore_payload=0;
    integer restore_cases=0,restore_rejections=0,restore_old_flag,restore_bad;
    reg restore_old_pending;
    reg [751:0] restore_target_image;
    task restore_controls;
        begin
            v=0;quiet_image(v);start(16'hdd20,0);memory_input(47);finish(0,0);
            // Complete decoded instruction matrix, including mixed flags.
            // B=IR=0 images react to incoming flags/masks; B=IR=1 is tested
            // only with live unmasked flags. Other images remain unqualified.
            for(restore_flags=0;restore_flags<64;restore_flags=restore_flags+1)
            for(restore_masks=0;restore_masks<64;restore_masks=restore_masks+1)
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(restore_form=0;restore_form<2;restore_form=restore_form+1)
            if(!restore_form || (restore_flags & ~restore_masks)!=0)
            for(restore_full=0;restore_full<2;restore_full=restore_full+1)begin
                restore_target=(restore_flags*29+restore_masks*7+restore_iem*3+restore_form+restore_full)&255;
                quiet_image(restore_target);image[15:0]=(image[15:0]&16'h1f00)|16'(restore_masks)|(restore_iem ? 16'h0080 : 16'h0000);
                image[21:16]=6'(restore_flags);if(restore_form)image[31:16]=image[31:16]|16'h8080;
                restore_target_image=image;
                // The old context has independent flags and opposite IEM.
                // Replacement must neither keep old IR nor use old masks.
                quiet_image(0);restore_old_flag=(restore_flags+restore_masks)%6;
                restore_old_pending=((restore_flags^restore_masks^restore_full)&1)!=0;
                image[15:0]=16'h0300|16'(restore_old_pending ? (63^(1<<restore_old_flag)) : 63)|(!restore_iem ? 16'h0080 : 16'h0000);
                image[21:16]=6'(1<<restore_old_flag);
                start(16'hd920,0);memory_input(7);finish(0,0);
                check(interrupt_pending==restore_old_pending && interrupt_pin==(restore_old_pending && restore_iem),"independent old context established");
                before_restore={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
                image=restore_target_image;expected_pending=(restore_flags & ~restore_masks)!=0;
                monitor_restore=1;start(restore_full ? 16'hdd20 : 16'hd920,0);memory_input(restore_full ? 47 : 7);
                step_enable=0;repeat(3)begin tick();check(monitor_restore && !response_valid,"final input cannot bypass paused restore publication");end
                image[31:16]=(image[31:16]&16'h7f7f)|(expected_pending ? 16'h8080 : 16'h0000);
                finish(0,0);check(!monitor_restore && !context_faulted,"complete accepted context publishes exactly once");metadata_match_image();
                check(interrupt_pending==expected_pending && busy==expected_pending && !dut.control.execution_active &&
                    interrupt_pin==(expected_pending && !restore_iem),"restore reacts to new masks/IEM without retaining old execution or IR");
                cpu_waiting=1;#1;check(interrupt_pin==expected_pending,"restored pending WAIT overrides IEM");cpu_waiting=0;
                if(restore_full)restore_payload=restore_target;
                v=restore_payload;inspect_physical();restore_cases=restore_cases+1;
            end
            // Preserve the bounded admission domain rather than inventing
            // active/stale/remasked original-chip semantics.
            v=0;quiet_image(0);start(16'hdd20,0);memory_input(47);finish(0,0);
            image[15:0]=16'h03fe;image[21:16]=1;start(16'hd920,0);memory_input(7);finish(0,0);
            before_restore={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
            for(restore_flags=0;restore_flags<64;restore_flags=restore_flags+1)
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(restore_full=0;restore_full<2;restore_full=restore_full+1)
            for(restore_bad=0;restore_bad<4;restore_bad=restore_bad+1)begin
                quiet_image((restore_flags*3+restore_bad)&255);image[15:0]=16'h0300|16'(restore_flags)|(restore_iem ? 16'h0080 : 16'h0000);
                image[21:16]=6'(restore_flags);
                image[31:16]=image[31:16]|(restore_bad==0 ? 16'h8000 : restore_bad==1 ? 16'h0080 : restore_bad==2 ? 16'h8080 : 16'h0040);
                reject_restore_monitor=1;start(restore_full ? 16'hdd20 : 16'hd920,0);memory_input(7);finish(1,0);reject_restore_monitor=0;
                check(!context_faulted && interrupt_pending,"bounded header rejection is recoverable and retains old IR");v=0;inspect_physical();restore_rejections=restore_rejections+1;
            end
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(restore_full=0;restore_full<2;restore_full=restore_full+1)
            for(restore_bad=0;restore_bad<13;restore_bad=restore_bad+1)begin
                quiet_image(128);image[15:0]=restore_iem ? 16'h03ff : 16'h037f;
                if(restore_bad==0)image[75]=1;else image[95+restore_bad]=1;
                reject_restore_monitor=1;start(restore_full ? 16'hdd20 : 16'hd920,0);memory_input(7);finish(1,0);reject_restore_monitor=0;
                check(!context_faulted && interrupt_pending,"reserved header rejection cannot alter old pending state");restore_rejections=restore_rejections+1;
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"missing vectors");$readmemh(path,vectors);
        if(!$value$plusargs("physical=%s",path))$fatal(1,"missing physical");$readmemh(path,physical);
        cold();check(pointer_defined_mask==0,"power-up pointers are not certified zero");
        if(RESTORE_ONLY)begin
            restore_controls();
            $display("PASS restore controls: %0d checks, %0d admitted, %0d bounded rejections",checks,restore_cases,restore_rejections);$finish;
        end
        if(FNSTENV_ONLY)begin
            fnstenv_controls();
            $display("PASS FNSTENV controls: %0d checks, %0d masked cases, %0d bounded rejections",checks,env_cases,env_rejected);$finish;
        end
        if(REMASK_ONLY)begin
            remasked_saves();
            $display("PASS remasked saves: %0d checks, %0d cases",checks,remask_cases);$finish;
        end
        for(v=0;v<256;v=v+1)begin
            quiet_image(v);start(16'hdd20,0);memory_input(47);finish(0,0);metadata_match_image();inspect_physical();
            request_pointer_valid=1;request_instruction_address=20'h77777;request_operand_address=20'heeeee;
            start(16'hd930,0);memory_output(7);finish(0,0);
            check(control_word===(image[15:0]|16'h003f),"FNSTENV masks six classes and preserves IEM/other CW bits");
            pointers_match_image();image[15:0]=image[15:0]|16'h003f;
            start(16'hdd30,0);memory_output(47);finish(0,0);
            check(control_word==16'h03ff && tag_word==16'hffff && stack_top==0 && (status_word&status_defined_mask)==0 && status_defined_mask==16'hb8bf,"FNSAVE initializes only after writing full image");
            pointers_match_image();inspect_physical();
            image=captured;start(16'hdd20,0);memory_input(47);finish(0,0);metadata_match_image();inspect_physical();
            image[29:27]=image[29:27]+3'd2;image[47:32]=~image[47:32];
            start(16'hd920,0);memory_input(7);finish(0,0);metadata_match_image();inspect_physical();
        end
        v=0;
        // All mask/IEM modes: stored CW precedes the mask-all side effect.
        for(k=0;k<128;k=k+1)begin
            quiet_image(0);image[15:0]=16'h0300|16'(k&63)|((k&64)!=0 ? 16'h0080 : 16'h0000);image[31:16]=0;
            start(16'hd920,0);memory_input(7);finish(0,0);start(16'hd930,0);memory_output(7);finish(0,0);
            check(control_word===(image[15:0]|16'h003f),"all mask/IEM post-save modes");pointers_match_image();
        end
        quiet_image(0);start(16'hdd20,0);memory_input(47);finish(0,0);
        // Original pending-state restoration: independent single-bit flags,
        // every mask, both IEM settings, idle/canonical images and both lengths.
        // Restore creates a pending latch, never a resumed numerical operation.
        for(flag_index=0;flag_index<6;flag_index=flag_index+1)
        for(mask_index=0;mask_index<64;mask_index=mask_index+1)
        for(iem_index=0;iem_index<2;iem_index=iem_index+1)
        for(form_index=0;form_index<2;form_index=form_index+1)
        for(full_index=0;full_index<2;full_index=full_index+1)begin
            expected_pending=(mask_index & (1<<flag_index))==0;
            if(!form_index || expected_pending)begin
                start(16'hdbe3,0);finish(0,0);
                quiet_image(0);
                image[15:0]=16'h0300|16'(mask_index)|(iem_index ? 16'h0080 : 16'h0000);
                image[31:16]=16'(1<<flag_index)|(form_index ? 16'h8080 : 16'h0000);
                before_restore={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};monitor_restore=1;
                start(full_index ? 16'hdd20 : 16'hd920,0);
                memory_input(full_index ? 47 : 7);finish(0,0);
                check(!monitor_restore,"load delivered paired pointer/metadata event");
                image[31:16]=image[31:16]|(expected_pending ? 16'h8080 : 16'h0000);
                metadata_match_image();
                check(interrupt_pending==expected_pending && busy==expected_pending && !dut.control.execution_active,"restore recomputes pending without resuming execution");
                check(interrupt_pin==(expected_pending && !iem_index),"restored IEM controls interrupt pin");
                cpu_waiting=1;#1;check(interrupt_pin==expected_pending,"CPU WAIT overrides restored IEM");cpu_waiting=0;
                retain_pointer_snapshot();
                if(expected_pending)begin
                    request_opcode=8'hd9;request_modrm=8'he8;request_valid=1;#1;
                    check(!request_ready,"pending exception blocks numerical issue");request_valid=0;
                    // Unsupported pending FNSTENV reports before any write and
                    // preserves pending/CW/pointers; it is not a backend fault.
                    prior_status=status_word;start(16'hd930,0);limit=0;
                    while(!response_valid && limit<1000)begin
                        check(!context_memory_write_valid,"pending environment save rejects without writes");tick();limit=limit+1;
                    end
                    finish(1,0);check(status_word==prior_status && control_word==image[15:0] && !context_faulted,"rejection preserves pending source");verify_pointer_snapshot();
                end
                // Canonical pending and quiet full saves must both terminate.
                start(16'hdd30,0);memory_output(47);finish(0,0);
                check(!busy && !interrupt_pending && !interrupt_pin && control_word==16'h03ff && tag_word==16'hffff,"pending FNSAVE initializes after all memory words");
                verify_pointer_snapshot();
                image=captured;start(16'hdd20,0);memory_input(47);finish(0,0);metadata_match_image();
                check(interrupt_pending==expected_pending,"pending FNSAVE/FRSTOR round trip");
                // A quiet replacement clears prior pending state atomically.
                quiet_image(0);start(16'hd920,0);memory_input(7);finish(0,0);metadata_match_image();
                check(!interrupt_pending && !busy && !interrupt_pin,"quiet replacement clears old pending state");
            end
        end
        // A real internal sticky-IR state must still be saved, even when
        // remasking removed all live unmasked flags. Restore admission is separate.
        quiet_image(0);image[15:0]=16'h03fe;image[31:16]=16'h0001;
        start(16'hd920,0);memory_input(7);finish(0,0);
        start(16'hd928,80'h03ff);finish(0,0);retain_pointer_snapshot();
        check(interrupt_pending && !(|(status_word[5:0]&~control_word[5:0])),"construct remasked sticky IR");
        image[15:0]=16'h03ff;image[31:16]=status_word;
        start(16'hdd30,0);memory_output(47);finish(0,0);verify_pointer_snapshot();
        check(!interrupt_pending && !busy && control_word==16'h03ff,"FNSAVE recovers remasked pending state after full write");
        // Supplied metadata belongs to the accepted NEU instruction, not to a
        // later CU command, a response stall or changing front-end inputs.
        cold();request_pointer_valid=1;request_instruction_address=20'habcde;request_operand_address=20'h12345;
        start(16'hd9e8,0);request_instruction_address=0;finish(0,1);
        check(instruction_address==20'habcde && instruction_opcode==11'h1e8 && pointer_defined_mask==3,"register NEU updates IP/opcode only");
        request_instruction_address=20'hfffff;request_operand_address=20'h80000;start(16'hd900,80'h3f800000);finish(0,1);
        check(instruction_address==20'hfffff && operand_address==20'h80000 && instruction_opcode==11'h100 && pointer_defined_mask==7,"memory NEU updates physical operand address");
        request_instruction_address=20'h11111;request_operand_address=20'h22222;start(16'hd8c1,0);finish(0,1);
        check(instruction_address==20'h11111 && operand_address==20'h80000 && instruction_opcode==11'h0c1,"register arithmetic retains last memory pointer");
        retain_pointer_snapshot();
        for(k=0;k<7;k=k+1)begin
            request_instruction_address=20'h77777;request_operand_address=20'h77777;
            case(k)
                0:start(16'hd928,80'h03ff);1:start(16'hd938,0);2:start(16'hdd38,0);
                3:start(16'hdbe2,0);4:start(16'hdbe1,0);5:start(16'hdbe0,0);6:start(16'hdbe3,0);
            endcase
            finish(0,0);verify_pointer_snapshot();
        end
        initialize=1;tick();initialize=0;verify_pointer_snapshot();
        request_instruction_address=20'h33330;start(16'hd9e8,0);finish(0,1);
        for(k=0;k<4;k=k+1)begin
            request_instruction_address=20'h33331+20'(k);
            case(k) 0:start(16'hd9d0,0);1:start(16'hd9f7,0);2:start(16'hd9f6,0);3:start(16'hddc0,0);endcase
            finish(0,0);
            check(instruction_address===20'h33331+20'(k) && operand_address==20'h80000,"selected NEU stack-control pointer policy");
        end
        retain_pointer_snapshot();start(16'hd9ef,0);finish(1,0);verify_pointer_snapshot();
        request_pointer_valid=0;start(16'hd9e8,0);finish(0,1);
        check(pointer_defined_mask==4 && {instruction_address,operand_address,instruction_opcode}===saved_pointers,"missing register metadata invalidates IP/opcode knowledge without fabricating bits");
        start(16'hd900,80'h3f800000);finish(0,1);check(pointer_defined_mask==0,"missing memory metadata invalidates all pointer knowledge");
        quiet_image(0);start(16'hd920,0);memory_input(7);finish(0,0);metadata_match_image();
        // Ordinary CU work may overtake a numerical calculation, but cannot
        // replace its exception pointers. A pending context request waits.
        start(16'hdbe3,0);finish(0,0);request_pointer_valid=1;
        request_instruction_address=20'h44440;start(16'hd9e8,0);finish(0,1);
        request_instruction_address=20'h44441;start(16'hd9fa,0);retain_pointer_snapshot();
        request_instruction_address=20'h99999;start(16'hd928,80'h03ff);finish(0,0);verify_pointer_snapshot();
        request_opcode=8'hd9;request_modrm=8'h30;request_valid=1;
        repeat(8)begin #1;check(!request_ready && !context_memory_write_valid,"context waits for active numerical instruction");tick();verify_pointer_snapshot();end
        request_valid=0;finish(0,1);verify_pointer_snapshot();
        request_instruction_address=20'h44442;start(16'hd9fa,0);retain_pointer_snapshot();
        start(16'hdbe3,0);finish(0,0);verify_pointer_snapshot();repeat(100)tick();check(!response_valid,"cancelled arithmetic cannot report later");
        // Rejected context cannot clobber pointers, tags or payload; no post-save
        // effect is applied to failed/rejected instructions.
        for(k=0;k<13;k=k+1)begin
            quiet_image(0);image[31:16]=image[31:16]|16'h8000;retain_pointer_snapshot();
            start(k[0] ? 16'hdd20 : 16'hd920,0);memory_input(7);finish(1,0);verify_pointer_snapshot();check(!context_faulted,"rejection is recoverable");
        end
        // An unmasked arithmetic exception still records its NEU instruction.
        start(16'hdbe3,0);finish(0,0);request_pointer_valid=1;
        start(16'hd9ee,0);finish(0,1);start(16'hd9e8,0);finish(0,1);start(16'hd928,80'h03fb);finish(0,0);
        request_instruction_address=20'h54321;start(16'hd8f1,0);finish(2,1);
        check(interrupt_pending && instruction_address==20'h54321 && instruction_opcode==11'h0f1,"unmasked exception retains offending instruction");
        // Snapshot actual physical payloads independently in logical save order.
        image=0;image[15:0]=control_word;image[31:16]=status_word;image[47:32]=tag_word;
        image[63:48]=instruction_address[15:0];image[79:64]={instruction_address[19:16],1'b0,instruction_opcode};
        image[95:80]=operand_address[15:0];image[111:96]={operand_address[19:16],12'b0};
        for(j=0;j<40;j=j+1)begin
            inspect_valid=1;inspect_slot=stack_top+3'(j/5);inspect_limb=3'(j%5);#1;
            check(inspect_ready,"pending payload inspection");tick();inspect_valid=0;
            check(inspect_response_valid && !inspect_response_error,"pending payload response");
            image[112+j*16 +:16]=inspect_response_data;inspect_response_ready=1;tick();inspect_response_ready=0;
        end
        retain_pointer_snapshot();start(16'hdd30,0);memory_output(47);finish(0,0);
        check(!interrupt_pending && !busy,"actual unmasked FDIV saved and initialized");verify_pointer_snapshot();
        image=captured;start(16'hdd20,0);memory_input(47);finish(0,0);metadata_match_image();
        check(interrupt_pending && busy,"actual FDIV pending state restored");
        retain_pointer_snapshot();start(16'hdbe2,0);finish(0,0);verify_pointer_snapshot();start(16'hdbe3,0);finish(0,0);verify_pointer_snapshot();
        // Cancel every context phase through the actual instruction request
        // port. INIT has one completion; no stale context completion follows.
        for(n=1;n<=10;n=n+1)begin
            quiet_image(0);
            if(n>=5 && n<=8 || n==10)begin start(16'hdd20,0);if(n==10)memory_input(7);else if(n!=5)memory_input(47);end
            else begin start(n==1 ? 16'hd930 : 16'hdd30,0);end
            context_memory_write_ready=1;limit=0;
            // Available RAM already bypasses SAVE_REQUEST since the earlier
            // word-preview optimization. Cancel its actual coincident
            // accepted-word/RAM-request boundary; stalled fallback is covered
            // by the standalone context-transfer bench.
            while((n==2 ? !dut.control.word_backend.transfer.advance_save : dut.control.word_backend.transfer.state!=n) && limit<1000)begin tick();limit=limit+1;end
            check(n==2 ? dut.control.word_backend.transfer.advance_save : dut.control.word_backend.transfer.state==n,"reach instruction cancellation phase");retain_pointer_snapshot();
            start(16'hdbe3,0);finish(0,0);verify_pointer_snapshot();repeat(3)tick();check(!response_valid && !context_memory_write_valid && !context_memory_read_ready,"no stale response or stream after cancellation");
        end
        // Partial-write fault cannot expose an old valid stack to the sequencer.
        quiet_image(0);start(16'hdd20,0);memory_input(47);finish(0,0);retain_pointer_snapshot();
        image[127:112]=~image[127:112];start(16'hdd20,0);memory_input(47);limit=0;
        while(dut.control.word_backend.transfer.state!=7 && limit<1000)begin tick();limit=limit+1;end
        check(dut.control.word_backend.transfer.state==7,"reach backend failure");force dut.control.bank_response_error=1'b1;tick();release dut.control.bank_response_error;
        finish(3,0);check(context_faulted,"backend failure quarantined at instruction boundary");verify_pointer_snapshot();
        request_opcode=8'hd9;request_modrm=8'he8;request_valid=1;inspect_valid=1;#1;
        check(!request_ready && !inspect_ready,"fault blocks numerical instructions and inspection");request_valid=0;inspect_valid=0;
        start(16'hdbe3,0);finish(0,0);check(!context_faulted && tag_word==16'hffff,"INIT recovers sequencer and transport");verify_pointer_snapshot();
        $display("PASS context instructions: %0d checks",checks);$finish;
    end
    initial begin #300000000;$fatal(1,"context instruction watchdog");end
endmodule
