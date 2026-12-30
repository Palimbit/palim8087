// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module unnormal_add_slice_tb #(parameter bit UNNORMAL_ZERO=1'b0, UNNORMAL_SPECIAL=1'b0, RAW_DENORMAL=1'b0);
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
    reg [319:0] vectors[0:16383];
    reg [4095:0] vector_path;
    reg [79:0] a,b,expected_data,inspected;
    reg [1:0] expected_tag,code;
    reg destination_indexed,pop_after,publish_result;
    reg [5:0] flags;
    reg unsupported;
    reg [15:0] cw,old_tags,expected_tags,opcode;
    reg [2:0] old_top,factor_slot,destination_slot;
    integer count,i,j,timeout,part,which,checks=0;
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
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d code %d expected %d",message,i,dut.state,response_code,code);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;request_pointer_valid=1;request_instruction_address={4'ha,bytes};request_operand_address={4'h2,bytes};#1;timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task finish_command(input [1:0] result_code,input [5:0] result_flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"response timeout");end
            require(response_code===result_code && response_exceptions===result_flags && !response_memory_write,"completion");
            response_ready=1;tick();response_ready=0;require(!response_valid,"single completion");
        end
    endtask
    task ordinary(input [15:0] bytes,input [79:0] data,input [5:0] result_flags);
        begin start_command(bytes,data);finish_command(0,result_flags);end
    endtask
    task load(input [79:0] data);
        begin ordinary(16'hdb28,data,(data[78:64]==15'h7fff && data[63:0]!=64'h8000000000000000) ? 6'd1 : 6'd0);end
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
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>16384)$fatal(1,"fixture count");
        $readmemh(vector_path,vectors,0,count-1);initialize=1;tick();initialize=0;
        for(i=0;i<count;i=i+1)begin
            {a,b,opcode,cw,expected_data,expected_tag,flags,unsupported,destination_indexed,pop_after}=vectors[i][282:0];
            code=unsupported ? 2'd1 : (flags & ~cw[5:0])!=0 ? 2'd2 : 2'd0;
            publish_result=!unsupported && !((UNNORMAL_SPECIAL || RAW_DENORMAL) && |(flags & ~cw[5:0] & 6'd7));
            ordinary(16'hdbe3,0,0);old_top=3'(i);factor_slot=old_top+3'd1;
            for(j=0;j<int'(old_top)+2;j=j+1)ordinary(16'hd9f7,0,0);
            load(b);load(a);ordinary(16'hdbe2,0,0);ordinary(16'hd928,{64'd0,cw},0);old_tags=tag_word;
            start_command(opcode,0);
            if(i%61==0)begin
                timeout=0;while(dut.state!=7)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"read-state timeout");end
                step_enable=0;repeat(3)begin tick();require(busy && !response_valid,"paused operand read");end
                step_enable=1;ordinary(16'hd928,{64'd0,(cw^16'h0c00)},0);
            end
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>300)$fatal(1,"result timeout");end
            require(response_numeric,"numeric discriminator");
            require(instruction_address==={4'ha,opcode} && instruction_opcode===opcode[10:0] &&
                    operand_address===20'h2db28 && pointer_defined_mask==7,"register arithmetic preserves last memory operand pointer");
            if(i%73==0)begin
                step_enable=0;repeat(3)begin tick();require(response_valid && !request_ready && response_code==code && response_exceptions==flags,"stable completion");end
                step_enable=1;
            end
            finish_command(code,flags);expected_tags=old_tags;destination_slot=destination_indexed ? factor_slot : old_top;
            if(publish_result)begin
                expected_tags[2*destination_slot+:2]=expected_tag;
                if(pop_after)expected_tags[2*old_top+:2]=3;
            end
            require(stack_top==(publish_result && pop_after ? factor_slot : old_top) && tag_word==expected_tags,"destination, circular TOP and pop policy");
            inspect(old_top);require(inspected== (publish_result && !destination_indexed ? expected_data : a),"exact ST0 or preserved source");
            inspect(factor_slot);require(inspected== (publish_result && destination_indexed ? expected_data : b),"exact indexed destination or preserved ST1");
            require(status_word[5:0]===flags && interrupt_pending==(code==2),"exception flags and pending IRQ");
        end
        // Abort both an input read and a result after two serial words.
        for(which=0;which<2;which=which+1)begin
            ordinary(16'hdbe3,0,0);
            if(UNNORMAL_SPECIAL)begin load(80'h7fff8000000000000000);load(80'h3fff4000000000000000);end
            else if(RAW_DENORMAL)begin load(80'd1);load(80'h3fff8000000000000000);end
            else if(UNNORMAL_ZERO)begin load(80'd0);load(80'h3fff4000000000000000);end
            else begin load(80'h3fff4000000000000000);load(80'h3fff8000000000000000);end
            start_command(16'hd8c1,0);timeout=0;
            while(!(which==0 ? dut.state==7 : dut.state==3 && dut.limb==2))begin
                tick();timeout=timeout+1;if(timeout>300)$fatal(1,"cancel-state timeout");
            end
            ordinary(16'hdbe3,0,0);repeat(200)tick();
            require(!response_valid && !busy && tag_word==16'hffff && stack_top==0,"FNINIT cancels unnormal addition without late completion");
        end
        $display("PASS unnormal add slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
