// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module numeric_memory_tb #(parameter bit FNSTENV_ONLY=1'b0,parameter bit RESTORE_ONLY=1'b0,parameter bit UNNORMAL_SPECIAL_ONLY=1'b0,parameter bit EXACT_ZERO_PC_ONLY=1'b0,parameter bit RAW_DENORMAL_ONLY=1'b0);
    wire memory_after_next_read,memory_after_next_write;
    wire [15:0] memory_after_next_write_data;
    wire memory_last_word,memory_next_read,memory_next_last,memory_next_write;
    wire [15:0] memory_next_write_data;
    wire memory_preview_valid=1'b0;
    wire [15:0] memory_preview_data=16'd0;
    wire memory_header_validated,memory_header_rejected;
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
    wire memory_valid,memory_write,memory_faulted,memory_session;
    reg memory_ready=0;
    wire [19:0] memory_address;
    wire [7:0] memory_write_data,memory_read_data;
    wire memory_error;
    palim8087_numeric_memory_slice #(.PREPARE_WRITES(1'b1)) dut(.*);
    reg [751:0] vectors[0:31];
    reg [639:0] physical[0:31];
    reg [19:0] bases[0:31];
    reg [7:0] memory[0:1048575];
    reg [751:0] image,captured;
    reg [1023:0] path;
    reg [19:0] base;
    reg loading,full,monitor=0,numeric_monitor=0;
    reg [31:0] rng=32'h8087c047;
    reg [100:0] before_metadata;
    reg [50:0] saved_pointers;
    reg [2:0] saved_pointer_mask;
    integer checks=0,cases=0,bytes_done=0,fault_byte=-1;
    reg restore_publication_guard=0,restore_edge_seen=0,restore_new_pending=0;
    integer v=0,i,j,k,f,n,b,limit,expected_bytes,prior_bytes;
    // BUSY/B describes the active transaction, not metadata publication.
    // Check it independently while comparing every other architectural bit.
    wire [100:0] metadata={status_word[14:0],control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
    assign memory_read_data=memory[memory_address];
    assign memory_error=fault_byte>=0 && bytes_done==fault_byte;
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"v=%0d state=%0d byte=%0d fault=%0d: %s",v,dut.core.state,bytes_done,fault_byte,why);end
    endtask
    task tick;
        begin @(posedge clk);restore_edge_seen=dut.core.restored_pointer_valid;#1;
            if(restore_publication_guard)begin
                if(restore_edge_seen)begin
                    check(control_word==image[15:0] && status_word[14:0]==image[30:16] && tag_word==image[47:32] && interrupt_pending==restore_new_pending,
                        "byte restore publishes new metadata and IR on paired pointer edge");
                    restore_publication_guard=0;
                end else check(metadata===before_metadata,"byte restore retains all old metadata until paired publication");
            end
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end
    endtask
    task varied_tick;
        begin step_enable=rng[0] || rng[2];memory_ready=rng[1] || rng[5];tick();end
    endtask
    always @(posedge clk)if(monitor && !initialize)begin
        if(!response_valid)check(busy && status_word[15],"context BUSY/B holds until completion, including paused retirement");
        if(!step_enable)check(!memory_valid,"paused byte publication");
        if(memory_valid)begin
            check(memory_address===20'(base+bytes_done),"context command base retained separately from saved numeric pointer");
            check(memory_write===!loading,"context direction retained");
            check(bytes_done<expected_bytes,"no duplicate/extra byte");
            check(memory_last_word===(bytes_done>=expected_bytes-2),"context final-word tag follows captured length");
            check(memory_next_read===(!memory_write && bytes_done%2==0 && bytes_done<expected_bytes-2 && bytes_done!=12),"context read-ahead stops at final header word");
            if(memory_next_read)check(memory_next_last===(bytes_done==expected_bytes-4),"context next-word terminal tag");
            if(memory_next_write)begin
                check(memory_write && bytes_done<expected_bytes-2 && memory_next_write_data===image[8*(bytes_done/2*2+2) +: 16],"prepared context data is next word without current-byte acknowledgement");
                check(memory_next_last===(bytes_done/2*2==expected_bytes-4),"prepared context terminal tag");
            end
            if(!loading)check(memory_write_data===image[8*bytes_done +: 8],"saved context image exact");
            if(memory_ready)begin
                if(memory_write && !memory_error)memory[memory_address]=memory_write_data;
                bytes_done=bytes_done+1;
            end
        end
        if(bytes_done<expected_bytes || fault_byte>=0)begin
            check(metadata===before_metadata,"no early metadata/pointer/post-save publication");
            if(fault_byte<0)check(!response_valid || response_code==1,"no early successful numerical completion");
        end
    end
    task quiet_image(input integer index);
        begin image=vectors[index];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];end
    endtask
    task start(input [15:0] code,input [79:0] data);
        begin
            request_opcode=code[15:8];request_modrm=code[7:0];request_data=data;request_valid=1;step_enable=1;#1;
            check(request_ready,"instruction accepted");tick();request_valid=0;
        end
    endtask
    task finish(input [1:0] code,input reg numeric);
        begin
            step_enable=1;limit=0;
            while(!response_valid && limit<2000)begin varied_tick();limit=limit+1;end
            check(response_valid && response_code==code && response_numeric==numeric,"completion classification");
            repeat(4)begin varied_tick();check(response_valid && response_code==code,"held completion");end
            step_enable=0;response_ready=1;tick();response_ready=0;check(!response_valid,"paused completion drains once");step_enable=1;monitor=0;
        end
    endtask
    task begin_context(input [15:0] code,input [19:0] address);
        begin
            loading=code[5:3]==4;full=code[15:8]==8'hdd;expected_bytes=full ? 94 : 14;
            base=address;bytes_done=0;captured=0;cases=cases+1;before_metadata=metadata;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +: 8] ^ (loading ? 8'd0 : 8'hff);
            request_pointer_valid=1;request_instruction_address=20'h3579b;request_operand_address=base;
            start(code,0);monitor=1;
            // Challenge all live command metadata immediately after acceptance.
            request_opcode=~code[15:8];request_modrm=~code[7:0];request_data=80'hfedcba98765432100123;
            request_operand_address=~base;request_instruction_address=20'hfffff;request_pointer_valid=0;
        end
    endtask
    task transfer_all;
        begin
            limit=0;
            while(bytes_done<expected_bytes && !response_valid && limit<6000)begin varied_tick();limit=limit+1;end
            check(bytes_done==expected_bytes,"all bytes completed");
            if(!loading)for(j=0;j<expected_bytes;j=j+1)begin
                check(memory[20'(base+j)]===image[8*j +: 8],"saved memory image exact");captured[8*j +: 8]=memory[20'(base+j)];
            end
            finish(0,0);
        end
    endtask
    task pointers_match_image;
        begin
            check(instruction_address==={image[79:76],image[63:48]} && operand_address==={image[111:108],image[95:80]} &&
                instruction_opcode===image[74:64] && pointer_defined_mask==7,"persistent restored pointers");
        end
    endtask
    task metadata_match_image;
        begin
            check(control_word===image[15:0] && tag_word===image[47:32] && stack_top===image[29:27],"restored CW/tags/TOP");
            check((status_word&status_defined_mask)===(image[31:16]&status_defined_mask),"restored defined status");pointers_match_image();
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
    task retain_pointers;
        begin saved_pointers={instruction_address,operand_address,instruction_opcode};saved_pointer_mask=pointer_defined_mask;end
    endtask
    task verify_pointers;
        begin check({instruction_address,operand_address,instruction_opcode}===saved_pointers && pointer_defined_mask===saved_pointer_mask,"context/INIT preserve pointer history");end
    endtask
    task fninit;
        begin start(16'hdbe3,0);monitor=0;numeric_monitor=0;finish(0,0);check(!memory_faulted && control_word==16'h03ff && tag_word==16'hffff,"FNINIT clears context quarantine");end
    endtask
    task cold;
        begin
            monitor=0;request_valid=0;inspect_valid=0;response_ready=0;initialize=1;pointer_power_initialize=1;tick();
            initialize=0;pointer_power_initialize=0;request_pointer_valid=0;step_enable=1;memory_ready=0;fault_byte=-1;
        end
    endtask
    task baseline;
        begin quiet_image(v);fault_byte=-1;begin_context(16'hdd20,20'h54321);transfer_all();metadata_match_image();end
    endtask
    reg [15:0] numeric_code,store_code,prior_tags;
    reg [79:0] number;
    reg [2:0] prior_top;
    integer numeric_length;
    reg expected_write,cu_word_monitor=0;
    reg [15:0] prior_cu_control;
    reg [79:0] numeric_data;
    reg [2:0] top_before;
    reg [15:0] tags_before;
    reg [7:0] old_byte;
    always @(posedge clk)if(numeric_monitor && !initialize)begin
        if(cu_word_monitor && !response_valid)check(busy && status_word[15],"CU word BUSY/B holds through packet and architectural completion");
        if(memory_valid)begin
            check(memory_address===20'(base+bytes_done) && memory_write===expected_write,"numeric packet address/direction");
            check(bytes_done<expected_bytes,"numeric bounded bytes");
            check(memory_last_word===(bytes_done>=expected_bytes-2),"numeric final-word tag follows captured length");
            check(memory_next_read===(!memory_write && bytes_done%2==0 && bytes_done<expected_bytes-2),"numeric read-ahead stays inside captured length");
            if(memory_next_read)check(memory_next_last===(bytes_done==expected_bytes-4),"numeric next-word terminal tag");
            check(memory_next_write===(memory_write && bytes_done<expected_bytes-2),"numeric write preview bounded by captured packet");
            if(memory_next_write)begin
                check(memory_next_write_data===numeric_data[8*(bytes_done/2*2+2) +:16],"prepared numeric data follows captured conversion");
                check(memory_next_last===(bytes_done/2*2==expected_bytes-4),"prepared numeric terminal tag");
            end
            if(expected_write)check(memory_write_data===numeric_data[8*bytes_done +: 8],"numeric converted output bytes");
            if(memory_ready)begin
                if(memory_write && !memory_error)memory[memory_address]=memory_write_data;
                bytes_done=bytes_done+1;
            end
        end
        if(bytes_done<expected_bytes || fault_byte>=0)
            check(stack_top==top_before && tag_word==tags_before,"no early load push or store pop");
    end
    task inspect_top(input [79:0] value);
        begin
            for(j=0;j<5;j=j+1)begin
                inspect_valid=1;inspect_slot=stack_top;inspect_limb=3'(j);inspect_response_ready=0;#1;
                check(inspect_ready,"top inspection ready");tick();inspect_valid=0;
                check(inspect_response_valid && inspect_response_data===value[16*j +: 16] && !inspect_response_error,"numeric result payload");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task configure_operand(input [15:0] code,input [19:0] addr,input [79:0] value,input integer length,input reg writing);
        begin
            monitor=0;numeric_monitor=0;base=addr;bytes_done=0;expected_bytes=length;numeric_data=value;expected_write=writing;
            cu_word_monitor=code==16'hd928 || code==16'hd938 || code==16'hdd38;
            prior_cu_control=control_word;
            top_before=stack_top;tags_before=tag_word;cases=cases+1;
            for(j=0;j<length;j=j+1)memory[20'(base+j)]=value[8*j +: 8] ^ (writing ? 8'hff : 8'd0);
            request_pointer_valid=1;request_instruction_address=20'h2468a;request_operand_address=base;
            start(code,80'hbadbadbadbadbadbadba);numeric_monitor=1;
            request_operand_address=~base;request_instruction_address=0;request_pointer_valid=0;
            request_opcode=~code[15:8];request_modrm=~code[7:0];request_data=~value;
        end
    endtask
    task operand_operation(input [15:0] code,input [19:0] addr,input [79:0] value,input integer length,input reg writing,input [1:0] result_code);
        begin
            configure_operand(code,addr,value,length,writing);
            limit=0;while(!response_valid && limit<5000)begin varied_tick();limit=limit+1;end
            check(response_valid && response_code==result_code,"numeric/CU completion code");
            check(bytes_done==(fault_byte>=0 ? fault_byte+1 : length),"numeric/CU exact byte count");
            if(writing)for(j=0;j<length;j=j+1)check(memory[20'(base+j)]===(value[8*j +: 8] ^ (fault_byte>=0 && j>=fault_byte ? 8'hff : 8'd0)),"successful or faulted numeric write prefix");
            finish(result_code,code!=16'hd928 && code!=16'hd938 && code!=16'hdd38);numeric_monitor=0;
        end
    endtask
    integer env_flag,env_iem,env_odd,env_phase,env_normal=0,env_faults=0,env_cancels=0;
    reg [15:0] env_cw,env_sw,env_tags;
    task env_baseline;
        begin
            fninit();fault_byte=-1;v=(env_flag*4+env_iem*2+env_odd)&31;quiet_image(v);
            image[21:16]=env_flag==6 ? 6'h3f : 6'(1<<env_flag);
            image[15:0]=(image[15:0]&16'h1f00)|16'(image[21:16])|(env_iem ? 16'h0080 : 16'h0000);
            begin_context(16'hdd20,20'h54321);transfer_all();metadata_match_image();retain_pointers();
            env_cw=control_word;env_sw=status_word;env_tags=tag_word;
        end
    endtask
    task fnstenv_byte_controls;
        begin
            for(env_flag=0;env_flag<7;env_flag=env_flag+1)
            for(env_iem=0;env_iem<2;env_iem=env_iem+1)
            for(env_odd=0;env_odd<2;env_odd=env_odd+1)begin
                env_baseline();begin_context(16'hd930,env_odd ? 20'hfffff : 20'h60000);
                memory_ready=1;step_enable=1;limit=0;
                while(bytes_done<13 && limit<1000)begin tick();limit=limit+1;end
                check(bytes_done==13,"FNSTENV final byte offered after exact prefix");memory_ready=0;
                repeat(4)begin tick();check(!response_valid && metadata===before_metadata && memory_valid,"FNSTENV final byte waits without mask-all");end
                memory_ready=1;tick();check(bytes_done==14,"FNSTENV accepts final byte exactly once");
                step_enable=0;repeat(4)begin tick();check(metadata===before_metadata && !response_valid,"FNSTENV final-byte ack does not bypass paused architectural retirement");end
                finish(0,0);verify_pointers();
                check(control_word===(env_cw|16'h003f) && status_word===env_sw && tag_word===env_tags && !busy && !interrupt_pending,
                    "byte FNSTENV preserves flags/tags/IEM and masks six classes only");
                for(j=0;j<14;j=j+1)check(memory[20'(base+j)]===image[8*j +:8],"FNSTENV byte image is old CW/SW/tags/pointers");
                inspect_physical();env_normal=env_normal+1;
                // All fourteen backend fault positions, with masked flags set.
                for(env_phase=0;env_phase<14;env_phase=env_phase+1)begin
                    env_baseline();fault_byte=env_phase;
                    begin_context(16'hd930,env_odd ? 20'hfffff : 20'h60000);limit=0;
                    while(!response_valid && limit<1000)begin varied_tick();limit=limit+1;end
                    check(response_valid && response_code==3 && memory_faulted && bytes_done==env_phase+1 && metadata===before_metadata,
                        "FNSTENV fault preserves bank without mask-all or invented exception");
                    for(j=0;j<14;j=j+1)check(memory[20'(base+j)]===(image[8*j +:8] ^ (j<env_phase ? 8'd0 : 8'hff)),"faulted FNSTENV retains exact committed prefix");
                    finish(3,0);verify_pointers();
                    request_opcode=8'hd9;request_modrm=8'h30;request_valid=1;#1;check(!request_ready,"FNSTENV backend quarantine prevents another context");request_valid=0;
                    fninit();fault_byte=-1;inspect_physical();env_faults=env_faults+1;
                end
                // Every byte boundary plus the distinct post-save state.
                for(env_phase=0;env_phase<16;env_phase=env_phase+1)begin
                    env_baseline();begin_context(16'hd930,env_odd ? 20'hfffff : 20'h60000);
                    memory_ready=1;step_enable=1;limit=0;
                    while((env_phase==15 ? dut.core.state!=27 : bytes_done<env_phase) && limit<1000)begin tick();limit=limit+1;end
                    check(limit<1000 && control_word==env_cw,"FNINIT reaches FNSTENV boundary before post-mask effect");
                    memory_ready=0;prior_bytes=bytes_done;fninit();verify_pointers();memory_ready=1;
                    repeat(12)begin tick();check(!memory_valid && !response_valid && bytes_done==prior_bytes && control_word==16'h03ff,"cancelled FNSTENV never retries or applies stale mask-all");end
                    for(j=0;j<14;j=j+1)check(memory[20'(base+j)]===(image[8*j +:8] ^ (j<prior_bytes ? 8'd0 : 8'hff)),"cancelled FNSTENV retains exact accepted byte prefix");
                    inspect_physical();env_cancels=env_cancels+1;
                end
            end
        end
    endtask
    integer restore_flag_index,restore_mask_index,restore_iem,restore_full,restore_odd,restore_phase,restore_error_index;
    integer restore_normal=0,restore_faults=0,restore_cancels=0,restore_rejections=0,restore_target_index,restore_test_flags,restore_test_masks;
    reg restore_old_pending;
    task restore_byte_prepare;
        begin
            restore_publication_guard=0;fninit();fault_byte=-1;v=0;quiet_image(v);
            restore_old_pending=((restore_flag_index^restore_mask_index)&1)!=0;
            image[15:0]=16'h0300|16'(restore_old_pending ? 62 : 63)|(!restore_iem ? 16'h0080 : 16'h0000);
            image[21:16]=1;begin_context(16'hdd20,20'h54321);transfer_all();
            image[31:16]=image[31:16]|(restore_old_pending ? 16'h8080 : 16'h0000);metadata_match_image();retain_pointers();
            restore_target_index=(restore_flag_index*7+restore_mask_index*3+restore_iem+restore_full)&31;
            quiet_image(restore_target_index);
            restore_test_flags=restore_flag_index==0 ? 0 : restore_flag_index==1 ? 1 : restore_flag_index==2 ? 21 : restore_flag_index==3 ? 42 : 63;
            restore_test_masks=restore_mask_index==0 ? 63 : restore_mask_index==1 ? (63^restore_test_flags) : restore_mask_index==2 ? restore_test_flags : 0;
            image[15:0]=(image[15:0]&16'h1f00)|16'(restore_test_masks)|(restore_iem ? 16'h0080 : 16'h0000);
            image[21:16]=6'(restore_test_flags);restore_new_pending=(restore_test_flags & ~restore_test_masks)!=0;
        end
    endtask
    task wait_restore_publisher;
        begin
            step_enable=1;memory_ready=1;limit=0;
            while(dut.core.control.byte_backend.transfer.engine.state!=8 && limit<1000)begin tick();limit=limit+1;end
            check(limit<1000 && metadata===before_metadata,"restore publisher reached only after all input and RAM responses");
        end
    endtask
    task restore_byte_controls;
        begin
            for(restore_flag_index=0;restore_flag_index<5;restore_flag_index=restore_flag_index+1)
            for(restore_mask_index=0;restore_mask_index<4;restore_mask_index=restore_mask_index+1)
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(restore_full=0;restore_full<2;restore_full=restore_full+1)
            for(restore_odd=0;restore_odd<2;restore_odd=restore_odd+1)begin
                restore_byte_prepare();begin_context(restore_full ? 16'hdd20 : 16'hd920,restore_odd ? 20'hfffff : 20'h60000);
                restore_publication_guard=1;step_enable=1;memory_ready=1;limit=0;
                while(bytes_done<expected_bytes && limit<3000)begin tick();limit=limit+1;end
                check(bytes_done==expected_bytes && metadata===before_metadata,"full input alone does not publish restore");
                image[31:16]=(image[31:16]&16'h7f7f)|(restore_new_pending ? 16'h8080 : 16'h0000);
                wait_restore_publisher();step_enable=0;
                repeat(4)begin tick();check(restore_publication_guard && !response_valid && metadata===before_metadata && interrupt_pending==restore_old_pending,
                    "paused restore publisher retains old IR/IEM/metadata after final RAM response");end
                finish(0,0);check(!restore_publication_guard,"accepted byte restore published once");metadata_match_image();
                check(interrupt_pending==restore_new_pending && interrupt_pin==(restore_new_pending && !restore_iem),"restored flags and incoming IEM determine post-commit INT");
                cpu_waiting=1;#1;check(interrupt_pin==restore_new_pending,"WAIT overrides restored IEM only after new state publication");cpu_waiting=0;
                v=restore_full ? restore_target_index : 0;inspect_physical();restore_normal=restore_normal+1;
                for(restore_error_index=0;restore_error_index<(restore_full ? 8 : 4);restore_error_index=restore_error_index+1)begin
                    restore_byte_prepare();
                    case(restore_error_index)
                        0:fault_byte=0;1:fault_byte=1;2:fault_byte=12;3:fault_byte=13;
                        4:fault_byte=14;5:fault_byte=15;6:fault_byte=92;7:fault_byte=93;
                    endcase
                    begin_context(restore_full ? 16'hdd20 : 16'hd920,restore_odd ? 20'hfffff : 20'h60000);limit=0;
                    while(!response_valid && limit<3000)begin varied_tick();limit=limit+1;end
                    check(response_valid && response_code==3 && memory_faulted && bytes_done==fault_byte+1 && metadata===before_metadata,
                        "restore read fault cannot publish any new metadata/IR");
                    finish(3,0);verify_pointers();fninit();fault_byte=-1;v=0;inspect_physical();restore_faults=restore_faults+1;
                end
                for(restore_phase=0;restore_phase<4;restore_phase=restore_phase+1)begin
                    restore_byte_prepare();begin_context(restore_full ? 16'hdd20 : 16'hd920,restore_odd ? 20'hfffff : 20'h60000);
                    step_enable=1;memory_ready=1;limit=0;
                    prior_bytes=restore_phase==0 ? 0 : restore_phase==1 ? 13 : expected_bytes;
                    while(bytes_done<prior_bytes && limit<3000)begin tick();limit=limit+1;end
                    if(restore_phase==3)wait_restore_publisher();
                    check(bytes_done==prior_bytes && metadata===before_metadata,"FNINIT reaches restore boundary before publication");
                    memory_ready=0;fninit();verify_pointers();memory_ready=1;
                    start(16'hdbe0,0);finish(0,0);
                    repeat(12)begin tick();check(!memory_valid && !response_valid && control_word==16'h037f && !interrupt_pending,"old restore cannot replace fresh CU state after INIT");end
                    if(!restore_full || restore_phase==3)begin v=restore_full ? restore_target_index : 0;inspect_physical();end
                    restore_cancels=restore_cancels+1;
                end
            end
            restore_flag_index=1;restore_mask_index=0;
            for(restore_iem=0;restore_iem<2;restore_iem=restore_iem+1)
            for(restore_full=0;restore_full<2;restore_full=restore_full+1)
            for(restore_odd=0;restore_odd<2;restore_odd=restore_odd+1)
            for(restore_phase=0;restore_phase<17;restore_phase=restore_phase+1)begin
                restore_byte_prepare();image[15:0]=restore_iem ? 16'h03ff : 16'h037f;image[21:16]=1;
                if(restore_phase<4)image[31:16]=image[31:16]|(restore_phase==0 ? 16'h8000 : restore_phase==1 ? 16'h0080 : restore_phase==2 ? 16'h8080 : 16'h0040);
                else if(restore_phase==4)image[75]=1;else image[91+restore_phase]=1;
                begin_context(restore_full ? 16'hdd20 : 16'hd920,restore_odd ? 20'hfffff : 20'h60000);limit=0;
                while(!response_valid && limit<3000)begin varied_tick();limit=limit+1;end
                check(bytes_done==14 && response_valid && response_code==1 && !memory_faulted && metadata===before_metadata,
                    "bounded unsupported restore stops after complete header without payload or metadata publication");
                finish(1,0);verify_pointers();v=0;inspect_physical();restore_rejections=restore_rejections+1;
            end
        end
    endtask
    reg [319:0] unnormal_special_vectors[0:16383];
    reg [79:0] special_original,special_source,special_expected;
    reg [15:0] special_code,special_cw;
    reg [1:0] special_tag,special_result_code;
    reg [5:0] special_flags;
    reg [3:0] special_cc,special_cc_mask;
    reg special_empty,special_pop;
    integer special_count,special_index,special_length,special_fault,special_boundary;
    integer special_faults=0,special_cancels=0;
    task special_prepare;
        begin
            fninit();fault_byte=-1;
            operand_operation(16'hdb28,20'hffffb,special_original,10,0,0);
            operand_operation(16'hd928,20'h10001,{64'd0,special_cw},2,0,0);
        end
    endtask
    task unnormal_special_bytes;
        begin
            if(!$value$plusargs("special=%s",path) || !$value$plusargs("count=%d",special_count))$fatal(1,"special fixtures missing");
            if(special_count<1 || special_count>16384)$fatal(1,"special count");
            $readmemh(path,unnormal_special_vectors,0,special_count-1);
            for(special_index=0;special_index<special_count;special_index=special_index+1)begin
                {special_original,special_code,special_source,special_cw,special_empty,special_expected,special_tag,
                 special_result_code,special_flags,special_pop,special_cc,special_cc_mask}=unnormal_special_vectors[special_index][291:0];
                check(!special_empty && !special_pop,"special memory fixture is arithmetic, no empty/pop");
                special_length=special_code[15:8]==8'hdc ? 8 : special_code[15:8]==8'hde ? 2 : 4;
                special_prepare();configure_operand(special_code,special_index%2==0 ? 20'h60000 : 20'hfffff,special_source,special_length,0);
                before_metadata=metadata;step_enable=1;memory_ready=1;limit=0;
                while(bytes_done<special_length-1 && limit<1000)begin tick();limit=limit+1;end
                check(bytes_done==special_length-1,"special exact prefix before final read byte");memory_ready=0;
                repeat(4)begin tick();check(memory_valid && !response_valid && metadata===before_metadata && response_exceptions==0,
                    "special held final byte cannot issue computation or publish metadata");end
                memory_ready=1;tick();check(bytes_done==special_length,"special accepts final read byte exactly once");
                step_enable=0;memory_ready=0;
                repeat(4)begin tick();check(!response_valid && metadata===before_metadata,
                    "special accepted final byte does not bypass paused packet retirement");end
                finish(special_result_code,1);numeric_monitor=0;
                check(stack_top==7 && tag_word===(16'h3fff|{special_tag,14'd0}),"special byte result tag and TOP");
                check(status_word[5:0]===special_flags && response_exceptions===special_flags && interrupt_pending===(special_result_code==2),
                    "special byte result flags and before-exception pending state");
                inspect_top(special_expected);
                // Four formats: abort/error at every packet byte boundary,
                // using a supported input selected for the active arithmetic corpus.
                if(EXACT_ZERO_PC_ONLY ? (special_index==0 || special_index==3 || special_index==6 || special_index==9) :
                   (special_index==5 || special_index==2885 || special_index==4325 || special_index==7205))begin
                    for(special_fault=0;special_fault<special_length;special_fault=special_fault+1)begin
                        special_prepare();fault_byte=special_fault;
                        operand_operation(special_code,20'hfffff,special_source,special_length,0,3);
                        check(memory_faulted && stack_top==7 && tag_word==(RAW_DENORMAL_ONLY ? 16'hbfff : 16'h3fff) && status_word[5:0]==0 && response_exceptions==0,
                            "special read fault cannot execute new special response");
                        prior_bytes=bytes_done;repeat(4)begin tick();check(!memory_valid && !response_valid && bytes_done==prior_bytes,
                            "special read fault never retries or completes late");end
                        special_faults=special_faults+1;
                    end
                    for(special_boundary=0;special_boundary<=special_length;special_boundary=special_boundary+1)begin
                        special_prepare();configure_operand(special_code,20'hfffff,special_source,special_length,0);
                        step_enable=1;memory_ready=1;limit=0;
                        while(bytes_done<special_boundary && limit<1000)begin tick();limit=limit+1;end
                        check(bytes_done==special_boundary,"special INIT exact byte boundary");memory_ready=0;prior_bytes=bytes_done;fninit();
                        memory_ready=1;repeat(16)begin tick();check(!memory_valid && !response_valid && bytes_done==prior_bytes &&
                            tag_word==16'hffff && !interrupt_pending,"cancelled special cannot issue stale computation or flags");end
                        special_cancels=special_cancels+1;
                    end
                end
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors missing");$readmemh(path,vectors);
        if(!$value$plusargs("physical=%s",path))$fatal(1,"physical missing");$readmemh(path,physical);
        if(!$value$plusargs("bases=%s",path))$fatal(1,"bases missing");$readmemh(path,bases);
        cold();
        if(UNNORMAL_SPECIAL_ONLY)begin
            unnormal_special_bytes();
            $display("PASS unnormal special bytes: %0d checks, %0d sequences, %0d commands, %0d faults, %0d cancellations",checks,special_count,cases,special_faults,special_cancels);$finish;
        end
        if(RESTORE_ONLY)begin
            restore_byte_controls();
            $display("PASS restore bytes: %0d checks, %0d normal, %0d faults, %0d cancellations, %0d rejections",checks,restore_normal,restore_faults,restore_cancels,restore_rejections);$finish;
        end
        if(FNSTENV_ONLY)begin
            fnstenv_byte_controls();
            $display("PASS FNSTENV bytes: %0d checks, %0d normal, %0d faults, %0d cancellations",checks,env_normal,env_faults,env_cancels);$finish;
        end
        for(v=0;v<32;v=v+1)begin
            quiet_image(v);begin_context(16'hdd20,bases[v]);transfer_all();metadata_match_image();inspect_physical();
            retain_pointers();
            begin_context(16'hd930,bases[v]^20'h10000);transfer_all();
            check(control_word===(image[15:0]|16'h003f),"FNSTENV masks only after all fourteen bytes");verify_pointers();
            image[15:0]=image[15:0]|16'h003f;
            begin_context(16'hdd30,bases[v]);transfer_all();
            check(control_word==16'h03ff && tag_word==16'hffff && stack_top==0 && (status_word&status_defined_mask)==0,"FNSAVE initializes after all ninety-four bytes");
            verify_pointers();inspect_physical();image=captured;
            begin_context(16'hdd20,bases[v]^20'h20000);transfer_all();metadata_match_image();inspect_physical();
            image[29:27]=image[29:27]+3'd2;image[47:32]=~image[47:32];image[63:48]=~image[63:48];
            begin_context(16'hd920,bases[v]);transfer_all();metadata_match_image();inspect_physical();
        end
        v=0;
        // Every fault byte in both directions/sizes, aligned and wrapping bases.
        for(b=0;b<2;b=b+1)for(f=0;f<2;f=f+1)for(n=0;n<2;n=n+1)
        for(i=0;i<(n ? 94 : 14);i=i+1)begin
            fninit();baseline();retain_pointers();fault_byte=i;
            begin_context(f ? (n ? 16'hdd20 : 16'hd920) : (n ? 16'hdd30 : 16'hd930),b ? 20'hfffff : 20'h10000);
            limit=0;while(!response_valid && limit<6000)begin varied_tick();limit=limit+1;end
            check(memory_faulted && response_valid && response_code==3,"byte error becomes sequencer backend-error response");
            check(bytes_done==i+1 && metadata===before_metadata,"fault aborts without post-save or restore publication");
            if(!loading)for(j=0;j<expected_bytes;j=j+1)
                check(memory[20'(base+j)]===(image[8*j +: 8] ^ (j<i ? 8'd0 : 8'hff)),"fault preserves only completed store prefix");
            finish(3,0);verify_pointers();
            request_valid=1;request_opcode=8'hd9;request_modrm=8'he8;inspect_valid=1;#1;
            check(!request_ready && !inspect_ready,"quarantine blocks numeric issue and RAM inspection");request_valid=0;inspect_valid=0;
            prior_bytes=bytes_done;repeat(4)begin tick();check(!memory_valid && bytes_done==prior_bytes,"no memory retry after error consumed");end
            fninit();verify_pointers();inspect_physical();fault_byte=-1;
        end
        // FNINIT cancels before/within memory and in the separate post-save state.
        for(f=0;f<2;f=f+1)for(k=0;k<4;k=k+1)begin
            fninit();baseline();retain_pointers();begin_context(f ? 16'hd920 : 16'hdd30,20'hfffff);
            step_enable=1;memory_ready=1;limit=0;
            if(k<3)begin
                prior_bytes=k==0 ? 0 : k==1 ? 1 : (f ? 13 : 93);
                while(bytes_done<prior_bytes && limit<3000)begin tick();limit=limit+1;end
            end else begin
                while((f ? !dut.core.restored_pointer_valid : dut.core.state!=27) && limit<3000)begin tick();limit=limit+1;end
            end
            check(limit<3000,"reached cancellation phase");
            fninit();verify_pointers();prior_bytes=bytes_done;repeat(3)begin tick();check(!memory_valid && bytes_done==prior_bytes,"cancel cannot publish stale transfer");end
        end
        // Fault capture must drain while numeric steps are paused; reporting waits.
        fninit();baseline();fault_byte=1;begin_context(16'hdd30,20'hfffff);
        step_enable=1;memory_ready=1;
        while(bytes_done<2)tick();step_enable=0;
        repeat(4)tick();
        check(memory_faulted && !response_valid && metadata===before_metadata,"paused fault quarantines without premature numeric report");
        finish(3,0);fninit();fault_byte=-1;
        // Final bytes alone cannot trigger architectural INIT during a pause.
        baseline();retain_pointers();begin_context(16'hdd30,20'hfffff);
        step_enable=1;memory_ready=1;
        while(bytes_done<94)tick();step_enable=0;
        repeat(4)tick();check(!response_valid && metadata===before_metadata,"final word response waits for enabled sequencing");
        fninit();verify_pointers();
        // Unsupported header stops after fourteen bytes without quarantine.
        fninit();baseline();image[22]=1;begin_context(16'hdd20,20'hfffff);
        limit=0;while(!response_valid && limit<3000)begin varied_tick();limit=limit+1;end
        check(bytes_done==14 && metadata===before_metadata,"header rejection before payload mutation");finish(1,0);check(!memory_faulted,"header rejection is not a memory fault");
        // Pending FNSTENV rejects before memory; pending FNSAVE still completes.
        fninit();quiet_image(0);image[15:0]=16'h03fe;image[31:16]=16'h0001;
        begin_context(16'hd920,20'h12345);transfer_all();image[31:16]=16'h8081;
        check(interrupt_pending && busy,"restored pending state");
        begin_context(16'hd930,20'hfffff);limit=0;
        while(!response_valid && limit<1000)begin varied_tick();limit=limit+1;end
        check(bytes_done==0 && interrupt_pending,"pending FNSTENV rejects before bytes");finish(1,0);
        begin_context(16'hdd30,20'hfffff);transfer_all();check(!interrupt_pending && !busy && control_word==16'h03ff,"pending FNSAVE initializes after completed store");
        // Numeric operand tests use the same shared byte backend.
        fninit();
        // Integer/real/BCD load and store formats, both popping and preserving.
        for(k=0;k<7;k=k+1)begin
            fninit();
            case(k)
                0:begin numeric_code=16'hdf00;store_code=16'hdf18;number=80'd7;numeric_length=2;end
                1:begin numeric_code=16'hdb00;store_code=16'hdb18;number=80'd7;numeric_length=4;end
                2:begin numeric_code=16'hdf28;store_code=16'hdf38;number=80'd7;numeric_length=8;end
                3:begin numeric_code=16'hd900;store_code=16'hd918;number=80'h40e00000;numeric_length=4;end
                4:begin numeric_code=16'hdd00;store_code=16'hdd18;number=80'h401c000000000000;numeric_length=8;end
                5:begin numeric_code=16'hdb28;store_code=16'hdb38;number=80'h4001e000000000000000;numeric_length=10;end
                default:begin numeric_code=16'hdf20;store_code=16'hdf30;number=80'd7;numeric_length=10;end
            endcase
            operand_operation(numeric_code,20'hfffff,number,numeric_length,0,0);
            check(stack_top==7,"numeric load pushes after complete operand");
            inspect_top(80'h4001e000000000000000);
            operand_operation(store_code,20'habcdf,number,numeric_length,1,0);
            check(stack_top==0 && tag_word==16'hffff,"store-pop retires only after complete output");
        end
        // Non-popping store and all four memory arithmetic input formats.
        fninit();operand_operation(16'hdf00,20'h10001,80'd7,2,0,0);
        operand_operation(16'hdf10,20'hfffff,80'd7,2,1,0);check(stack_top==7,"FIST preserves TOP");
        for(k=0;k<4;k=k+1)begin
            case(k)
                0:begin numeric_code=16'hde00;number=80'd1;numeric_length=2;end
                1:begin numeric_code=16'hda00;number=80'd1;numeric_length=4;end
                2:begin numeric_code=16'hd800;number=80'h3f800000;numeric_length=4;end
                default:begin numeric_code=16'hdc00;number=80'h3ff0000000000000;numeric_length=8;end
            endcase
            operand_operation(numeric_code,20'hfffff,number,numeric_length,0,0);
        end
        inspect_top(80'h4002b000000000000000); // 7+1+1+1+1 = 11
        operand_operation(16'hde18,20'h10000,80'd11,2,0,0);check(stack_top==0,"memory FICOMP pops after compare");
        // CU words: FLDCW, FNSTCW, FNSTSW on the same physical byte port.
        operand_operation(16'hd928,20'hfffff,80'h037f,2,0,0);check(control_word==16'h037f,"FLDCW assembled bytes");
        operand_operation(16'hd938,20'h12345,80'h037f,2,1,0);
        number={64'd0,status_word};operand_operation(16'hdd38,20'hfffff,number,2,1,0);
        // CU backend faults at either byte, even/odd/wrapped addresses. The
        // captured bank must not change or acquire invented x87 exceptions.
        for(f=0;f<3;f=f+1)for(b=0;b<2;b=b+1)for(i=0;i<2;i=i+1)begin
            fninit();fault_byte=-1;retain_pointers();
            number=f==0 ? 80'h037f : f==1 ? {64'd0,control_word} : {64'd0,status_word};
            numeric_code=f==0 ? 16'hd928 : f==1 ? 16'hd938 : 16'hdd38;
            fault_byte=i;operand_operation(numeric_code,b ? 20'hfffff : 20'h60000,number,2,f!=0,3);
            check(memory_faulted && !busy && !status_word[15] && control_word==prior_cu_control &&
                status_word[5:0]==0 && response_exceptions==0,"CU fault retains bank and clears transaction BUSY without x87 flag invention");
            verify_pointers();fault_byte=-1;
        end
        fninit();
        // Before-store invalid must suppress bytes/pop; after-store precision
        // must publish completed bytes and retire the pop even when unmasked.
        fninit();operand_operation(16'hd928,20'h10000,80'h03fe,2,0,0);
        operand_operation(16'hd900,20'hfffff,80'h71800000,4,0,0); // 2^100
        configure_operand(16'hdf18,20'h10001,0,0,1);finish(2,1);numeric_monitor=0;
        check(bytes_done==0 && stack_top==7 && response_exceptions==1 && interrupt_pending,"before-store invalid has no memory/pop");
        fninit();operand_operation(16'hd928,20'h10000,80'h03df,2,0,0);
        operand_operation(16'hd900,20'hfffff,80'h3fc00000,4,0,0); // 1.5
        operand_operation(16'hdf18,20'hfffff,80'd2,2,1,2);
        check(stack_top==0 && response_exceptions==32 && interrupt_pending,"after-store precision retires bytes and pop before completion");
        fninit();retain_pointers();configure_operand(16'hdf08,20'hfffff,0,0,0);
        finish(1,0);numeric_monitor=0;check(bytes_done==0,"unsupported encoding cannot access memory");verify_pointers();
        // Every byte fault in four numeric packet lengths, reads and pop stores.
        for(k=0;k<4;k=k+1)begin
            case(k)
                0:begin numeric_code=16'hdf00;store_code=16'hdf18;numeric_length=2;end
                1:begin numeric_code=16'hdb00;store_code=16'hdb18;numeric_length=4;end
                2:begin numeric_code=16'hdf28;store_code=16'hdf38;numeric_length=8;end
                default:begin numeric_code=16'hdb28;store_code=16'hdb38;numeric_length=10;end
            endcase
            for(f=0;f<2;f=f+1)for(i=0;i<numeric_length;i=i+1)begin
                fninit();fault_byte=-1;
                if(f)operand_operation(16'hdf00,20'h10000,80'd7,2,0,0);
                retain_pointers();prior_top=stack_top;prior_tags=tag_word;
                number=k==3 ? 80'h4001e000000000000000 : 80'd7;
                fault_byte=i;operand_operation(f ? store_code : numeric_code,20'hfffff,number,numeric_length,1'(f),3);
                check(memory_faulted && stack_top==prior_top && tag_word==prior_tags,"numeric fault cannot pop or publish tags");
                if(!f)verify_pointers();
                request_valid=1;request_opcode=8'hdf;request_modrm=0;inspect_valid=1;#1;
                check(!request_ready && !inspect_ready,"numeric fault quarantines commands/inspection");request_valid=0;inspect_valid=0;
                fninit();fault_byte=-1;
            end
        end
        // FNINIT at each byte boundary of a ten-byte read or popping store.
        for(f=0;f<2;f=f+1)for(i=0;i<=10;i=i+1)begin
            fninit();fault_byte=-1;
            if(f)operand_operation(16'hdf00,20'h10000,80'd7,2,0,0);
            configure_operand(f ? 16'hdb38 : 16'hdb28,20'hfffff,80'h4001e000000000000000,10,1'(f));
            step_enable=1;memory_ready=1;limit=0;
            while(bytes_done<i && limit<3000)begin tick();limit=limit+1;end
            check(bytes_done==i,"numeric cancel boundary");fninit();prior_bytes=bytes_done;
            repeat(4)begin tick();check(!memory_valid && bytes_done==prior_bytes,"no stale numeric access after FNINIT");end
            if(f)for(j=0;j<10;j=j+1)
                check(memory[20'(base+j)]===(numeric_data[8*j +: 8] ^ (j<i ? 8'd0 : 8'hff)),"cancel retains accepted numeric store prefix");
        end
        $display("PASS numeric memory: %0d checks, %0d commands",checks,cases);$finish;
    end
endmodule
