// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module extract_slice_tb;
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
    reg [271:0] vectors[0:4095];
    reg [4095:0] vector_path;
    reg [79:0] raw,expected_sig,expected_exp,inspected;
    reg [1:0] expected_st,expected_et;
    reg unsupported;
    reg [15:0] cw,old_tags;
    reg [2:0] old_top,new_top;
    integer count,i,j,timeout,part,checks=0;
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
    palim8087_numeric_slice dut(.*);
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
        if(count<1 || count>4096)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {raw,expected_sig,expected_exp,expected_st,expected_et,unsupported,cw}=vectors[i][260:0];
            ordinary(16'hdbe3,0,0);old_top=3'(i);new_top=old_top-3'd1;
            for(j=0;j<int'(old_top)+1;j=j+1)ordinary(16'hd9f7,0,0);
            ordinary(16'hdb28,raw,(raw[78:64]==15'h7fff && raw[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0);
            ordinary(16'hdbe2,0,0);ordinary(16'hd928,{64'd0,cw},0);old_tags=tag_word;
            start_command(16'hd9f4,0);
            if(!unsupported && i%53==0)begin
                while(!(dut.state==4 && dut.exchange_more))tick();
                step_enable=0;repeat(3)begin tick();require(busy && !response_valid,"pause between result publications");end
                step_enable=1;ordinary(16'hd938,0,0);
                require(busy,"CU query cannot finish the two-result instruction");
                ordinary(16'hd928,{64'd0,(cw^16'h0c00)},0);
                step_enable=0;repeat(3)begin tick();require(busy && !response_valid,"paused second payload with RAM response pending");end
                step_enable=1;
            end
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"result timeout");end
            require(response_numeric && response_code== (unsupported ? 2'd1 : 2'd0) && response_exceptions==0,"numeric result");
            if(i%71==0)begin
                step_enable=0;repeat(3)begin tick();require(response_valid && !request_ready,"completion backpressure");end
                step_enable=1;
            end
            finish_command(unsupported ? 2'd1 : 2'd0,0);
            if(unsupported)begin
                require(stack_top==old_top && tag_word==old_tags,"outside coverage preserves stack");
                inspect(old_top);require(inspected==raw,"outside coverage preserves payload");
            end else begin
                require(stack_top==new_top && tag_word[2*new_top +: 2]==expected_st && tag_word[2*old_top +: 2]==expected_et,"two tags and exactly one push");
                inspect(new_top);require(inspected==expected_sig,"significand exact bits");
                inspect(old_top);require(inspected==expected_exp,"exponent exact bits");
            end
            require(!busy && !interrupt_pending,"completed without fictitious exception");
        end
        // Cancel after first payload and first tag/TOP publication, while the
        // exponent replacement still has writes outstanding.
        ordinary(16'hdbe3,0,0);ordinary(16'hdb28,80'h40038000000000000000,0);
        start_command(16'hd9f4,0);
        while(!(dut.state==2 && !dut.exchange_more))tick();ordinary(16'hdbe3,0,0);
        repeat(100)tick();require(!response_valid && !busy && tag_word==16'hffff && stack_top==0,"FNINIT cancels partially published pair");
        $display("PASS extract slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
