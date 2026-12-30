// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module memory_slice_tb;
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
    reg [2:0] inspect_slot=7,inspect_limb=0;
    wire [15:0] inspect_response_data;
    reg [319:0] vectors[0:16383];
    reg [15:0] decode_vectors[0:65535];
    reg [4095:0] vector_path,decode_path;
    reg [79:0] original_a,source,expected_data,inspected;
    reg [15:0] bytes,cw;
    reg empty,popped;
    reg [1:0] expected_tag,code;
    reg [5:0] flags;
    reg [3:0] expected_cc,expected_mask;
    wire [3:0] condition_fields={status_word[14],status_word[10:8]};
    wire [3:0] defined_fields={status_defined_mask[14],status_defined_mask[10:8]};
    reg [7:0] decode_opcode,decode_modrm;
    wire decoded_supported,decoded_compare,decoded_pop,decoded_reverse;
    wire [1:0] decoded_operation;
    wire [2:0] decoded_format;
    wire [3:0] decoded_bytes;
    integer i,count,part,timeout,checks=0;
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
    palim8087_memory_decode decode(
        .opcode(decode_opcode),.modrm_header(decode_modrm[7:3]),.supported(decoded_supported),
        .compare_operation(decoded_compare),.pop_stack(decoded_pop),.reverse_operands(decoded_reverse),
        .operation(decoded_operation),.format(decoded_format),.operand_bytes(decoded_bytes));
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d bytes %04x check %0d state %0d got=%020x expected=%020x flags=%02x expected=%02x code=%0d expected=%0d",message,i,bytes,checks,dut.state,inspected,expected_data,response_exceptions,flags,response_code,code);end
    endtask
    task start_command(input [15:0] opcode_bytes,input [79:0] data);
        begin
            request_opcode=opcode_bytes[15:8];request_modrm=opcode_bytes[7:0];request_data=data;request_valid=1;#1;timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"request timeout");end
            tick();request_valid=0;request_opcode=0;request_modrm=0;request_data=~data;
        end
    endtask
    task finish_command(input [1:0] result_code,input [5:0] result_flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>400)$fatal(1,"response timeout");end
            require(response_code===result_code && response_exceptions===result_flags && !response_memory_write,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"single response");
        end
    endtask
    task ordinary(input [15:0] opcode_bytes,input [79:0] data);
        begin start_command(opcode_bytes,data);finish_command(0,0);end
    endtask
    task inspect;
        begin
            inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_limb=3'(part);inspect_valid=1;#1;require(inspect_ready,"inspection idle");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("decode=%s",decode_path))$fatal(1,"missing fixtures");
        if(count>16384 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(decode_path,decode_vectors);
        for(i=0;i<65536;i=i+1)begin
            decode_opcode=8'(i>>8);decode_modrm=8'(i);#1;
            require(decoded_supported===decode_vectors[i][15],"exhaustive memory numeric decode");
            if(decoded_supported)require({decoded_supported,3'd0,decoded_compare,decoded_pop,decoded_reverse,decoded_operation,decoded_format,decoded_bytes}===decode_vectors[i],"memory format, operation and operand order");
        end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {original_a,bytes,source,cw,empty,expected_data,expected_tag,code,flags,popped,expected_cc,expected_mask}=vectors[i][291:0];
            ordinary(16'hdbe3,0);
            start_command(16'hdb28,original_a);finish_command(0,(original_a[78:64]==15'h7fff && original_a[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0);
            ordinary(16'hdbe2,0);if(empty)ordinary(16'hddc0,0);
            ordinary(16'hd9e5,0);ordinary(16'hd928,{64'd0,cw});start_command(bytes,source);
            if(i%499==0 && !empty)ordinary(16'hd938,0);
            finish_command(code,flags);require(response_numeric,"numeric memory completion");
            require(stack_top===(popped ? 3'd0 : 3'd7),"memory compare pop");
            require(tag_word===(popped ? 16'hffff : (16'h3fff|{expected_tag,14'd0})),"memory result tag");
            require(defined_fields===expected_mask && (condition_fields&expected_mask)===(expected_cc&expected_mask),"condition publication or before-exception preservation");
            require(status_word[5:0]===flags && interrupt_pending===(code==2),"architectural exception report");
            inspect();require(inspected===expected_data,"exact result or preserved original operand");
        end
        // Abort while FIMUL's integer operand is still being converted.
        ordinary(16'hdbe3,0);ordinary(16'hdf00,80'd7);start_command(16'hda08,80'd1);
        require(dut.state==22,"memory converter active");repeat(3)tick();ordinary(16'hdbe3,0);
        repeat(100)tick();require(!response_valid && !busy && tag_word==16'hffff,"FNINIT cancels operand conversion");
        // Abort a memory arithmetic instruction after partial result writes.
        ordinary(16'hdf00,80'd7);start_command(16'hd800,80'h3f800000);
        while(!(dut.state==2 && dut.limb==2))tick();ordinary(16'hdbe3,0);
        repeat(100)tick();require(!response_valid && !busy && tag_word==16'hffff,"FNINIT cancels partial memory arithmetic result");
        $display("PASS memory numeric: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
