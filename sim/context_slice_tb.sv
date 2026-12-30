// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_slice_tb;
    wire context_next_write_valid;
    wire context_after_next_write_valid;
    wire [15:0] context_after_next_write_data;
    wire [15:0] context_next_write_data;
    reg clk=0,initialize=1,step_enable=1;
    reg command_commit=0;
    wire command_ready;
    reg [7:0] opcode=0,modrm=0;
    reg [15:0] operand_word=0;
    reg cpu_waiting=0;
    wire command_supported,memory_read,memory_write;
    wire [15:0] store_word,store_defined_mask;
    reg payload_valid=0,payload_write=0;
    wire payload_ready,payload_response_valid,payload_response_error;
    reg [2:0] payload_slot=0,payload_limb=0;
    reg [15:0] payload_data=0;
    reg payload_response_ready=0;
    wire [15:0] payload_response_data;
    reg neu_valid=0,neu_tag_write=0,neu_top_write=0,neu_busy_set=0,neu_busy_clear=0;
    wire neu_ready;
    reg [2:0] neu_tag_index=0,neu_top_next=0;
    reg [1:0] neu_tag_data=0;
    reg [5:0] neu_exception_set=0;
    reg [3:0] neu_condition_write_mask=0,neu_condition_invalidate_mask=0,neu_condition_data=0,neu_condition_unknown_mask=0;
    reg context_request_valid=0,context_request_load=0,context_request_full=0;
    wire context_request_ready;
    reg [19:0] context_instruction_address=0,context_operand_address=0;
    reg [10:0] context_instruction_opcode=0;
    reg [3:0] context_condition_mask=0;
    wire context_memory_write_valid,context_memory_read_ready;
    reg context_memory_write_ready=0,context_memory_read_valid=0;
    wire [15:0] context_memory_write_data;
    wire [5:0] context_memory_word_index;
    reg [15:0] context_memory_read_data=0;
    wire context_response_valid,context_response_error,context_response_rejected;
    reg context_response_ready=0;
    wire context_working,context_save_committed,context_full,restored_pointer_valid;
    wire context_faulted;
    wire [19:0] restored_instruction_address,restored_operand_address;
    wire [10:0] restored_instruction_opcode;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    wire execution_active;
    wire context_byte_valid,context_byte_write;
    wire [19:0] context_byte_address;
    wire [7:0] context_byte_write_data;
    wire context_byte_ready=1'b0,context_byte_error=1'b0;
    wire [7:0] context_byte_read_data=8'd0;
    wire [19:0] context_memory_base=20'd0;
    palim8087_context_slice dut(.*);
    reg [751:0] vectors [0:255];
    reg [639:0] physical [0:255];
    reg [1023:0] path;
    reg [751:0] image;
    reg [31:0] rng=32'h80871494;
    reg accepted;
    reg [63:0] snapshot;
    reg [15:0] snapshot_mask;
    integer checks=0,pointer_events=0,save_events=0,ram_writes=0;
    integer v=0,i,j,k,n,limit,prior_writes,prior_pointers,prior_saves;
    task check(input reg ok,input string why);
        begin checks=checks+1;if (!ok) $fatal(1,"case %0d: %s",v,why);end
    endtask
    task tick;
        begin #2;clk=1;#2;clk=0;rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};#1;end
    endtask
    always @(posedge clk) if (!initialize) begin
        if (restored_pointer_valid) begin
            pointer_events=pointer_events+1;
            check(restored_instruction_address==={image[79:76],image[63:48]} &&
                  restored_operand_address==={image[111:108],image[95:80]} &&
                  restored_instruction_opcode===image[74:64],"pointer event accompanies the exact restored image");
        end
        if (context_save_committed) begin
            save_events=save_events+1;
            check(context_memory_write_valid && context_memory_write_ready &&
                  context_memory_word_index==(context_full ? 46 : 6),"one save event only on accepted final word");
        end
        if (dut.engine_register_valid && dut.bank_payload_ready && dut.engine_register_write) ram_writes=ram_writes+1;
    end
    function [15:0] defined(input [3:0] cc);
        defined=16'hb8bf|{1'b0,cc[3],3'b0,cc[2:0],8'b0};
    endfunction
    task quiet_image(input integer vector_index);
        begin
            image=vectors[vector_index];image[15:0]=image[15:0]|16'h003f;
            image[31:16]=image[31:16]&16'h7f3f;
        end
    endtask
    task payload(input reg wr,input integer index,input [15:0] value);
        begin
            step_enable=1;payload_valid=1;payload_write=wr;payload_slot=3'(index/5);payload_limb=3'(index%5);
            payload_data=value;payload_response_ready=0;#1;check(payload_ready,"idle payload ready");tick();payload_valid=0;
            check(payload_response_valid && !payload_response_error && payload_response_data===value,"exact physical RAM payload");
            payload_response_ready=1;tick();payload_response_ready=0;
        end
    endtask
    task seed(input reg invert);
        begin for (j=0;j<40;j=j+1) payload(1,j,physical[v][16*j +: 16]^(invert ? 16'hffff : 16'h0000));end
    endtask
    task inspect_payload(input reg invert);
        begin for (j=0;j<40;j=j+1) payload(0,j,physical[v][16*j +: 16]^(invert ? 16'hffff : 16'h0000));end
    endtask
    task start(input reg load_image,input reg full);
        begin
            context_request_load=load_image;context_request_full=full;context_request_valid=1;step_enable=1;
            context_instruction_address={image[79:76],image[63:48]};context_operand_address={image[111:108],image[95:80]};
            context_instruction_opcode=image[74:64];context_condition_mask=4'(v);#1;
            check(context_request_ready,"clean context owner accepted");tick();context_request_valid=0;
            context_instruction_address=~context_instruction_address;context_operand_address=~context_operand_address;
            context_instruction_opcode=~context_instruction_opcode;context_condition_mask=~4'(v);
            check(context_working && !context_request_ready,"context lease holds through completion");
        end
    endtask
    task competitors(input reg enable);
        begin
            command_commit=enable;opcode=8'hd9;modrm=8'h28;operand_word=0;
            neu_valid=enable;neu_tag_write=enable;neu_top_write=enable;neu_top_next=7;neu_tag_data=0;
            neu_busy_set=enable;neu_exception_set=enable ? 6'd63 : 6'd0;
            payload_valid=enable;payload_write=1;payload_slot=0;payload_limb=0;payload_data=16'hffff;
            #1;if (enable) check(!command_ready && !neu_ready && !payload_ready,"context ownership excludes competing mutations");
        end
    endtask
    task input_words(input integer count);
        begin
            i=0;limit=0;
            while (i<count && limit<2000) begin
                step_enable=rng[0] || rng[3];context_memory_read_valid=rng[1] || rng[4];
                context_memory_read_data=image[i*16 +: 16];#1;
                accepted=context_memory_read_valid && context_memory_read_ready;
                if (context_memory_read_ready) check(context_memory_word_index==i,"input word sequence");
                tick();if (accepted) i=i+1;limit=limit+1;
            end
            check(i==count,"all requested words accepted");context_memory_read_valid=0;step_enable=1;
        end
    endtask
    task finish(input reg rejected);
        begin
            step_enable=1;context_memory_write_ready=0;context_memory_read_valid=0;limit=0;
            while (!context_response_valid && limit<1000) begin tick();limit=limit+1;end
            check(context_response_valid && context_response_rejected==rejected && context_response_error==rejected,"exact completion classification");
            repeat (3) begin tick();check(context_working && context_response_valid,"held response retains ownership");end
            competitors(0);step_enable=0;context_response_ready=1;tick();context_response_ready=0;
            check(!context_response_valid && !context_working && !context_faulted,"completion drains exactly once during pause");step_enable=1;
        end
    endtask
    task verify_metadata;
        begin
            check(control_word===image[15:0] && status_word===image[31:16] && tag_word===image[47:32],"all architectural metadata published together");
            check(status_defined_mask===defined(4'(v)) && !busy && !interrupt_pending && !interrupt_pin,"saved qualification and quiet state");
        end
    endtask
    task load_context(input reg full);
        begin
            prior_pointers=pointer_events;prior_writes=ram_writes;prior_saves=save_events;
            start(1,full);competitors(1);input_words(full ? 47 : 7);finish(0);verify_metadata();
            check(pointer_events==prior_pointers+1 && ram_writes==prior_writes+(full ? 40 : 0) && save_events==prior_saves,"one restore, exact payload writes");
        end
    endtask
    task save_context(input reg full);
        begin
            prior_pointers=pointer_events;prior_writes=ram_writes;prior_saves=save_events;
            snapshot={control_word,status_word,tag_word,status_defined_mask};
            start(0,full);competitors(1);i=0;limit=0;
            while (!context_response_valid && limit<2000) begin
                step_enable=rng[0] || rng[2];context_memory_write_ready=rng[1] || rng[5];#1;
                accepted=context_memory_write_valid && context_memory_write_ready;
                if (context_memory_write_valid) check(context_memory_word_index==i && context_memory_write_data===image[i*16 +: 16],"complete snapshot, logical order and request-time pointers");
                check({control_word,status_word,tag_word,status_defined_mask}===snapshot,"snapshot save does not invent architectural side effects");
                tick();if (accepted) i=i+1;limit=limit+1;
            end
            check(i==(full ? 47 : 7),"snapshot exact length");finish(0);
            check(save_events==prior_saves+1 && pointer_events==prior_pointers && ram_writes==prior_writes,"snapshot never restores or writes RAM");
        end
    endtask
    initial begin
        if (!$value$plusargs("vectors=%s",path)) $fatal(1,"missing vectors");$readmemh(path,vectors);
        if (!$value$plusargs("physical=%s",path)) $fatal(1,"missing physical");$readmemh(path,physical);
        tick();initialize=0;
        for (v=0;v<256;v=v+1) begin
            quiet_image(v);seed(1);load_context(1);inspect_payload(0);save_context(1);
            image[29:27]=image[29:27]+3'd3;image[47:32]=~image[47:32];
            load_context(0);inspect_payload(0);save_context(0);
        end
        v=0;quiet_image(0);load_context(1);
        // Both 14/94-byte requests reject before payload input/RAM mutation.
        for (k=0;k<39;k=k+1) begin
            quiet_image(0);
            if (k>=26) begin
                if (k==38) image[75]=1;else image[96+k-26]=1;
            end else if (k%13<7) image[31:16]=image[31:16]|16'((((k%13+1)&1)<<15)|(((k%13+1)&2)<<6)|(((k%13+1)&4)<<4));
            else begin image[31:16]=(image[31:16]&16'h7f7f)|16'h8080;image[21:16]=0;end
            image[29:27]=3'(k);image[47:32]=16'(k*1234);
            snapshot={control_word,status_word,tag_word,status_defined_mask};prior_writes=ram_writes;prior_pointers=pointer_events;
            start(1,(k&1)!=0);input_words(7);context_memory_read_valid=1;context_memory_read_data=16'hffff;#1;
            check(!context_memory_read_ready,"no eighth word before rejection");finish(1);
            check({control_word,status_word,tag_word,status_defined_mask}===snapshot && ram_writes==prior_writes && pointer_events==prior_pointers,"rejection preserves entire old context");inspect_payload(0);
        end
        // A running old NEU owns its state until it clears BUSY. Do not freeze
        // that work under a context lease; its existing events must still flow.
        quiet_image(0);context_request_valid=1;context_request_load=1;context_request_full=0;context_condition_mask=0;
        neu_valid=1;neu_busy_set=1;#1;check(!context_request_ready && neu_ready,"old NEU event wins lease acquisition");tick();
        neu_valid=0;neu_busy_set=0;#1;check(busy && !context_request_ready && !context_working,"busy old owner blocks snapshot or restore");
        repeat (3) tick();neu_valid=1;neu_busy_clear=1;tick();neu_valid=0;neu_busy_clear=0;#1;
        check(context_request_ready && !busy,"context admitted after NEU completion");tick();context_request_valid=0;input_words(7);finish(0);verify_metadata();
        // Hold an old inspection reply: context must wait, including a paused
        // service drain, before acquiring the RAM port.
        quiet_image(0);payload_valid=1;payload_write=0;payload_slot=0;payload_limb=0;payload_response_ready=0;tick();payload_valid=0;
        context_request_valid=1;context_request_load=1;context_request_full=0;context_condition_mask=0;#1;
        check(!context_request_ready && payload_response_valid,"old payload reply blocks context lease");
        step_enable=0;payload_response_ready=1;tick();payload_response_ready=0;
        check(!context_request_ready && !context_working && !payload_response_valid,"paused reply drain does not grant lease");
        step_enable=1;#1;check(context_request_ready,"lease after old reply drained");tick();context_request_valid=0;input_words(7);finish(0);verify_metadata();
        // FNINIT cancels every transport phase, including an outstanding RAM
        // write reply, queued metadata and a held completion report.
        for (n=1;n<=10;n=n+1) begin
            quiet_image(0);
            if (n>=5 && n<=8 || n==10) begin
                start(1,1);if (n==10) input_words(7);else if (n!=5) input_words(47);
            end else start(0,n!=1);
            context_memory_write_ready=1;limit=0;
            // With an available RAM port, SAVE_REQUEST is bypassed. Cancel
            // the new coincident word-commit/RAM-request boundary instead;
            // the standalone randomized-port bench covers its stalled fallback.
            while ((n==2 ? !dut.word_backend.transfer.advance_save : dut.word_backend.transfer.state!=n) && limit<1000) begin tick();limit=limit+1;end
            check(n==2 ? dut.word_backend.transfer.advance_save : dut.word_backend.transfer.state==n,"reach FNINIT cancellation phase");prior_pointers=pointer_events;
            opcode=8'hdb;modrm=8'he3;command_commit=1;#1;check(command_ready,"FNINIT overtakes context owner");tick();command_commit=0;context_memory_write_ready=0;
            check(!context_working && !context_response_valid && !payload_response_valid && pointer_events==prior_pointers,"FNINIT cancels transport without stale publication");
            check(control_word==16'h03ff && tag_word==16'hffff && stack_top==0 && !busy,"FNINIT architectural reset");
        end
        // A backend failure after payload writes begin is not a rollback.
        // Keep the old metadata inaccessible until explicit initialization.
        quiet_image(0);load_context(1);image[127:112]=~image[127:112];
        start(1,1);input_words(47);limit=0;
        while (dut.word_backend.transfer.state!=7 && limit<1000) begin tick();limit=limit+1;end
        check(dut.word_backend.transfer.state==7,"reach injected backend write failure");prior_pointers=pointer_events;
        force dut.bank_response_error=1'b1;tick();release dut.bank_response_error;
        check(context_response_valid && context_response_error && !context_response_rejected,"backend error distinct from unsupported header");
        tick();check(context_faulted && pointer_events==prior_pointers,"backend error never publishes metadata");
        context_response_ready=1;tick();context_response_ready=0;
        context_request_valid=1;#1;check(!context_request_ready,"fault alone blocks a new context");context_request_valid=0;
        neu_valid=1;#1;check(!neu_ready,"fault alone blocks NEU access");neu_valid=0;
        payload_valid=1;#1;check(!payload_ready,"fault alone blocks payload access");payload_valid=0;
        opcode=8'hd9;modrm=8'h28;command_commit=1;#1;check(!command_ready,"fault alone blocks ordinary CU commands");command_commit=0;
        context_request_valid=1;neu_valid=1;payload_valid=1;command_commit=1;opcode=8'hd9;modrm=8'h28;#1;
        check(!context_working && context_faulted && !context_request_ready && !neu_ready && !payload_ready && !command_ready,"fault quarantines partial payload from every client");
        repeat (3) tick();
        opcode=8'hdb;modrm=8'he3;#1;check(command_ready,"FNINIT permitted while faulted");tick();
        context_request_valid=0;neu_valid=0;payload_valid=0;command_commit=0;
        check(!context_faulted && tag_word==16'hffff && control_word==16'h03ff,"FNINIT releases quarantine with empty stack");
        // Global initialization also cancels a paused header without waiting
        // for the service step or for the competing ordinary command.
        quiet_image(0);start(1,1);input_words(7);step_enable=0;initialize=1;#1;
        check(!context_memory_read_ready && !context_memory_write_valid && !context_response_valid && !restored_pointer_valid,"global reset suppresses all context publication");
        tick();initialize=0;step_enable=1;
        check(!context_working && !context_faulted && tag_word==16'hffff && stack_top==0,"paused global initialization cancels ownership");
        $display("PASS context slice: %0d checks",checks);$finish;
    end
    initial begin #10000000;$fatal(1,"context slice watchdog");end
endmodule
