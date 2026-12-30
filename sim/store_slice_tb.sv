// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module store_slice_tb #(parameter bit FBSTP_FRACTIONAL=0);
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
    reg [255:0] vectors[0:32767];
    reg [11:0] decode_vectors[0:65535];
    reg [4095:0] vector_path,decode_path;
    reg [15:0] load_opcode,word_control,store_opcode,saved_tags;
    reg [79:0] load_raw;
    reg [2:0] saved_top;
    reg [79:0] saved_payload,observed_payload;
    reg [79:0] expected_data;
    reg [5:0] expected_flags;
    reg [1:0] expected_code;
    reg expected_write,expected_pop;
    reg [3:0] expected_bytes;
    reg [7:0] decode_opcode,decode_modrm;
    wire decoded_supported,decoded_pop;
    wire [2:0] decoded_format;
    wire [3:0] decoded_bytes;
    reg [11:0] expected_decode;
    integer i,count,timeout,checks=0;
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
    palim8087_numeric_slice #(.EXPERIMENTAL_FBSTP_FRACTIONAL(FBSTP_FRACTIONAL)) dut(.*);
    palim8087_store_decode decode(
        .opcode(decode_opcode),.modrm_header(decode_modrm[7:3]),.supported(decoded_supported),
        .format(decoded_format),.operand_bytes(decoded_bytes),.pop_stack(decoded_pop));
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d check %0d state %0d",message,i,checks,dut.state);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;
            request_pointer_valid=1;request_instruction_address={4'ha,bytes};request_operand_address={4'h2,bytes};
            timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task read_top(output reg [79:0] data);
        integer word_index;
        begin
            for(word_index=0;word_index<5;word_index=word_index+1)begin
                inspect_slot=stack_top;inspect_limb=3'(word_index);inspect_valid=1;#1;
                timeout=0;
                while(!inspect_ready)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"inspect acceptance timeout");end
                tick();inspect_valid=0;timeout=0;
                while(!inspect_response_valid)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"inspect response timeout");end
                require(!inspect_response_error,"inspection preserves source payload");
                data[16*word_index+:16]=inspect_response_data;
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task wait_completion;
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"response timeout");end
        end
    endtask
    task drain;
        begin response_ready=1;tick();response_ready=0;require(!response_valid,"one response");end
    endtask
    task ordinary(input [15:0] bytes,input [79:0] data);
        begin start_command(bytes,data);wait_completion();require(response_code==0 && !response_memory_write,"setup command");drain();end
    endtask
    task wait_idle;
        begin
            timeout=0;
            while(dut.state!=0)begin tick();timeout=timeout+1;if(timeout>10)$fatal(1,"store retirement timeout");end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("decode=%s",decode_path))$fatal(1,"missing fixtures");
        if(count>32768 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(decode_path,decode_vectors);
        for(i=0;i<65536;i=i+1)begin
            decode_opcode=8'(i>>8);decode_modrm=8'(i);#1;expected_decode=decode_vectors[i];
            require(decoded_supported===expected_decode[11],"exhaustive memory-store decode");
            if(decoded_supported)require({decoded_format,decoded_bytes,decoded_pop}===expected_decode[7:0],"format, byte count and pop");
        end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {load_raw,load_opcode,word_control,store_opcode,expected_data,expected_flags,
             expected_code,expected_write,expected_pop,expected_bytes}=vectors[i][221:0];
            ordinary(16'hdbe3,0);
            if(load_opcode!=0)ordinary(load_opcode,load_raw);
            ordinary(16'hd928,{64'd0,word_control});
            saved_tags=tag_word;saved_top=stack_top;
            if(!expected_write && saved_tags[2*saved_top+:2]!=3)read_top(saved_payload);
            start_command(store_opcode,0);wait_completion();
            require(instruction_address==={4'ha,store_opcode} && operand_address==={4'h2,store_opcode} &&
                    instruction_opcode===store_opcode[10:0] && pointer_defined_mask==7,"accepted NEU memory-store pointers");
            require(response_numeric && response_code===expected_code && response_exceptions===expected_flags,"store completion policy");
            require(response_memory_write===expected_write,"memory offer suppressed for before exception");
            if(expected_write)begin
                require(response_memory_data===expected_data && response_memory_bytes===expected_bytes,"exact memory offer");
                require(stack_top==saved_top && tag_word===saved_tags,"store waits for memory sink before popping");
                repeat(3)begin
                    tick();require(response_valid && response_memory_data===expected_data && stack_top==saved_top &&
                                   tag_word===saved_tags && !interrupt_pending,"enabled work cannot retire an unaccepted memory offer");
                end
                step_enable=0;
                repeat(3)begin tick();require(response_valid && response_memory_data===expected_data && stack_top==saved_top,"held store packet");end
                // Sink acceptance is independent of enabled numerical work.
                drain();repeat(3)tick();require(stack_top==saved_top,"no metadata publication while paused");step_enable=1;
                wait_idle();
                require(stack_top==(expected_pop ? 3'(saved_top+1) : saved_top),"pop follows accepted memory transfer");
                require(tag_word===(expected_pop ? 16'hffff : saved_tags),"pop tags");
            end else begin
                require(response_memory_data==0 && response_memory_bytes==0,"no stale store data on error");
                drain();require(stack_top==saved_top && tag_word===saved_tags,"rejected store preserves stack");
                if(saved_tags[2*saved_top+:2]!=3)begin
                    read_top(observed_payload);require(observed_payload===saved_payload,"rejected store preserves all 80 source bits");
                end
            end
            require(interrupt_pending===(expected_code==2),"pending interrupt policy");
            repeat(3)tick();require(!response_valid,"no duplicate store completion");
        end
        // Empty source: masked I stores indefinite and pops; unmasked I
        // leaves memory untouched. No undefined RAM payload is consumed.
        ordinary(16'hdbe3,0);start_command(16'hdf18,0);wait_completion();
        require(response_memory_write && response_memory_data==80'h8000 && response_exceptions==1,"empty source masked indefinite");
        drain();wait_idle();require(stack_top==1 && tag_word==16'hffff,"masked empty pop");
        ordinary(16'hdbe3,0);ordinary(16'hd928,80'h03fe);start_command(16'hdf18,0);wait_completion();
        require(!response_memory_write && response_code==2 && response_exceptions==1,"empty source unmasked");drain();
        require(stack_top==0 && tag_word==16'hffff,"unmasked empty no pop");
        // External initialization flushes an unaccepted memory proposal.
        for(i=0;i<2;i=i+1)begin
            ordinary(16'hdbe3,0);ordinary(16'hdf00,80'd1);start_command(i==0 ? 16'hdf18 : 16'hdf30,0);wait_completion();
            require(response_memory_write,"proposal before reset");initialize=1;tick();initialize=0;
            require(!response_valid && !busy && tag_word==16'hffff,"reset cancels unaccepted write");
            repeat(200)tick();require(!response_valid,"no write after reset");
        end
        if(FBSTP_FRACTIONAL)begin
            ordinary(16'hdbe3,0);ordinary(16'hdb28,80'h4002b800000000000000);
            start_command(16'hdf30,0);repeat(30)tick();
            require(!response_valid && busy,"fractional conversion works before FNINIT");
            ordinary(16'hdbe3,0);repeat(110)tick();
            require(!response_valid && !busy && tag_word==16'hffff,"FNINIT cancels fractional conversion");
        end
        $display("PASS store slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
