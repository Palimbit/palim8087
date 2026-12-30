// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fptan_recovery_tb;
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

    reg [191:0] vectors[0:511];reg [4095:0] vector_path;
    reg [79:0] expected_x,expected_y;
    reg [2:0] expected_top;
    integer count,case_index,k;
    task pair_values;
        begin
            inspect(stack_top);require(inspected==expected_x,"recovery X");
            inspect(stack_top+3'd1);require(inspected==expected_y,"recovery Y");
        end
    endtask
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
        if(count<1 || count>512)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;request_pointer_valid=1;
        for(case_index=0;case_index<count;case_index=case_index+1)begin
            i=case_index;{cw,expected_x,expected_y,expected_top}=vectors[case_index][178:0];
            ordinary(16'hdbe3,0,0);
            for(j=0;j<8;j=j+1)ordinary(16'hdb28,80'h3fff8000000000000000+80'(j*4096),0);
            for(j=0;j<8;j=j+1)ordinary(16'hddc0+16'(j),0,0);
            for(j=0;j<=int'(expected_top);j=j+1)ordinary(16'hd9f7,0,0);
            ordinary(16'hdb28,80'h3ffe8000000000000000,0);
            ordinary(16'hd928,{64'd0,cw},0);old_top=stack_top;
            request_instruction_address=20'h70000+20'(i);
            start_command(16'hd9f2,0);finish_command(cw[5] ? 2'd0 : 2'd2,32);
            require(status_word[5:0]==32 && interrupt_pending==!cw[5],"initial P state");pair_values();
            old_tags=tag_word;new_top=stack_top;old_ip=instruction_address;old_opcode=instruction_opcode;
            for(j=0;j<8;j=j+1)begin inspect(3'(j));before_payload[j]=inspected;end
            if(!cw[5])begin
                // Pending work cannot admit another NEU request or change pointers.
                request_opcode=8'hd9;request_modrm=8'hf2;request_valid=1;request_instruction_address=20'hffff0;
                repeat(4)begin #1;require(!request_ready && !response_valid,"pending blocks NEU");tick();end
                request_valid=0;require(instruction_address==old_ip && instruction_opcode==old_opcode,"blocked NEU pointer unchanged");
                ordinary(16'hdbe1,0,0);require(interrupt_pending && !interrupt_pin && busy,"DISI retains pending");
                cpu_waiting=1;#1;require(interrupt_pin && busy,"WAIT overrides IEM");cpu_waiting=0;
                ordinary(16'hdbe0,0,0);require(interrupt_pending && interrupt_pin,"ENI exposes pending");
                ordinary(16'hd928,{64'd0,cw},0);
                // CLEX held while service is paused must have no early effect.
                step_enable=0;request_opcode=8'hdb;request_modrm=8'he2;request_valid=1;
                repeat(3)begin #1;require(!request_ready,"paused CLEX ready");tick();require(interrupt_pending && status_word[5:0]==32,"paused CLEX no effect");end
                request_valid=0;step_enable=1;
            end
            ordinary(16'hdbe2,0,0);
            require(status_word[5:0]==0 && !interrupt_pending && !interrupt_pin && !busy,"CLEX clears P and pending");
            require(control_word==cw && stack_top==new_top && tag_word==old_tags,"CLEX preserves CW TOP tags");
            require(instruction_address==old_ip && instruction_opcode==old_opcode,"CU recovery preserves numeric IP");
            for(j=0;j<8;j=j+1)begin inspect(3'(j));require(inspected==before_payload[j],"CLEX preserves all payloads");end
            ordinary(16'hddd8,0,0);inspect(stack_top);require(inspected==expected_y,"pop exposes retained Y");
            ordinary(16'hddd8,0,0);require(stack_top==old_top+3'd1 && tag_word==16'hffff,"two pops return empty stack");
            // Build masked sticky P, then perform exact zero without clearing it.
            ordinary(16'hd928,{64'd0,cw|16'h0020},0);
            ordinary(16'hdb28,80'h3ffe8000000000000000,0);start_command(16'hd9f2,0);finish_command(0,32);
            ordinary(16'hddd8,0,0);ordinary(16'hddd8,0,0);
            raw=case_index%2==0 ? 80'd0 : 80'h80000000000000000000;
            ordinary(16'hdb28,raw,0);old_top=stack_top;
            start_command(16'hd9f2,0);finish_command(0,0);
            require(status_word[5:0]==32 && !interrupt_pending && !busy,"zero retains masked sticky P");
            require(stack_top==old_top-3'd1 && tag_word[2*old_top +: 2]==1 && tag_word[2*stack_top +: 2]==0,"zero pair tags");
            inspect(stack_top);require(inspected==80'h3fff8000000000000000,"zero X is one");
            inspect(old_top);require(inspected==raw,"zero Y preserves sign");
            ordinary(16'hdbe2,0,0);require(status_word[5:0]==0 && !interrupt_pending,"clear sticky P after zero");
            ordinary(16'hddd8,0,0);ordinary(16'hddd8,0,0);require(tag_word==16'hffff,"final recovery stack empty");
        end
        $display("PASS FPTAN recovery: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
