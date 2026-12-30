// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_publish_tb;
    reg clk=0,initialize=1,step_enable=1;
    reg command_commit=0;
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
    reg context_restore_valid=0;
    wire context_restore_ready,context_restore_supported;
    reg [15:0] context_control=0,context_status=0,context_tags=0;
    reg [3:0] context_condition_mask=0;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    wire execution_active;
    palim8087_serial_control_slice dut(.*);
    integer checks=0,top,tags,cw,flags,masks,variant,k,index;
    reg allowed,expected_pending;
    reg [15:0] expected_status;
    reg [63:0] before_state;
    reg [15:0] before_mask;
    reg [15:0] expected_payload [0:39];
    task tick;
        begin #2;clk=1;#2;clk=0;#1;end
    endtask
    task check(input reg ok,input string why);
        begin checks=checks+1;if (!ok) $fatal(1,"%s (check %0d)",why,checks);end
    endtask
    function [15:0] sw(input integer t,input integer cc,input integer f);
        sw=16'((t<<11)|((cc&8)<<11)|((cc&7)<<8)|f);
    endfunction
    function [15:0] defined(input [3:0] cc);
        defined=16'hb8bf|{1'b0,cc[3],3'b0,cc[2:0],8'b0};
    endfunction
    task verify_context;
        begin
            expected_pending=0;
            for(index=0;index<6;index=index+1) if(context_status[index] && !context_control[index]) expected_pending=1;
            expected_status=(context_status&16'h7f7f)|(expected_pending ? 16'h8080 : 16'h0000);
            check(control_word===context_control && status_word===expected_status,"CW/SW publication and restored exception reaction");
            check(stack_top===context_status[13:11] && tag_word===context_tags,"TOP and all physical tags in same edge");
            check(status_defined_mask===defined(context_condition_mask),"restore raw CC independently of qualification");
            check(!execution_active && busy==expected_pending && interrupt_pending==expected_pending &&
                interrupt_pin==(expected_pending && (!context_control[7] || cpu_waiting)),"pending restore is not active NEU execution");
        end
    endtask
    task publish;
        begin context_restore_valid=1;#1;check(context_restore_ready && context_restore_supported,"restore admitted");tick();verify_context();context_restore_valid=0;end
    endtask
    task payload(input reg wr,input integer location);
        begin
            payload_valid=1;payload_write=wr;payload_slot=3'(location/5);payload_limb=3'(location%5);
            payload_data=expected_payload[location];payload_response_ready=0;#1;
            check(payload_ready,"payload accepted");tick();payload_valid=0;
            check(payload_response_valid && !payload_response_error && payload_response_data===expected_payload[location],"payload retained exactly");
            payload_response_ready=1;tick();payload_response_ready=0;
        end
    endtask
    initial begin
        tick();initialize=0;
        for (index=0;index<40;index=index+1) begin expected_payload[index]=16'(16'h7319+index*17);payload(1,index);end
        context_control=16'h03ff;
        // Every physical tag word at every TOP. Empty/special/zero tags must
        // never rewrite, rotate or reclassify any of the payload cells.
        for (top=0;top<8;top=top+1) begin
            context_restore_valid=1;
            for (tags=0;tags<65536;tags=tags+1) begin
                context_status=sw(top,tags&15,tags&63);context_tags=16'(tags);context_condition_mask=4'(tags>>12);
                #1;check(context_restore_ready && context_restore_supported,"tag/TOP image admitted");tick();verify_context();
            end
            context_restore_valid=0;
            for (index=0;index<40;index=index+1) payload(0,index);
        end
        // All CW values including reserved readback, qualified separately by
        // the existing CW defined mask. Zero flags permits any exception masks.
        context_restore_valid=1;
        for (cw=0;cw<65536;cw=cw+1) begin
            context_control=16'(cw);context_status=sw(cw&7,(cw>>8)&15,0);
            context_tags=16'(~cw);context_condition_mask=4'(cw>>4);#1;
            check(context_restore_supported,"all CW encodings with quiet SW admitted");tick();verify_context();
        end
        // Independent admission matrix: idle headers react to live flags;
        // B=IR=1 headers require live unmasked flags. Other bit combinations
        // and reserved SW6 remain outside original-chip qualification.
        neu_valid=1;neu_tag_write=1;neu_top_write=1;neu_top_next=7;
        neu_tag_index=7;neu_tag_data=0;neu_exception_set=63;neu_busy_set=1;
        for (flags=0;flags<64;flags=flags+1) for (masks=0;masks<64;masks=masks+1)
            for (variant=0;variant<16;variant=variant+1) begin
                context_control=16'h0300|16'(masks)|((variant&8)!=0 ? 16'h0080 : 16'h0000);
                context_status=sw(variant&7,10,flags)|((variant&1)!=0 ? 16'h8000 : 16'h0000)|
                    ((variant&2)!=0 ? 16'h0080 : 16'h0000)|((variant&4)!=0 ? 16'h0040 : 16'h0000);
                context_tags=16'h6c39 ^ 16'(variant) ^ 16'(flags<<8) ^ 16'(masks<<2);context_condition_mask=5;
                expected_pending=0;
                for (k=0;k<6;k=k+1) if (((flags>>k)&1)!=0 && ((masks>>k)&1)==0) expected_pending=1;
                allowed=(variant&4)==0 && ((variant&3)==0 || ((variant&3)==3 && expected_pending));
                before_state={control_word,status_word,tag_word,13'b0,stack_top};before_mask=status_defined_mask;
                #1;check(context_restore_supported===allowed && context_restore_ready && !neu_ready && !payload_ready,"admission and restore priority over NEU");
                tick();
                if (allowed) verify_context();
                else check({control_word,status_word,tag_word,13'b0,stack_top}===before_state && status_defined_mask===before_mask,"rejected image changes no architectural field");
            end
        context_restore_valid=0;neu_valid=0;neu_tag_write=0;neu_top_write=0;neu_exception_set=0;neu_busy_set=0;
        context_control=16'h13ff;context_status=sw(5,13,2);context_tags=16'h1b1b;context_condition_mask=9;
        // In-flight reply must drain before publication; paused service drain
        // cannot accidentally publish the waiting environment on that edge.
        payload_valid=1;payload_write=0;payload_slot=0;payload_limb=0;payload_response_ready=0;tick();payload_valid=0;
        before_state={control_word,status_word,tag_word,13'b0,stack_top};
        context_restore_valid=1;#1;check(!context_restore_ready && payload_response_valid,"pending payload reply blocks restore");
        repeat (3) begin tick();check({control_word,status_word,tag_word,13'b0,stack_top}===before_state,"held reply leaves metadata intact");end
        step_enable=0;payload_response_ready=1;tick();payload_response_ready=0;
        check(!payload_response_valid && !context_restore_ready && {control_word,status_word,tag_word,13'b0,stack_top}===before_state,"paused reply drains without restore");
        step_enable=1;#1;check(context_restore_ready,"ready after paused reply drain");tick();verify_context();context_restore_valid=0;
        // New payload and NEU events lose to metadata publication, no RAM write.
        payload_valid=1;payload_write=1;payload_slot=0;payload_limb=0;payload_data=16'hffff;
        neu_valid=1;neu_tag_write=1;context_restore_valid=1;#1;
        check(!payload_ready && !neu_ready,"restore excludes same-edge payload and NEU commits");tick();verify_context();
        payload_valid=0;neu_valid=0;neu_tag_write=0;context_restore_valid=0;payload(0,0);
        // Decoded CU commands take priority; held restore commits next edge.
        context_restore_valid=1;opcode=8'hd9;modrm=8'hf7;command_commit=1;#1;
        check(!context_restore_ready,"CU blocks metadata publication");tick();
        check(stack_top==6 && tag_word==context_tags,"FINCSTP only, no competing restore");
        command_commit=0;tick();verify_context();context_restore_valid=0;
        // Explicit restore replacement clears an old pending request and old
        // knowledge. This is a normalized event after the NEU is quiesced.
        neu_valid=1;neu_exception_set=4;neu_busy_set=1;operand_word=16'h033b;
        opcode=8'hd9;modrm=8'h28;command_commit=1;tick();command_commit=0;tick();neu_valid=0;neu_exception_set=0;neu_busy_set=0;
        check(interrupt_pending && busy,"old pending state established");publish();
        // INIT takes priority even when paused, preserves payload cells.
        context_restore_valid=1;initialize=1;step_enable=0;tick();
        check(control_word==16'h03ff && tag_word==16'hffff && stack_top==0 && status_defined_mask==16'hb8bf,"paused INIT wins restore");
        initialize=0;step_enable=1;context_restore_valid=0;
        for (index=0;index<40;index=index+1) payload(0,index);
        $display("PASS context publication: %0d checks",checks);$finish;
    end
    initial begin #10000000;$fatal(1,"context publication watchdog");end
endmodule
