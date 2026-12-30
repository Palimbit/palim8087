// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module numeric_context_memory_tb;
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
    wire context_byte_valid,context_byte_write,context_faulted;
    reg context_byte_ready=0;
    wire [19:0] context_byte_address;
    wire [7:0] context_byte_write_data,context_byte_read_data;
    wire context_byte_error;
    palim8087_numeric_context_memory_slice dut(.*);
    reg [751:0] vectors[0:31];
    reg [639:0] physical[0:31];
    reg [19:0] bases[0:31];
    reg [7:0] memory[0:1048575];
    reg [751:0] image,captured;
    reg [1023:0] path;
    reg [19:0] base;
    reg loading,full,monitor=0;
    reg [31:0] rng=32'h8087c047;
    reg [101:0] before_metadata;
    reg [50:0] saved_pointers;
    reg [2:0] saved_pointer_mask;
    integer checks=0,cases=0,bytes_done=0,fault_byte=-1;
    integer v=0,i,j,k,f,n,b,limit,expected_bytes,prior_bytes;
    wire [101:0] metadata={status_word,control_word,tag_word,instruction_address,operand_address,instruction_opcode,pointer_defined_mask};
    assign context_byte_read_data=memory[context_byte_address];
    assign context_byte_error=fault_byte>=0 && bytes_done==fault_byte;
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"v=%0d state=%0d byte=%0d fault=%0d: %s",v,dut.core.state,bytes_done,fault_byte,why);end
    endtask
    task tick;
        begin @(posedge clk);#1;rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end
    endtask
    task varied_tick;
        begin step_enable=rng[0] || rng[2];context_byte_ready=rng[1] || rng[5];tick();end
    endtask
    always @(posedge clk)if(monitor && !initialize)begin
        if(!step_enable)check(!context_byte_valid,"paused byte publication");
        if(context_byte_valid)begin
            check(context_byte_address===20'(base+bytes_done),"context command base retained separately from saved numeric pointer");
            check(context_byte_write===!loading,"context direction retained");
            check(bytes_done<expected_bytes,"no duplicate/extra byte");
            if(!loading)check(context_byte_write_data===image[8*bytes_done +: 8],"saved context image exact");
            if(context_byte_ready)begin
                if(context_byte_write && !context_byte_error)memory[context_byte_address]=context_byte_write_data;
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
            check(response_valid && response_code==code && response_numeric==numeric && !response_memory_write,"completion classification");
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
        begin start(16'hdbe3,0);monitor=0;finish(0,0);check(!context_faulted && control_word==16'h03ff && tag_word==16'hffff,"FNINIT clears context quarantine");end
    endtask
    task cold;
        begin
            monitor=0;request_valid=0;inspect_valid=0;response_ready=0;initialize=1;pointer_power_initialize=1;tick();
            initialize=0;pointer_power_initialize=0;request_pointer_valid=0;step_enable=1;context_byte_ready=0;fault_byte=-1;
        end
    endtask
    task baseline;
        begin quiet_image(v);fault_byte=-1;begin_context(16'hdd20,20'h54321);transfer_all();metadata_match_image();end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors missing");$readmemh(path,vectors);
        if(!$value$plusargs("physical=%s",path))$fatal(1,"physical missing");$readmemh(path,physical);
        if(!$value$plusargs("bases=%s",path))$fatal(1,"bases missing");$readmemh(path,bases);
        cold();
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
            check(context_faulted && response_valid && response_code==3,"byte error becomes sequencer backend-error response");
            check(bytes_done==i+1 && metadata===before_metadata,"fault aborts without post-save or restore publication");
            if(!loading)for(j=0;j<expected_bytes;j=j+1)
                check(memory[20'(base+j)]===(image[8*j +: 8] ^ (j<i ? 8'd0 : 8'hff)),"fault preserves only completed store prefix");
            finish(3,0);verify_pointers();
            request_valid=1;request_opcode=8'hd9;request_modrm=8'he8;inspect_valid=1;#1;
            check(!request_ready && !inspect_ready,"quarantine blocks numeric issue and RAM inspection");request_valid=0;inspect_valid=0;
            prior_bytes=bytes_done;repeat(4)begin tick();check(!context_byte_valid && bytes_done==prior_bytes,"no memory retry after error consumed");end
            fninit();verify_pointers();inspect_physical();fault_byte=-1;
        end
        // FNINIT cancels before/within memory and in the separate post-save state.
        for(f=0;f<2;f=f+1)for(k=0;k<4;k=k+1)begin
            fninit();baseline();retain_pointers();begin_context(f ? 16'hd920 : 16'hdd30,20'hfffff);
            step_enable=1;context_byte_ready=1;limit=0;
            if(k<3)begin
                prior_bytes=k==0 ? 0 : k==1 ? 1 : (f ? 13 : 93);
                while(bytes_done<prior_bytes && limit<3000)begin tick();limit=limit+1;end
            end else begin
                while((f ? !dut.core.restored_pointer_valid : dut.core.state!=27) && limit<3000)begin tick();limit=limit+1;end
            end
            check(limit<3000,"reached cancellation phase");
            fninit();verify_pointers();prior_bytes=bytes_done;repeat(3)begin tick();check(!context_byte_valid && bytes_done==prior_bytes,"cancel cannot publish stale transfer");end
        end
        // Fault capture must drain while numeric steps are paused; reporting waits.
        fninit();baseline();fault_byte=1;begin_context(16'hdd30,20'hfffff);
        step_enable=1;context_byte_ready=1;
        while(bytes_done<2)tick();step_enable=0;
        repeat(4)tick();
        check(context_faulted && !response_valid && metadata===before_metadata,"paused fault quarantines without premature numeric report");
        finish(3,0);fninit();fault_byte=-1;
        // Final bytes alone cannot trigger architectural INIT during a pause.
        baseline();retain_pointers();begin_context(16'hdd30,20'hfffff);
        step_enable=1;context_byte_ready=1;
        while(bytes_done<94)tick();step_enable=0;
        repeat(4)tick();check(!response_valid && metadata===before_metadata,"final word response waits for enabled sequencing");
        fninit();verify_pointers();
        // Unsupported header stops after fourteen bytes without quarantine.
        fninit();baseline();image[22]=1;begin_context(16'hdd20,20'hfffff);
        limit=0;while(!response_valid && limit<3000)begin varied_tick();limit=limit+1;end
        check(bytes_done==14 && metadata===before_metadata,"header rejection before payload mutation");finish(1,0);check(!context_faulted,"header rejection is not a memory fault");
        // Pending FNSTENV rejects before memory; pending FNSAVE still completes.
        fninit();quiet_image(0);image[15:0]=16'h03fe;image[31:16]=16'h0001;
        begin_context(16'hd920,20'h12345);transfer_all();image[31:16]=16'h8081;
        check(interrupt_pending && busy,"restored pending state");
        begin_context(16'hd930,20'hfffff);limit=0;
        while(!response_valid && limit<1000)begin varied_tick();limit=limit+1;end
        check(bytes_done==0 && interrupt_pending,"pending FNSTENV rejects before bytes");finish(1,0);
        begin_context(16'hdd30,20'hfffff);transfer_all();check(!interrupt_pending && !busy && control_word==16'h03ff,"pending FNSAVE initializes after completed store");
        // Remasked pending saves through actual bytes: both IEM values and
        // all six isolated flags, with aligned and wrapped odd destinations.
        for(f=0;f<6;f=f+1)for(n=0;n<2;n=n+1)for(b=0;b<2;b=b+1)begin
            fninit();v=((f+n+b)&7)*4;quiet_image(v);
            image[15:0]=16'h0300|16'(63^(1<<f))|(n ? 16'h0080 : 16'h0000);
            image[31:16]=(image[31:16]&16'h7f00)|16'(1<<f);
            begin_context(16'hdd20,20'h12345);transfer_all();
            image[15:0]=n ? 16'h03ff : 16'h037f;
            start(16'hd928,{64'd0,image[15:0]});finish(0,0);
            check(interrupt_pending && status_word[5:0]==6'(1<<f),"byte-path remasking preserves pending flags");
            image[31:16]=status_word;retain_pointers();
            begin_context(16'hdd30,b ? 20'hfffff : 20'h60000);
            limit=0;
            while(bytes_done<93 && !response_valid && limit<6000)begin
                check(metadata===before_metadata,"remasked save keeps metadata before final byte");varied_tick();limit=limit+1;
            end
            check(bytes_done==93,"remasked pending save reaches final byte");
            step_enable=1;context_byte_ready=0;limit=0;
            while(!context_byte_valid && limit<100)begin tick();limit=limit+1;end
            check(context_byte_valid,"last byte offered before acknowledgement");
            repeat(4)begin tick();check(bytes_done==93 && metadata===before_metadata && !response_valid,"no INIT/IR clear on last-byte offer without ack");end
            context_byte_ready=1;tick();context_byte_ready=0;step_enable=0;
            check(bytes_done==94,"one final byte acknowledgement");
            repeat(4)begin tick();check(metadata===before_metadata && !response_valid,"byte save INIT waits for enabled retirement");end
            for(j=0;j<94;j=j+1)check(memory[20'(base+j)]===image[8*j +: 8],"complete remasked save bytes exact");
            finish(0,0);verify_pointers();
            check(!interrupt_pending && !busy && !interrupt_pin && control_word==16'h03ff && tag_word==16'hffff,"byte save initializes only after final acknowledged byte");
            inspect_physical();
        end
        // Failed remasked saves retain old state; no partial-write rollback or
        // post-save INIT. Include environment, first payload and final byte.
        for(n=0;n<4;n=n+1)for(b=0;b<2;b=b+1)begin
            fninit();v=0;quiet_image(0);image[15:0]=16'h03fe;image[31:16]=1;
            begin_context(16'hdd20,20'h12345);transfer_all();
            start(16'hd928,80'h03ff);finish(0,0);image[15:0]=16'h03ff;image[31:16]=status_word;
            retain_pointers();begin_context(16'hdd30,b ? 20'hfffff : 20'h60000);
            fault_byte=n==0 ? 0 : n==1 ? 13 : n==2 ? 14 : 93;
            limit=0;while(!response_valid && limit<6000)begin varied_tick();limit=limit+1;end
            check(response_valid && bytes_done==fault_byte+1 && context_faulted,"remasked save fault reports exact byte and quarantines");
            check(metadata===before_metadata && interrupt_pending,"failed remasked save cannot initialize or clear IR");
            for(j=0;j<94;j=j+1)check(memory[20'(base+j)]===(j<fault_byte ? image[8*j +: 8] : image[8*j +: 8]^8'hff),"failed remasked save commits only accepted prefix");
            finish(3,0);verify_pointers();fninit();fault_byte=-1;
            check(!context_faulted && !interrupt_pending,"FNINIT recovers failed remasked save");
        end
        // Ordinary numeric/CU traffic retains its normalized interface.
        request_pointer_valid=1;request_instruction_address=20'habcde;request_operand_address=20'h13579;
        start(16'hd900,80'h3f800000);finish(0,1);
        check(stack_top==7 && instruction_address==20'habcde && operand_address==20'h13579 && pointer_defined_mask==7,"numeric load after byte-context completion");
        start(16'hd8c0,0);finish(0,1);retain_pointers();start(16'hd938,0);finish(0,0);verify_pointers();
        $display("PASS numeric context memory: %0d checks, %0d context cases",checks,cases);$finish;
    end
endmodule
