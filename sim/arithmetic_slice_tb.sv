// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module arithmetic_slice_tb;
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
    reg [159:0] vectors[0:2047];
    reg [7:0] decode_vectors[0:65535];
    reg [143:0] load_vectors[0:7];
    reg [4095:0] vector_path,decode_path,load_path;
    reg [15:0] command_bytes,word_control,expected_tags;
    reg [79:0] expected_data,inspected,expected_slots[0:7];
    reg [5:0] expected_flags;
    reg [2:0] expected_top,result_slot;
    reg [1:0] expected_tag;
    reg [7:0] decode_opcode,decode_modrm;
    wire decoded_supported,decoded_reverse,decoded_indexed,decoded_pop;
    wire [1:0] decoded_operation;
    wire [2:0] decoded_index;
    reg [7:0] expected_decode;
    integer i,j,count,timeout,checks=0;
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
    palim8087_arithmetic_decode decode(
        .opcode(decode_opcode),.modrm(decode_modrm),.supported(decoded_supported),
        .operation(decoded_operation),.reverse_operands(decoded_reverse),
        .destination_indexed(decoded_indexed),.pop_stack(decoded_pop),.stack_index(decoded_index));
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d check %0d state %0d",message,i,checks,dut.state);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;
            timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task finish_command(input [1:0] code,input [5:0] flags,input numeric);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"response timeout");end
            require(response_code===code && response_exceptions===flags && response_numeric===numeric,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"drained once");
        end
    endtask
    task command(input [15:0] bytes,input [79:0] data,input [1:0] code,input [5:0] flags,input numeric);
        begin start_command(bytes,data);finish_command(code,flags,numeric);end
    endtask
    task fill_stack;
        integer slot;
        begin
            command(16'hdbe3,0,0,0,0);
            for(slot=7;slot>=0;slot=slot-1)begin
                command(16'hdf28,load_vectors[slot][143:80],0,0,1);
                expected_slots[slot]=load_vectors[slot][79:0];
            end
            require(stack_top==0 && tag_word==0,"eight exact integer loads");
        end
    endtask
    task inspect_register(input [2:0] slot);
        integer part;
        begin
            inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_slot=slot;inspect_limb=3'(part);inspect_valid=1;#1;
                require(inspect_ready,"idle inspection acceptance");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task special_case(input [79:0] a,input [79:0] b,input [15:0] cw,input [15:0] bytes,
                      input [1:0] code,input [5:0] flags,input [79:0] result,input [1:0] tag);
        begin
            command(16'hdbe3,0,0,0,0);
            command(16'hdb28,b,0,(b[78:64]==15'h7fff && b[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0,1);
            command(16'hdb28,a,0,(a[78:64]==15'h7fff && a[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0,1);
            command(16'hdbe2,0,0,0,0);command(16'hd928,{64'd0,cw},0,0,0);
            command(bytes,0,code,flags,1);require(stack_top==6,"special binary result keeps TOP");
            inspect_register(6);
            require(inspected===(code==0 ? result : a),"special response or before-exception preservation");
            if(code==0)require(tag_word[13:12]===tag,"special result tag");
            require(interrupt_pending===(code==2),"special interrupt");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("decode=%s",decode_path) || !$value$plusargs("loads=%s",load_path))$fatal(1,"missing fixtures");
        if(count>2048 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(decode_path,decode_vectors);$readmemh(load_path,load_vectors);
        for(i=0;i<65536;i=i+1)begin
            decode_opcode=8'(i>>8);decode_modrm=8'(i);#1;expected_decode=decode_vectors[i];
            require(decoded_supported===expected_decode[7],"exhaustive opcode coverage");
            if(decoded_supported)begin
                require({decoded_operation,decoded_reverse,decoded_indexed,decoded_pop}===expected_decode[4:0],"operand order and destination decode");
                require(decoded_index===decode_modrm[2:0],"stack index");
            end
        end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {command_bytes,word_control,expected_data,expected_tag,expected_flags,expected_top,expected_tags,result_slot}=vectors[i][141:0];
            fill_stack();command(16'hd928,{48'd0,word_control},0,0,0);
            start_command(command_bytes,0);
            require(busy,"arithmetic marks execution busy");
            // Pause a pending read acknowledgement, then let a CU command
            // overtake it. Neither may consume the engine RAM response.
            if((i%101)==0)begin
                while(dut.state!=7)tick();step_enable=0;
                repeat(3)begin tick();require(dut.state==7 && dut.ram_response_valid,"read ack retained during pause");end
                step_enable=1;
                command(16'hd938,0,0,0,0);
            end
            finish_command(0,expected_flags,1);
            require(stack_top===expected_top && tag_word===expected_tags,"destination, tags and pop");
            require(!busy && !interrupt_pending,"masked arithmetic completes");
            expected_slots[result_slot]=expected_data;
            for(j=0;j<8;j=j+1)begin
                inspect_register(3'(j));
                require(inspected===expected_slots[j],"result and untouched physical payloads");
            end
        end
        // Precision is an after exception: publish the result and pop even
        // when unmasked; I is a before exception and suppresses mutation.
        fill_stack();command(16'hd928,64'h03df,0,0,0);
        command(16'hdef9,0,2,32,1); // FDIVP ST1,ST0 = -3/7
        require(stack_top==1 && tag_word[1:0]==3 && interrupt_pending && busy,"unmasked P commits pop and pending");
        command(16'hdbe3,0,0,0,0);command(16'hd928,64'h03fe,0,0,0);
        command(16'hdec1,0,2,1,1);
        require(stack_top==0 && tag_word==16'hffff && interrupt_pending,"unmasked empty suppresses pop");
        command(16'hdbe3,0,0,0,0);command(16'hdec1,0,0,1,1);
        require(stack_top==1 && tag_word==16'hfffb,"masked empty publishes indefinite then pops");
        inspect_register(1);require(inspected==80'hffffc000000000000000,"masked stack indefinite");
        // Unsupported numerical class must leave every tag and TOP intact.
        fill_stack();command(16'hd928,64'h01ff,0,0,0);command(16'hdec1,0,1,0,1);
        require(stack_top==0 && tag_word==0 && !busy,"reserved PC does not mutate stack");
        // FNINIT cancels both operand reads and partially written results.
        for(j=0;j<2;j=j+1)begin
            fill_stack();start_command(16'hdec1,0);
            if(j==0)while(dut.state!=7)tick();
            else while(!(dut.state==2 && dut.limb==2))tick();
            command(16'hdbe3,0,0,0,0);
            require(stack_top==0 && tag_word==16'hffff && !busy,"FNINIT cancels numeric work");
            repeat(200)tick();require(!response_valid,"no stale arithmetic completion");
        end
        special_case(80'h7fff8000000000000000,80'h7fff8000000000000000,16'h03ff,16'hd8c1,0,1,80'hffffc000000000000000,2);
        special_case(80'h7fff8000000000000000,80'h7fff8000000000000000,16'h13ff,16'hd8c1,0,0,80'h7fff8000000000000000,2);
        special_case(80'h7fff8000000000000000,80'hffff8000000000000000,16'h13fe,16'hd8c1,2,1,0,0);
        special_case(80'h3fff8000000000000000,0,16'h03ff,16'hd8f1,0,4,80'h7fff8000000000000000,2);
        special_case(80'h3fff8000000000000000,0,16'h03fb,16'hd8f1,2,4,0,0);
        special_case(0,0,16'h03ff,16'hd8f1,0,1,80'hffffc000000000000000,2);
        special_case(80'hbfff8000000000000000,80'h7fff8000000000000000,16'h03ff,16'hd8f1,0,0,80'h80000000000000000000,1);
        special_case(80'h7fff8000000000000000,0,16'h03ff,16'hd8c9,0,1,80'hffffc000000000000000,2);
        special_case(80'h7fff8000000000000001,80'hffffc000000000000123,16'h03ff,16'hd8c1,0,1,80'hffffc000000000000123,2);
        special_case(80'h7fff8000000000000001,80'hffffc000000000000123,16'h03fe,16'hd8c1,2,1,0,0);
        special_case(80'h3fff8000000000000000,80'h3fff4000000000000000,16'h03ff,16'hd8f1,0,1,80'hffffc000000000000000,2);
        special_case(80'h3fff8000000000000000,80'd1,16'h03fd,16'hd8c1,2,2,0,0);
        $display("PASS arithmetic slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
