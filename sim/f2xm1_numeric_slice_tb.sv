// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_numeric_slice_tb #(parameter bit EXPANDED=0, GENERAL=0, GENERAL_PC0=0, GENERAL_PC53=0);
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
    reg [15:0] cw,old_tags,expected_tags;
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
    palim8087_numeric_slice #(.EXPERIMENTAL_FPTAN(1'b1),.EXPERIMENTAL_F2XM1(1'b1)) dut(.*);
    reg [191:0] vectors[0:32767];reg [4095:0] vector_path;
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
    reg rejected,full_stack,check_c1,c1_known,expected_c1,incoming_c1;
    reg [5:0] flags_before_compare;
    initial begin
        if(!$value$plusargs("vectors=%s",vector_path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures missing");
        if(count<1 || count>32768)$fatal(1,"fixture count");$readmemh(vector_path,vectors,0,count-1);
        initialize=1;tick();initialize=0;request_pointer_valid=1;request_operand_address=20'h54321;
        for(case_index=0;case_index<count;case_index=case_index+1)begin
            i=case_index;
            {angle,cw,expected_x,expected_top,expected_flags,expected_code,rejected,full_stack}=vectors[case_index][188:0];
            {expected_c1,c1_known,check_c1}=vectors[case_index][191:189];
            incoming_c1=!expected_c1;
            ordinary(16'hdbe3,0,0);
            for(j=0;j<8;j=j+1)ordinary(16'hdb28,80'h3fff8000000000000000+80'(j*4096),0);
            if(!full_stack)for(j=0;j<8;j=j+1)ordinary(16'hddc0+16'(j),0,0);
            for(j=0;j<=int'(expected_top);j=j+1)ordinary(16'hd9f7,0,0);
            if(full_stack)ordinary(16'hddc7,0,0);
            ordinary(16'hdb28,angle,0);ordinary(16'hd928,{64'd0,cw},0);
            if(check_c1)begin
                // Use a temporary value to establish the other raw C1
                // before entering the F2XM1 instruction under test.
                ordinary(16'hdb28,{incoming_c1,79'h3fff8000000000000000},0);
                ordinary(16'hd9e5,0,0);
                ordinary(16'hddc0,0,0);
                ordinary(16'hd9f7,0,0);
                require(status_word[9]===incoming_c1,"incoming raw C1");
            end
            old_top=stack_top;old_tags=tag_word;expected_tags=old_tags;
            if(!rejected && cw[4] && expected_x[78:64]==0 && |expected_x[63:0])
                expected_tags[2*old_top+:2]=2;
            require(old_top==expected_top,"physical TOP setup");
            for(j=0;j<8;j=j+1)begin inspect(3'(j));before_payload[j]=inspected;end
            old_dp=operand_address;request_instruction_address=20'h70000+20'(case_index);
            writes=0;monitor=1;changed_control=0;
            start_command(16'hd9f0,0);request_data=80'hffffffffffffffffffff;
            step_enable=0;repeat(2)begin tick();require(busy && !response_valid && !interrupt_pending,"paused read before compute");end
            step_enable=1;attempts=0;
            while(!response_valid)begin
                if(!changed_control && case_index%5==0 && dut.state==7 && dut.limb==2)begin
                    step_enable=1;ordinary(16'hd928,{64'd0,cw^16'h0c00},0);changed_control=1;
                    require(busy && !interrupt_pending,"CU control during source read");
                end else begin step_enable=(attempts%5)!=0;tick();end
                if((|status_word[5:4]) || interrupt_pending)require(writes==5 && (dut.state==5 || dut.state==0),"P only after full ST0 payload");
                if(check_c1 && writes!=5)require(status_word[9]===incoming_c1,"C1 only after full ST0 payload");
                attempts=attempts+1;if(attempts>(GENERAL ? 600 : 400))$fatal(1,"F2XM1 completion watchdog");
            end
            step_enable=0;repeat(3)begin tick();require(response_valid && writes==(rejected ? 0 : 5) && response_code==expected_code && response_exceptions==expected_flags,"stable held completion");end
            step_enable=1;monitor=0;require(response_numeric,"experimental numeric admission");
            finish_command(expected_code,expected_flags);
            require(writes==(rejected ? 0 : 5),"exact single payload write");
            require(stack_top==old_top && tag_word==expected_tags,"single result updates only its own tag");
            require(status_word[5:0]==expected_flags,"F2XM1 flags");
            if(check_c1)begin
                require(status_defined_mask[9]===c1_known,"F2XM1 C1 qualification");
                require(status_word[9]===(c1_known ? expected_c1 : incoming_c1),"F2XM1 C1 value");
            end
            require(interrupt_pending==(|(expected_flags & ~cw[5:0])),"unmasked U/P pending");
            require(interrupt_pin==((|(expected_flags & ~cw[5:0])) && !cw[7]),"IEM gates U/P pin");
            cpu_waiting=1;#1;require(busy==interrupt_pending,"WAIT after P");cpu_waiting=0;
            require(operand_address==old_dp && instruction_address==20'h70000+20'(case_index) && instruction_opcode==11'h1f0,"register pointer publication");
            for(j=0;j<8;j=j+1)begin
                inspect(3'(j));require(inspected==(!rejected && 3'(j)==old_top ? expected_x : before_payload[j]),"all physical payloads");
            end
            if(interrupt_pending)begin ordinary(16'hdbe2,0,0);require(!interrupt_pending && status_word[5:0]==0 && stack_top==old_top && tag_word==expected_tags,"FNCLEX recovery");end
            if(check_c1 && !rejected && expected_x==80'h00008000000000000000)begin
                ordinary(16'hd9e5,0,0);
                require((status_word & 16'h4700)===16'h4400,"FXAM sees the promoted form as denormal");
                ordinary(16'hdb28,80'h00018000000000000000,0);
                flags_before_compare=status_word[5:0];
                ordinary(16'hd8d1,0,2);
                require((status_word & 16'h4100)===16'h4000 && status_word[5:0]===(flags_before_compare|6'd2),
                        "promoted form compares equal with masked D");
                require(tag_word[2*old_top+:2]===2'd2,"compare preserves the special tag");
                inspect(old_top);
                require(inspected===expected_x,"compare preserves the promoted payload");
            end
            if(rejected)begin
                ordinary(16'hd928,80'h3ff,0);ordinary(16'hddc0,0,0);ordinary(16'hd9f7,0,0);
                ordinary(16'hdb28,80'h3f7f8000000000000000,0);start_command(16'hd9f0,0);finish_command(0,32);
                inspect(stack_top);require(inspected==80'h3f7eb17217f7d1cf79ac,"child recovery without reset");
            end
        end
        // Unsupported empty and special tags are laboratory rejections, not native I claims.
        for(i=0;i<2;i=i+1)begin
            ordinary(16'hdbe3,0,0);
            if(i==1)ordinary(16'hdb28,80'h7fff8000000000000000,0);
            old_ip=instruction_address;old_dp=operand_address;old_top=stack_top;old_tags=tag_word;
            start_command(16'hd9f0,0);require(!response_numeric,"unsupported source is not admitted");finish_command(1,0);
            require(stack_top==old_top && tag_word==old_tags && status_word[5:0]==0 && instruction_address==old_ip && operand_address==old_dp,"unsupported source metadata");
        end
        // FNINIT cancels computation and partial single-register writes.
        for(i=0;i<2;i=i+1)begin
            ordinary(16'hdbe3,0,0);ordinary(16'hdb28,80'h3f7f8000000000000000,0);
            start_command(16'hd9f0,0);timeout=0;
            while(!((i==0 && dut.state==31) || (i==1 && dut.state==3 && dut.limb==2)))begin
                tick();timeout=timeout+1;if(timeout>300)$fatal(1,"cancel point watchdog");
            end
            ordinary(16'hdbe3,0,0);require(stack_top==0 && tag_word==16'hffff && !interrupt_pending,"FNINIT cancellation metadata");
            repeat(100)begin tick();require(!response_valid && !busy,"no stale canceled completion");end
            ordinary(16'hdb28,80'h3f7f8000000000000000,0);start_command(16'hd9f0,0);finish_command(0,32);
            inspect(stack_top);require(inspected==80'h3f7eb17217f7d1cf79ac,"post-cancel data");
        end
        // Exercise both children and one/two-result paths without initialization between them.
        ordinary(16'hdbe3,0,0);ordinary(16'hdb28,80'h3ffe8000000000000000,0);
        start_command(16'hd9f2,0);finish_command(0,32);
        require(stack_top==6,"mixed FPTAN push");
        inspect(6);require(inspected==80'h3fffbc7a42bfe564e79e,"mixed first X");
        inspect(7);require(inspected==80'h3ffecdee79a3d9a66cee,"mixed first Y");
        start_command(16'hd9f0,0);finish_command(1,0);require(stack_top==6,"mixed unsupported F2XM1");
        ordinary(16'hdb28,80'h3f7f8000000000000000,0);start_command(16'hd9f0,0);finish_command(0,32);
        require(stack_top==5,"mixed F2XM1 no push");inspect(5);require(inspected==80'h3f7eb17217f7d1cf79ac,"mixed F2XM1 data");
        start_command(16'hd9f2,0);finish_command(0,32);require(stack_top==4,"mixed second FPTAN push");
        inspect(4);require(inspected==80'h3fff8000000000000000,"mixed tiny X");
        inspect(5);require(inspected==80'h3f7eb17217f7d1cf79ac,"mixed tiny Y");
        inspect(6);require(inspected==80'h3fffbc7a42bfe564e79e,"mixed preserved X");
        inspect(7);require(inspected==80'h3ffecdee79a3d9a66cee,"mixed preserved Y");
        ordinary(16'hdb28,80'h80000000000000000000,0);old_top=stack_top;
        start_command(16'hd9f0,0);finish_command(0,0);
        inspect(stack_top);require(inspected==80'h80000000000000000000 && stack_top==old_top && status_word[5:0]==32,"signed zero preserves old sticky P");
        $display("PASS F2XM1 numeric slice: %0d checks, %0d vectors",checks,count);$finish;
    end
endmodule
