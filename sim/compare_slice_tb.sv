// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module compare_slice_tb;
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
    reg [95:0] vectors[0:8191];
    reg [143:0] loads[0:7];
    reg [7:0] decode_vectors[0:65535];
    reg [4095:0] vector_path,load_path,decode_path;
    reg [15:0] bytes,cw,expected_tags;
    reg [2:0] initial_top,expected_top;
    reg [7:0] empty;
    reg [79:0] inspected;
    reg [5:0] flags;
    reg [1:0] code;
    reg [3:0] expected_condition,expected_mask;
    wire [3:0] condition_fields={status_word[14],status_word[10:8]};
    wire [3:0] defined_fields={status_defined_mask[14],status_defined_mask[10:8]};
    reg [7:0] decode_opcode,decode_modrm;
    wire decoded_supported,decoded_examine,decoded_test;
    wire [1:0] decoded_pops;
    wire [2:0] decoded_index;
    integer i,j,part,count,timeout,checks=0;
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
    palim8087_compare_decode decode(
        .opcode(decode_opcode),.modrm(decode_modrm),.supported(decoded_supported),.examine(decoded_examine),
        .test_zero(decoded_test),.pop_count(decoded_pops),.stack_index(decoded_index));
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d bytes %04x check %0d state %0d CC %x mask %x",message,i,bytes,checks,dut.state,condition_fields,defined_fields);end
    endtask
    task start_command(input [15:0] opcode_bytes,input [79:0] data);
        begin
            request_opcode=opcode_bytes[15:8];request_modrm=opcode_bytes[7:0];request_data=data;request_valid=1;#1;timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task finish_command(input [1:0] result_code,input [5:0] result_flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"response timeout");end
            require(response_code===result_code && response_exceptions===result_flags && !response_memory_write,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"single response");
        end
    endtask
    task ordinary(input [15:0] opcode_bytes,input [79:0] data);
        begin start_command(opcode_bytes,data);finish_command(0,0);end
    endtask
    task inspect(input [2:0] slot);
        begin
            inspect_slot=slot;inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_limb=3'(part);inspect_valid=1;#1;require(inspect_ready,"inspection idle");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task check_cc(input [3:0] cc,input [3:0] mask);
        begin require(defined_fields===mask && (condition_fields&mask)===(cc&mask),"original defined condition fields");end
    endtask
    task special_case(input [79:0] a,input [79:0] b,input [15:0] control,input [15:0] opcode_bytes,
                      input [1:0] result_code,input [5:0] result_flags,input [3:0] cc,input [3:0] mask);
        reg [3:0] previous_cc,previous_mask;
        begin
            ordinary(16'hdbe3,0);
            start_command(16'hdb28,b);finish_command(0,(b[78:64]==15'h7fff && b[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0);
            start_command(16'hdb28,a);finish_command(0,(a[78:64]==15'h7fff && a[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0);
            ordinary(16'hdbe2,0);ordinary(16'hd9e5,0);ordinary(16'hd928,{64'd0,control});
            previous_cc=condition_fields;previous_mask=defined_fields;
            start_command(opcode_bytes,0);finish_command(result_code,result_flags);
            if(mask==9 && opcode_bytes!=16'hd9e5)check_cc((previous_cc&6)|(cc&9),previous_mask|9);
            else check_cc(cc,mask);
            require(stack_top==6,"nonpopping special compare keeps TOP");
            inspect(6);require(inspected===a,"comparison preserves original A encoding");
            inspect(7);require(inspected===b,"comparison preserves original B encoding");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count) ||
           !$value$plusargs("decode=%s",decode_path) || !$value$plusargs("loads=%s",load_path))$fatal(1,"missing fixtures");
        if(count>8192 || count<1)$fatal(1,"vector count");
        $readmemh(vector_path,vectors,0,count-1);$readmemh(load_path,loads);$readmemh(decode_path,decode_vectors);
        for(i=0;i<65536;i=i+1)begin
            decode_opcode=8'(i>>8);decode_modrm=8'(i);#1;
            require(decoded_supported===decode_vectors[i][7],"exhaustive compare decode");
            if(decoded_supported)require({decoded_examine,decoded_test,decoded_pops,decoded_index}===decode_vectors[i][6:0],"compare decode fields");
        end
        initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {bytes,initial_top,empty,cw,expected_top,expected_tags,flags,code,expected_condition,expected_mask}=vectors[i][77:0];
            ordinary(16'hdbe3,0);
            for(j=7;j>=0;j=j-1)ordinary(16'hdf28,{16'd0,loads[j][143:80]});
            for(j=0;j<8;j=j+1)if(empty[j])ordinary(16'hddc0|16'(j),0);
            for(j=0;j<int'(initial_top);j=j+1)ordinary(16'hd9f7,0);
            // Seed all available CC fields with FXAM before testing whether
            // a before exception and the unaffected C2/C1 preserve them.
            ordinary(16'hd9e5,0);ordinary(16'hd928,{64'd0,cw});
            start_command(bytes,0);finish_command(code,flags);
            require(response_numeric,"numeric completion");
            check_cc(expected_condition,expected_mask);
            require(stack_top===expected_top && tag_word===expected_tags,"zero/one/two pops with wrap and exceptions");
            require(status_word[5:0]===flags && interrupt_pending===(code==2),"exception flags and pending request");
            for(j=0;j<8;j=j+1)begin inspect(3'(j));require(inspected===loads[j][79:0],"comparison never rewrites payload");end
        end
        special_case(80'h7fff8000000000000000,80'hffff8000000000000000,16'h03ff,16'hd8d1,0,0,8,9);
        special_case(80'h7fff8000000000000000,80'h3fff8000000000000000,16'h03ff,16'hd8d1,0,1,9,9);
        special_case(80'h7fff8000000000000000,80'h3fff8000000000000000,16'h13ff,16'hd8d1,0,0,0,9);
        special_case(80'hffffc000000000000123,80'h3fff8000000000000000,16'h03fe,16'hd8d1,2,1,3,15);
        special_case(80'h3fff4000000000000000,80'h3fff8000000000000000,16'h03ff,16'hd8d1,0,2,1,9);
        special_case(80'h3fff4000000000000000,80'h3fff8000000000000000,16'h03fd,16'hd8d1,2,2,0,15);
        special_case(80'h80000000000000000000,0,16'h03ff,16'hd8d1,0,0,8,9);
        special_case(80'h7fff8000000000000000,0,16'h03ff,16'hd9e4,0,1,9,9);
        special_case(80'h7fff8000000000000000,0,16'h13ff,16'hd9e4,0,0,0,9);
        special_case(80'hffffc000000000000123,0,16'h03ff,16'hd9e5,0,0,3,15);
        // Pause/cancel while a valid unnormal is normalized in a work area.
        ordinary(16'hdbe3,0);ordinary(16'hdb28,80'h3fff8000000000000000);ordinary(16'hdb28,80'h40000000000000000001);
        start_command(16'hd8d1,0);while(dut.state!=21)tick();repeat(3)tick();step_enable=0;
        repeat(3)begin tick();require(busy && dut.state==21,"paused compare");end
        step_enable=1;ordinary(16'hd938,0);ordinary(16'hdbe3,0);
        repeat(100)tick();require(!response_valid && !busy && tag_word==16'hffff,"FNINIT cancels compare");
        $display("PASS compare slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
