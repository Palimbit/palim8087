// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fptan_numeric_slice_tb;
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
    wire response_cycles_saturated,response_memory_write;
    wire [79:0] response_memory_data;
    wire [3:0] response_memory_bytes;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    reg inspect_valid=0,inspect_response_ready=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    reg [2:0] inspect_slot=0,inspect_limb=0;
    wire [15:0] inspect_response_data;
    reg [79:0] raw,inspected,before_payload[0:7];
    reg [15:0] cw,old_tags;
    reg [2:0] old_top,new_top;
    reg [19:0] old_ip,old_dp;
    reg [10:0] old_opcode;
    reg [2:0] old_pointer_mask;
    reg admitted;
    reg [1:0] code;
    reg [5:0] flags;
    reg [15:0] tested_opcode;
    integer i=0,j,timeout,part,checks=0,pc,rc,im,iem,source_class,destination_full,top_index,slot,instruction_kind;
    wire pointer_power_initialize=initialize;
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
    palim8087_numeric_slice #(.EXPERIMENTAL_FPTAN(1'b1)) dut(.*);
    reg [271:0] vectors[0:32767];reg [4095:0] vector_path;
    reg [79:0] angle,expected_x,expected_y;
    reg [2:0] expected_top;
    reg [5:0] expected_flags;
    reg [1:0] expected_code;
    integer count,case_index,attempts,writes=0;
    reg monitor=0,changed_control;
    always @(posedge clk)begin
        if(monitor && dut.state==3 && dut.ram_response_valid && step_enable && !dut.control_commit)writes<=writes+1;
    end
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d",message,i,dut.state);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task finish_command(input [1:0] code,input [5:0] flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"response timeout");end
            require(response_code===code && response_exceptions===flags && !response_memory_write,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"single completion");
        end
    endtask
    task ordinary(input [15:0] bytes,input [79:0] data,input [5:0] flags);
        begin start_command(bytes,data);finish_command(0,flags);end
    endtask
    task inspect(input [2:0] slot);
        begin
            inspect_slot=slot;inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_limb=3'(part);inspect_valid=1;#1;require(inspect_ready,"idle inspection");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>32768)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;request_pointer_valid=1;request_operand_address=20'h54321;
        for(case_index=0;case_index<count;case_index=case_index+1)begin
            i=case_index;
            {angle,cw,expected_x,expected_y,expected_top,expected_flags,expected_code}=vectors[case_index][266:0];
            ordinary(16'hdbe3,0,0);
            for(j=0;j<8;j=j+1)ordinary(16'hdb28,80'h3fff8000000000000000+80'(j*4096),0);
            for(j=0;j<8;j=j+1)ordinary(16'hddc0+16'(j),0,0);
            for(j=0;j<=int'(expected_top);j=j+1)ordinary(16'hd9f7,0,0);
            ordinary(16'hdb28,angle,0);ordinary(16'hd928,{64'd0,cw},0);
            old_top=stack_top;new_top=old_top-3'd1;old_tags=tag_word;
            require(old_top==expected_top,"physical TOP setup");
            for(j=0;j<8;j=j+1)begin inspect(3'(j));before_payload[j]=inspected;end
            old_dp=operand_address;request_instruction_address=20'h60000+20'(case_index);
            writes=0;monitor=1;changed_control=0;
            start_command(16'hd9f2,0);request_data=80'hffffffffffffffffffff;
            step_enable=0;repeat(2)begin tick();require(busy && !response_valid && !interrupt_pending,"paused read before compute");end
            step_enable=1;attempts=0;
            while(!response_valid)begin
                if(!changed_control && case_index%5==0 && dut.state==3 && dut.limb==2)begin
                    step_enable=1;ordinary(16'hd928,{64'd0,cw^16'h0c00},0);changed_control=1;
                    require(busy && !interrupt_pending,"CU control during first result write");
                end else begin step_enable=(attempts%5)!=0;tick();end
                if(interrupt_pending)require(writes==10 && (dut.state==5 || dut.state==0),"P only after both complete payloads");
                attempts=attempts+1;if(attempts>400)$fatal(1,"FPTAN completion watchdog");
            end
            step_enable=0;repeat(3)begin tick();require(response_valid && writes==10 && response_code==expected_code && response_exceptions==expected_flags,"stable held completion");end
            step_enable=1;monitor=0;require(response_numeric,"experimental numeric admission");
            finish_command(expected_code,expected_flags);
            require(writes==10,"two five-word writes");
            require(stack_top==new_top && tag_word==(old_tags & ~(16'd3<<(2*new_top))),"pair tags and final push");
            require(status_word[5:0]==expected_flags,"P flags only");
            require(interrupt_pending==(expected_flags[5] && !cw[5]),"unmasked P pending");
            require(interrupt_pin==(expected_flags[5] && !cw[5] && !cw[7]),"IEM gates P pin");
            cpu_waiting=1;#1;require(busy==interrupt_pending,"WAIT after P");cpu_waiting=0;
            require(operand_address==old_dp && instruction_address==20'h60000+20'(case_index) && instruction_opcode==11'h1f2,"register pointer publication");
            for(j=0;j<8;j=j+1)begin
                inspect(3'(j));require(inspected==(3'(j)==new_top ? expected_x : 3'(j)==old_top ? expected_y : before_payload[j]),"all physical payloads");
            end
        end
        // Unsupported data must not strand the child; recover without FNINIT.
        for(i=0;i<4;i=i+1)begin
            ordinary(16'hdbe3,0,0);
            case(i)
                0:raw=80'h80018000000000000000;
                1:raw=80'hbffe8000000000000000;
                2:raw=80'h7fff8000000000000000;
                default:raw=80'h3fff8000000000000000;
            endcase
            ordinary(16'hdb28,raw,0);old_top=stack_top;old_tags=tag_word;
            start_command(16'hd9f2,0);finish_command(1,0);
            require(stack_top==old_top && tag_word==old_tags && status_word[5:0]==0,"unsupported domain preserves architecture");
            ordinary(16'hdb28,80'h3ffe8000000000000000,0);
            start_command(16'hd9f2,0);finish_command(0,32);
            inspect(stack_top);require(inspected==80'h3fffbc7a42bfe564e79e,"child recovery without reset X");
            inspect(stack_top+3'd1);require(inspected==80'h3ffecdee79a3d9a66cee,"child recovery without reset Y");
        end
        // FNINIT cancels compute, both serial write regions and held completion.
        for(i=0;i<3;i=i+1)begin
            ordinary(16'hdbe3,0,0);ordinary(16'hdb28,80'h3ffe8000000000000000,0);
            start_command(16'hd9f2,0);timeout=0;
            while(!((i==0 && dut.state==29) || (i==1 && dut.state==3 && dut.limb==2 && dut.exchange_more) || (i==2 && dut.state==3 && dut.limb==2 && !dut.exchange_more)))begin
                tick();timeout=timeout+1;if(timeout>300)$fatal(1,"cancel point watchdog");
            end
            ordinary(16'hdbe3,0,0);require(stack_top==0 && tag_word==16'hffff && !interrupt_pending,"FNINIT cancellation metadata");
            repeat(100)begin tick();require(!response_valid && !busy,"no stale canceled completion");end
            ordinary(16'hdb28,80'h3ffe8000000000000000,0);start_command(16'hd9f2,0);finish_command(0,32);
            inspect(stack_top);require(inspected==80'h3fffbc7a42bfe564e79e,"post-cancel X");
        end
        $display("PASS FPTAN numeric slice: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
