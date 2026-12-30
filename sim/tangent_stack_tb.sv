// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module tangent_stack_tb;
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
        initialize=1;tick();initialize=0;
        for(instruction_kind=0;instruction_kind<2;instruction_kind=instruction_kind+1)
        for(pc=0;pc<4;pc=pc+1)for(rc=0;rc<4;rc=rc+1)
        for(im=0;im<2;im=im+1)for(iem=0;iem<2;iem=iem+1)
        for(source_class=0;source_class<4;source_class=source_class+1)
        for(destination_full=0;destination_full<2;destination_full=destination_full+1)
        for(top_index=0;top_index<8;top_index=top_index+1)if(instruction_kind==0 || source_class==0 || destination_full!=0)begin
            tested_opcode=instruction_kind==0 ? 16'hd9f2 : 16'hd9f4;
            ordinary(16'hdbe3,0,0);
            request_pointer_valid=1;request_instruction_address=20'h11111;request_operand_address=20'habcde;
            for(j=0;j<8;j=j+1)begin
                slot=7-j;raw=80'h40028000000000000000+(80'(slot)<<56);
                if(slot==top_index && source_class==2)raw=0;
                if(slot==top_index && source_class==3)raw=80'h7fff8000000000000000;
                ordinary(16'hdb28,raw,0);
            end
            for(j=0;j<top_index;j=j+1)ordinary(16'hd9f7,0,0);
            if(source_class==0)ordinary(16'hddc0,0,0);
            if(!destination_full)ordinary(16'hddc7,0,0);
            cw=16'h007e | (16'(pc)<<8) | (16'(rc)<<10) | 16'(im) | (16'(iem)<<7) | (16'(i%2)<<12);
            ordinary(16'hd928,{64'd0,cw},0);
            old_top=stack_top;new_top=old_top-3'd1;old_tags=tag_word;
            require(old_top==3'(top_index),"all physical TOP positions");
            for(j=0;j<8;j=j+1)begin inspect(3'(j));before_payload[j]=inspected;end
            old_ip=instruction_address;old_dp=operand_address;old_opcode=instruction_opcode;old_pointer_mask=pointer_defined_mask;
            admitted=(source_class==0 || destination_full!=0) && (!im || destination_full!=0);
            code=admitted ? (im ? 2'd0 : 2'd2) : 2'd1;flags=admitted ? 6'd1 : 6'd0;
            request_instruction_address=20'h20000+20'(i);request_operand_address=20'h54321;
            start_command(tested_opcode,0);
            if(admitted && im)begin
                step_enable=0;repeat(3)begin tick();require(stack_top==old_top && tag_word==old_tags && busy,"pause before invalid overwrite");end
                step_enable=1;
                timeout=0;while(!(dut.state==3 && dut.limb==2))begin
                    require(!response_valid,"admitted overflow must reach its numeric write");
                    tick();timeout=timeout+1;if(timeout>100)$fatal(1,"write phase timeout");
                end
                ordinary(16'hd928,{64'd0,(cw^16'h0c00)},0);
                require(busy,"CU overtakes incomplete stack response");
            end
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"completion timeout");end
            require(response_numeric==(admitted || instruction_kind!=0),"qualified admission only");
            if(i%17==0)begin
                step_enable=0;repeat(3)begin tick();require(response_valid && response_code==code && response_exceptions==flags && !request_ready,"held reply cannot replay");end
                step_enable=1;
            end
            finish_command(code,flags);
            require(status_word[5:0]==flags,"I before P, no invented D/U or P");
            require(interrupt_pending==(admitted && !im),"unmasked invalid pending");
            require(interrupt_pin==(admitted && !im && !iem),"original IEM gates external interrupt");
            cpu_waiting=1;#1;require(busy==(admitted && !im),"WAIT sees pending I");cpu_waiting=0;
            require(operand_address==old_dp,"register instruction preserves DP");
            if(admitted || instruction_kind!=0)require(instruction_address==20'h20000+20'(i) && instruction_opcode=={3'b001,tested_opcode[7:0]},"accepted NEU IP/opcode");
            else require(instruction_address==old_ip && instruction_opcode==old_opcode && pointer_defined_mask==old_pointer_mask,"unsupported numeric path preserves pointer knowledge");
            if(admitted && im)begin
                require(stack_top==new_top && tag_word[2*new_top +: 2]==2,"one masked-overflow push");
                require((tag_word | (16'd3 << (2*new_top)))==(old_tags | (16'd3 << (2*new_top))),"only destination tag changes");
            end else require(stack_top==old_top && tag_word==old_tags,"no stack publication on before-I or unsupported pair");
            ordinary(16'hdbe2,0,0);
            for(j=0;j<8;j=j+1)begin
                inspect(3'(j));require(inspected==((admitted && im && j==int'(new_top)) ? 80'hffffc000000000000000 : before_payload[j]),"exact destination-only overwrite, source remains intact");
            end
            i=i+1;
        end
        // FNINIT after partial overwrite invalidates the whole stack and
        // prevents the abandoned operation from publishing a tag or reply.
        for(top_index=0;top_index<8;top_index=top_index+1)begin
            ordinary(16'hdbe3,0,0);
            for(j=0;j<8;j=j+1)ordinary(16'hd9e8,0,0);
            for(j=0;j<top_index;j=j+1)ordinary(16'hd9f7,0,0);
            start_command(16'hd9f2,0);timeout=0;
            while(!(dut.state==3 && dut.limb==2))begin tick();timeout=timeout+1;if(timeout>100)$fatal(1,"cancel phase timeout");end
            ordinary(16'hdbe3,0,0);repeat(30)tick();
            require(tag_word==16'hffff && stack_top==0 && !busy && !response_valid,"FNINIT cancels partially written stack response");
        end
        $display("PASS tangent stack: %0d checks, %0d cases",checks,i);$finish;
    end
endmodule
