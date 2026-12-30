// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fyl2x_numeric_slice_tb #(parameter bit ENABLED=1, FPATAN=0, LOG_ZERO=0, LOG_GENERAL=0,
    FPATAN_PC64_GAP33=0, FPATAN_SUB33=0, FPATAN_PC64_TABLE=0, FPATAN_PC64_GAP31=0, FPATAN_PC64_GENERAL=0, FPATAN_PC64_FIRST_ROTATION=0, FPATAN_PC64_D14=0, FPATAN_PC64_VECTORING=0, FPATAN_NO_ROTATION=0, FPATAN_ZERO_Y=0, FPATAN_SIGNED=0, FPATAN_RAW_SPECIAL=0);
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0,cpu_waiting=0;
    reg [7:0] request_opcode,request_modrm;
    reg [79:0] request_data;
    wire request_ready,response_valid,response_numeric;
    wire [1:0] response_code;
    wire [15:0] response_word,response_defined_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    wire response_cycles_saturated,response_memory_write;
    wire [79:0] response_memory_data;
    wire [3:0] response_memory_bytes;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    reg inspect_valid=0,inspect_response_ready=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    reg [2:0] inspect_slot,inspect_limb;
    wire [15:0] inspect_response_data;
    wire pointer_power_initialize=initialize;
    reg request_pointer_valid=1;
    reg [19:0] request_instruction_address=20'h30000,request_operand_address=20'h52310;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire [2:0] pointer_defined_mask;
    wire context_memory_write_valid,context_memory_read_ready,context_faulted;
    wire context_next_write_valid,context_after_next_write_valid;
    wire [15:0] context_memory_write_data,context_next_write_data,context_after_next_write_data;
    wire [5:0] context_memory_word_index;
    wire context_memory_write_ready=1'b0,context_memory_read_valid=1'b0;
    wire [15:0] context_memory_read_data=16'd0;
    wire context_byte_valid,context_byte_write;
    wire [19:0] context_byte_address;
    wire [7:0] context_byte_write_data;
    wire context_byte_ready=1'b0,context_byte_error=1'b0;
    wire [7:0] context_byte_read_data=8'd0;

    reg one_plus;
    wire [15:0] binary_opcode = FPATAN ? 16'hd9f3 : one_plus ? 16'hd9f9 : 16'hd9f1;
    localparam [4:0] COMPUTE_STATE = FPATAN ? 5'd9 : 5'd31;
    palim8087_numeric_slice #(.EXPERIMENTAL_LOGARITHM(ENABLED && !FPATAN),
        .EXPERIMENTAL_FPATAN_TINY(ENABLED && FPATAN),
        .EXPERIMENTAL_FPATAN_PC64_GAP33(ENABLED && FPATAN_PC64_GAP33),
        .EXPERIMENTAL_FPATAN_SUB33(ENABLED && FPATAN_SUB33),
        .EXPERIMENTAL_FPATAN_PC64_TABLE(ENABLED && FPATAN_PC64_TABLE),
        .EXPERIMENTAL_FPATAN_PC64_GAP31(ENABLED && FPATAN_PC64_GAP31),
        .EXPERIMENTAL_FPATAN_PC64_GENERAL(ENABLED && FPATAN_PC64_GENERAL),
        .EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION(ENABLED && FPATAN_PC64_FIRST_ROTATION),
        .EXPERIMENTAL_FPATAN_PC64_D14(ENABLED && FPATAN_PC64_D14),
        .EXPERIMENTAL_FPATAN_PC64_VECTORING(ENABLED && FPATAN_PC64_VECTORING),
        .EXPERIMENTAL_FPATAN_NO_ROTATION(ENABLED && FPATAN_NO_ROTATION),
        .EXPERIMENTAL_FPATAN_ZERO_Y(ENABLED && FPATAN_ZERO_Y),
        .EXPERIMENTAL_FPATAN_SIGNED(ENABLED && FPATAN_SIGNED),
        .EXPERIMENTAL_FPATAN_RAW_SPECIAL(ENABLED && FPATAN_RAW_SPECIAL)) dut(.*);

    localparam integer MAX_VECTORS=65536;
    reg [268:0] vectors[0:MAX_VECTORS-1];
    reg [4095:0] path;
    reg [79:0] operand_x,operand_y,result,inspected;
    reg [15:0] cw,expected_tags;
    reg [2:0] initial_top,before_top,after_top;
    reg [1:0] result_tag;
    reg [5:0] flags;
    reg rejected,monitor=0,reloaded;
    reg [19:0] saved_dp,requested_ip;
    integer count,which,checks=0,attempt,part,writes=0;

    task tick;
        @(posedge clk); #1;
    endtask

    task check(input logic ok, input string what);
        checks=checks+1;
        if(ok!==1'b1)$fatal(1,"case %0d, state %0d, %s",which,dut.state,what);
    endtask

    always @(posedge clk)
        if(monitor && dut.state==3 && dut.ram_response_valid && step_enable && !dut.control_commit)
            writes<=writes+1;

    task start(input [15:0] op,input [79:0] value);
        request_valid=1;
        request_opcode=op[15:8];
        request_modrm=op[7:0];
        request_data=value;
        #1;
        for(integer wait_count=0;!request_ready && wait_count<300;wait_count=wait_count+1)
            tick();
        check(request_ready,"accepted command");
        tick();
        request_valid=0;
    endtask

    task finish(input [1:0] code,input [5:0] exceptions);
        for(integer wait_count=0;!response_valid && wait_count<300;wait_count=wait_count+1)
            tick();
        check(response_valid && response_code==code && response_exceptions==exceptions
              && !response_memory_write,"command response");
        response_ready=1;
        tick();
        response_ready=0;
        check(!response_valid,"single response");
    endtask

    task ordinary(input [15:0] opcode,input [79:0] payload);
        start(opcode,payload);
        finish(0,0);
    endtask

    task read_slot(input [2:0] slot);
        inspect_slot=slot;
        for(part=0;part<5;part=part+1)begin
            inspect_limb=3'(part);
            inspect_valid=1;
            #1;
            check(inspect_ready,"inspection admission");
            tick();
            inspect_valid=0;
            check(inspect_response_valid && !inspect_response_error,"inspection response");
            inspected[16*part+:16]=inspect_response_data;
            inspect_response_ready=1;
            tick();
            inspect_response_ready=0;
        end
    endtask

    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count)
            || count<1 || count>MAX_VECTORS)$fatal(1,"missing vectors");
        $readmemh(path,vectors,0,count-1);
        tick();
        initialize=0;
        for(which=0;which<count;which=which+1)begin
            {one_plus,operand_x,operand_y,cw,result,result_tag,flags,rejected,initial_top}=vectors[which];
            ordinary(16'hdbe3,0);
            repeat(int'(initial_top))ordinary(16'hd9f7,0);
            ordinary(16'hdb28,operand_y);
            ordinary(16'hdb28,operand_x);
            ordinary(16'hd928,{64'd0,cw});
            before_top=stack_top;
            after_top=before_top+3'd1;
            expected_tags=tag_word;
            saved_dp=operand_address;
            requested_ip=20'h70000+20'(which);
            request_instruction_address=requested_ip;
            writes=0;monitor=1;
            start(binary_opcode,0);
            request_data=80'hffffffffffffffffffff;
            reloaded=0;
            attempt=0;
            while(!response_valid && attempt<(LOG_GENERAL ? 1200 : 300))begin
                if(!reloaded && which%11==0 && dut.state==7 && dut.limb==1)begin
                    step_enable=1;
                    ordinary(16'hd928,{64'd0,cw^16'h0c00});
                    reloaded=1;
                end else begin
                    step_enable=attempt%5!=0;
                    tick();
                end
                if(stack_top!==before_top)
                    check(writes==5 && stack_top===after_top,"pop only after the five payload writes");
                if((|status_word[5:3]) || interrupt_pending)
                    check(writes==5 && stack_top==after_top,"O/U/P after all writes and pop");
                attempt=attempt+1;
            end
            step_enable=1;
            check(response_valid,"binary transcendental completion");
            if(ENABLED && !rejected)begin
                check(response_numeric && stack_top==after_top && writes==5,"single write and pop");
                expected_tags[2*before_top+:2]=3;
                expected_tags[2*after_top+:2]=result_tag;
                check(tag_word===expected_tags,"physical tags");
                check(status_word[5:0]==flags && interrupt_pending==(|(flags & ~cw[5:0]))
                      && interrupt_pin==((|(flags & ~cw[5:0])) && !cw[7]),"O/U/P flags and IEM");
                check(instruction_address==requested_ip && operand_address==saved_dp
                      && instruction_opcode==binary_opcode[10:0],"register instruction pointers");
                finish((|(flags & ~cw[5:0])) ? 2'd2 : 2'd0,flags);
                monitor=0;
                if(LOG_GENERAL && interrupt_pending)begin
                    check(busy && status_word[15] && status_word[7],"pending P retains BUSY and IR");
                    cpu_waiting=1;#1;
                    check(busy && interrupt_pin,"WAIT exposes pending P despite IEM");
                    cpu_waiting=0;#1;
                    check(busy && interrupt_pin==!cw[7],"IEM resumes after WAIT exits");
                    ordinary(16'hdbe2,0);
                    check(!busy && !interrupt_pending && !interrupt_pin && status_word[5:0]==0
                          && stack_top==after_top && tag_word==expected_tags,"FNCLEX releases BUSY and preserves pop");
                end
                read_slot(after_top);
                check(inspected===result,"observed ST(1) replacement");
            end else begin
                finish(1,0);
                monitor=0;
                check(stack_top==before_top && writes==0 && tag_word==expected_tags
                      && !interrupt_pending && status_word[5:0]==0,"bounded rejection preserves stack");
                read_slot(after_top);
                check(inspected===operand_y,"rejected Y preserved");
            end
        end
        if(ENABLED)begin
            ordinary(16'hdbe3,0);
            ordinary(16'hdb28,LOG_ZERO ? 80'd0 : FPATAN ? 80'h3fbf8000000000000000 : 80'h3fff8000000000000000);
            ordinary(16'hdb28,FPATAN ? 80'h3fff8000000000000000 :
                LOG_GENERAL ? 80'h3fc690dbff499c11b2b7 : 80'h3ffd8000000000000000);
            if(LOG_GENERAL)ordinary(16'hd928,80'h02ff);
            one_plus=LOG_GENERAL;
            #1;
            start(binary_opcode,0);
            for(attempt=0;dut.state!=COMPUTE_STATE && attempt<150;attempt=attempt+1)tick();
            check(dut.state==COMPUTE_STATE && busy,"reach arithmetic before FNINIT");
            if(LOG_GENERAL && !LOG_ZERO)begin
                repeat(64)tick();
                check(dut.state==COMPUTE_STATE && busy && !response_valid,
                      "logarithm still computing when FNINIT arrives");
            end
            ordinary(16'hdbe3,0);
            repeat(LOG_GENERAL ? 900 : 80)tick();
            check(!busy && !response_valid && tag_word==16'hffff,"FNINIT resets child and pop");
        end
        if(ENABLED && LOG_ZERO)begin
            ordinary(16'hdbe3,0);
            ordinary(16'hdb28,80'h3fff8000000000000000);
            ordinary(16'hdb28,80'h80000000000000000000);
            start(16'hd9f9,0);
            for(attempt=0;!(dut.state==3 && dut.limb==2) && attempt<150;attempt=attempt+1)tick();
            check(dut.state==3 && dut.limb==2,"cancel exact signed zero during write");
            ordinary(16'hdbe3,0);
            repeat(32)tick();
            check(!busy && !response_valid && !interrupt_pending && tag_word==16'hffff,
                  "FNINIT clears exact-zero job before pop");
            ordinary(16'hdb28,80'h3fff8000000000000000);
            ordinary(16'hdb28,80'h80000000000000000000);
            ordinary(16'hd9f9,0);
            read_slot(stack_top);
            check(inspected===80'h80000000000000000000,"exact signed zero after cancel");
        end
        $display("PASS binary transcendental slice: %0d checks, %0d vectors",checks,count);
        $finish;
    end
endmodule
