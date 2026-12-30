// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module remainder_slice_tb;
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
    reg [287:0] vectors[0:16383];
    reg [4095:0] vector_path;
    reg [79:0] a,b,expected_data,inspected;
    reg [1:0] ta,tb,expected_tag,code;
    reg [3:0] prior_cc,prior_valid,expected_cc,expected_cm,actual_cc,actual_cm;
    reg um,dm,im,unsupported,before_exception;
    reg [5:0] flags;
    reg [7:0] cycles;
    reg [15:0] cw,old_tags,expected_tags,baseline_status,baseline_mask,forced_status,forced_mask;
    reg [2:0] old_top,factor_slot;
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
    function automatic [15:0] cc_word(input [3:0] bits_in);
        cc_word={1'b0,bits_in[3],3'b0,bits_in[2:0],8'd0};
    endfunction
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d state %0d code %d expected %d",message,i,dut.state,response_code,code);end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;timeout=0;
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
            {a,b,ta,tb,prior_cc,prior_valid,um,dm,im,expected_data,expected_tag,flags,unsupported,expected_cc,expected_cm,cycles}=vectors[i][279:0];
            cw=16'h00ec|{15'd0,im}|({15'd0,dm}<<1)|({15'd0,um}<<4)|({14'd0,vectors[i][283:282]}<<8)|({14'd0,vectors[i][281:280]}<<10);
            code=unsupported ? 2'd1 : (flags & ~cw[5:0])!=0 ? 2'd2 : 2'd0;
            before_exception=|(flags[1:0] & ~cw[1:0]);
            ordinary(16'hdbe3,0,0);old_top=3'(i);factor_slot=old_top+3'd1;
            for(j=0;j<int'(old_top)+2;j=j+1)ordinary(16'hd9f7,0,0);
            load(b);load(a);
            if(ta==3)ordinary(16'hddc0,0,0);
            if(tb==3)ordinary(16'hddc1,0,0);
            ordinary(16'hdbe2,0,0);ordinary(16'hd928,{64'd0,cw},0);
            old_tags=tag_word;baseline_status=status_word;baseline_mask=status_defined_mask;
            // Inject prior condition metadata at acceptance, as future FLDENV
            // can provide. Numerical operands still enter through real loads.
            forced_status=(status_word&~16'h4700)|cc_word(prior_cc);
            forced_mask=(status_defined_mask&~16'h4700)|cc_word(prior_valid);
            force dut.status_word=forced_status;force dut.status_defined_mask=forced_mask;
            start_command(16'hd9f8,0);release dut.status_word;release dut.status_defined_mask;
            if(cycles>6 && i%83==0)begin
                while(dut.state!=25)tick();step_enable=0;
                repeat(3)begin tick();require(busy && !response_valid,"paused remainder kernel");end
                step_enable=1;ordinary(16'hd928,{64'd0,(cw^16'h0c00)},0);
            end
            timeout=0;while(!response_valid)begin tick();timeout=timeout+1;if(timeout>350)$fatal(1,"result timeout");end
            require(response_numeric,"numeric discriminator");
            if(i%73==0)begin
                step_enable=0;repeat(3)begin tick();require(response_valid && !request_ready && response_code==code && response_exceptions==flags,"stable completion");end
                step_enable=1;
            end
            finish_command(code,flags);expected_tags=old_tags;
            if(!unsupported && !before_exception)expected_tags[2*old_top +: 2]=expected_tag;
            require(stack_top==old_top && tag_word==expected_tags,"only ST0 tag may change; TOP preserved");
            inspect(old_top);require(inspected==(unsupported || before_exception ? a : expected_data),"exact remainder or preserved input");
            inspect(factor_slot);require(inspected==b,"modulus preserved");
            actual_cc={status_word[14],status_word[10:8]};actual_cm={status_defined_mask[14],status_defined_mask[10:8]};
            if(unsupported)require((status_word&16'h4700)==(baseline_status&16'h4700) && (status_defined_mask&16'h4700)==(baseline_mask&16'h4700),"unsupported preserves actual condition state");
            // Measured on an Intel D8087-2: an unmasked I or D clears C1 and C2 and
            // keeps C0 and C3; a masked I clears all four.
            else if(before_exception)require(actual_cc==({baseline_status[14],baseline_status[10:8]}&4'b1001) &&
                actual_cm==(({baseline_mask[14],baseline_mask[10:8]}&4'b1001)|4'b0110),"trapped I/D clears C1 and C2");
            else if(flags[0])require(actual_cm==4'hf && actual_cc==0,"masked I clears C0-C3");
            else begin
                require(actual_cm==expected_cm && ((actual_cc^expected_cc)&expected_cm)==0,"quotient bits and prior validity propagation");
                require(actual_cc==expected_cc,"knowledge bookkeeping must not suppress raw history bits");
            end
            require(interrupt_pending==(code==2),"underflow interrupt after result");
        end
        // Actual instruction chains: FXAM establishes the negative sign bit,
        // compare preserves it. A later quotient-0 FPREM overwrites C0-C3 with
        // zero: the D8087-2 does not carry the table 4b history.
        for(which=0;which<5;which=which+1)begin
            ordinary(16'hdbe3,0,0);
            load(80'h40018000000000000000); // +4, retained final modulus
            if(which==4)load(80'h4000c000000000000000); // +3 for double pop
            if(which>=3)load(80'h3fff8000000000000000); // +1 after pop
            load(80'hbfffe000000000000000); // -1.75
            ordinary(16'hd9e5,0,0);
            require({status_word[14],status_word[10:8]}==6 && {status_defined_mask[14],status_defined_mask[10:8]}==15,"FXAM establishes all CC");
            case(which)
                0:ordinary(16'hd8d1,0,0); // FCOM ST1
                1:ordinary(16'hd9e4,0,0); // FTST
                2:ordinary(16'hd810,80'h40800000,0); // FCOM real32 +4
                3:ordinary(16'hd8d9,0,0); // FCOMP ST1
                4:ordinary(16'hded9,0,0); // FCOMPP
            endcase
            require({status_word[14],status_word[10:8]}==7 && {status_defined_mask[14],status_defined_mask[10:8]}==15,"comparison preserves known C2 and C1 across pop forms");
            ordinary(16'hd9f8,0,0);
            require({status_word[14],status_word[10:8]}==0 && {status_defined_mask[14],status_defined_mask[10:8]}==15,"FPREM quotient 0 clears C0-C3");
            inspect(stack_top);
            require(inspected==(which<3 ? 80'hbfffe000000000000000 : which==3 ? 80'h3fff8000000000000000 : 80'h4000c000000000000000),"chain remainder exact");
        end
        // A masked invalid comparison pops, keeps the prior known sign field,
        // and survives FNCLEX before the following finite remainder.
        ordinary(16'hdbe3,0,0);load(80'h40018000000000000000);load(80'h3fff8000000000000000);
        load(80'hffffc000000000000123);ordinary(16'hdbe2,0,0);ordinary(16'hd9e5,0,0);
        start_command(16'hd8d9,0);finish_command(0,1);
        require({status_word[14],status_word[10:8]}==11 && {status_defined_mask[14],status_defined_mask[10:8]}==15,"masked NAN comparison preserves known C1/C2 and pops");
        ordinary(16'hdbe2,0,0);ordinary(16'hd9f8,0,0);
        require({status_word[14],status_word[10:8]}==0 && {status_defined_mask[14],status_defined_mask[10:8]}==15,"remainder after a masked compare clears C0-C3");
        inspect(stack_top);require(inspected==80'h3fff8000000000000000,"masked invalid pop leaves the finite remainder operands");
        // Preservation does not promote previously unknown bits to known.
        ordinary(16'hdbe3,0,0);load(80'h40018000000000000000);load(80'hbfffe000000000000000);
        ordinary(16'hd8d1,0,0);
        require({status_defined_mask[14],status_defined_mask[10:8]}==9,"unseeded compare only defines C3/C0");
        // Empty FXAM is the contrasting case: its C2/C1 are unqualified.
        ordinary(16'hd9e5,0,0);ordinary(16'hddc0,0,0);ordinary(16'hd9e5,0,0);
        require({status_defined_mask[14],status_defined_mask[10:8]}==9 && (status_word&16'h4100)==16'h4100,"empty FXAM does not certify C2/C1");
        // Cancel during reads, reduction and partial payload writes.
        for(which=0;which<3;which=which+1)begin
            ordinary(16'hdbe3,0,0);load(80'h3fff8000000000000001);load(80'h403effffffffffffffff);
            start_command(16'hd9f8,0);
            if(which==0)begin while(dut.state!=7)tick();end
            else if(which==1)begin while(dut.state!=25)tick();end
            else begin while(!(dut.state==3 && dut.limb==2))tick();end
            ordinary(16'hdbe3,0,0);repeat(150)tick();
            require(!response_valid && !busy && tag_word==16'hffff && stack_top==0,"FNINIT cancels remainder without late writes or completion");
        end
        $display("PASS remainder slice: %0d checks, %0d sequences",checks,count);$finish;
    end
endmodule
