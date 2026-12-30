// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module round_c1_tb #(parameter bit ENABLED=1'b1,parameter bit FBSTP_FRACTIONAL=1'b0,parameter bit F2XM1=1'b0,parameter bit FPTAN=1'b0,parameter bit FPREM_CC=1'b1,parameter bit WITNESS_LAST=1'b0,parameter bit FPATAN_PC64_GAP33=1'b0,parameter bit FPATAN_SUB33=1'b0,parameter bit FPATAN_PC64_TABLE=1'b0,parameter bit FPATAN_PC64_GAP31=1'b0,parameter bit FPATAN_PC64_GENERAL=1'b0,parameter bit FPATAN_PC64_FIRST_ROTATION=1'b0,parameter bit FPATAN_PC64_D14=1'b0,parameter bit FPATAN_PC64_VECTORING=1'b0,parameter bit FPATAN_NO_ROTATION=1'b0,parameter bit FPATAN_ZERO_Y=1'b0,parameter bit FPATAN_SIGNED=1'b0,parameter bit FPATAN_RAW_SPECIAL=1'b0,parameter bit FPATAN_TINY=(FPATAN_PC64_GAP33 || FPATAN_SUB33 || FPATAN_PC64_TABLE || FPATAN_PC64_GAP31 || FPATAN_PC64_GENERAL || FPATAN_PC64_FIRST_ROTATION || FPATAN_PC64_D14 || FPATAN_PC64_VECTORING || FPATAN_NO_ROTATION || FPATAN_ZERO_Y || FPATAN_SIGNED || FPATAN_RAW_SPECIAL));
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
    reg pointer_power_initialize=0;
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
    palim8087_numeric_slice #(.STORE_COMMIT_RESPONSE(1'b1),.EXPERIMENTAL_ROUND_C1(ENABLED),.EXPERIMENTAL_FPATAN_TINY(FPATAN_TINY),
        .EXPERIMENTAL_FPATAN_PC64_GAP33(FPATAN_PC64_GAP33),
        .EXPERIMENTAL_FPATAN_SUB33(FPATAN_SUB33),
        .EXPERIMENTAL_FPATAN_PC64_TABLE(FPATAN_PC64_TABLE),
        .EXPERIMENTAL_FPATAN_PC64_GAP31(FPATAN_PC64_GAP31),
        .EXPERIMENTAL_FPATAN_PC64_GENERAL(FPATAN_PC64_GENERAL),
        .EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION(FPATAN_PC64_FIRST_ROTATION),
        .EXPERIMENTAL_FPATAN_PC64_D14(FPATAN_PC64_D14),
        .EXPERIMENTAL_FPATAN_PC64_VECTORING(FPATAN_PC64_VECTORING),
        .EXPERIMENTAL_FPATAN_NO_ROTATION(FPATAN_NO_ROTATION),
        .EXPERIMENTAL_FPATAN_ZERO_Y(FPATAN_ZERO_Y),
        .EXPERIMENTAL_FPATAN_SIGNED(FPATAN_SIGNED),
        .EXPERIMENTAL_FPATAN_RAW_SPECIAL(FPATAN_RAW_SPECIAL),
        .EXPERIMENTAL_F2XM1(F2XM1),.EXPERIMENTAL_FPTAN(FPTAN),
        .EXPERIMENTAL_FBSTP_FRACTIONAL(FBSTP_FRACTIONAL),
        .EXPERIMENTAL_LOGARITHM(1'b1)) dut(.*);

    // FPTAN rows add X, pushed above the Y written to dest, in the top 80 bits.
    // FPREM rows put the expected status word there instead: its C0-C3 are checked.
    reg [947:0] vectors[0:16383];
    reg [79:0] second;
    reg tangent;
    reg [751:0] image;
    reg [4095:0] path;
    reg [15:0] op,expected_tags;
    reg [79:0] result,inspected;
    reg [1:0] result_tag,code;
    reg [5:0] flags;
    reg [2:0] dest,old_top;
    reg pop;
    reg [3:0] store_size;
    reg qualified,want_c1,seed_c1,expected_c1;
    reg monitor=0,seen=0,will_commit;
    integer count,i,part,limit,index,checks=0,commits=0;
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)
            $fatal(1,"C1 case %0d state %0d: %s; SW=%04x expected C1=%b code=%0d/%0d flags=%02x/%02x",i,dut.state,why,status_word,expected_c1,response_code,code,response_exceptions,flags);end
    endtask
    task tick;
        begin
            @(posedge clk);
            will_commit=monitor && dut.neu_ready && step_enable && !dut.control_commit &&
                ((dut.state==dut.METADATA && !dut.needs_pop && !dut.exchange_more) ||
                 (dut.state==dut.POP_METADATA && !(dut.compare_kind && dut.pop_twice)));
            #1;
            if(monitor)begin
                if(FPATAN_ZERO_Y && op==16'hd9f3 && image[270:192]==79'd0)
                    check(!dut.arithmetic.request_valid && !dut.arithmetic_valid && !dut.fpatan_common_valid,
                          "zero endpoint never starts either divider");
                if(will_commit)begin
                    check(!seen,"only one final metadata edge");
                    seen=1;commits=commits+1;
                end
                if(FPREM_CC || op!=16'hd9f8 || !seen)
                    check(status_word[9]===(seen ? expected_c1 : seed_c1),"C1 changes only on final metadata");
                if(!(op==16'hd9f8 && seen))
                    check((status_word&16'h4500)==(image[31:16]&16'h4500),"C0/C2/C3 raw values preserved");
            end
        end
    endtask
    task start(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;
            request_valid=1;request_pointer_valid=1;request_instruction_address=20'h80000;
            request_operand_address=20'h50001;step_enable=1;#1;limit=0;
            while(!request_ready && limit<1000)begin tick();limit=limit+1;end
            check(request_ready,"command admission");tick();request_valid=0;
        end
    endtask
    task wait_response;
        begin
            limit=0;
            while(!response_valid && limit<1000)begin
                step_enable=limit%5!=2;tick();limit=limit+1;
            end
            step_enable=1;
            check(response_valid,"bounded response");
        end
    endtask
    task drain;
        begin response_ready=1;tick();response_ready=0;end
    endtask
    task restore;
        integer n;
        begin
            monitor=0;seen=0;
            start(16'hdbe3,0);wait_response();check(response_code==0,"initialize");drain();
            start(16'hdd20,0);
            index=0;limit=0;
            while(index<47 && limit<3000)begin
                context_memory_read_data=image[16*index+:16];
                context_memory_read_valid=limit%5!=3;
                step_enable=limit%7!=4;#1;
                n=int'(context_memory_read_ready && context_memory_read_valid);
                tick();index=index+n;limit=limit+1;
            end
            check(index==47,"whole FRSTOR accepted");
            context_memory_read_valid=0;step_enable=1;wait_response();
            check(response_code==0 && !response_numeric,"FRSTOR completion");drain();
            check(status_word===image[31:16] && control_word===image[15:0] &&
                  tag_word===image[47:32],"seeded architectural state");
        end
    endtask
    task inspect(input [2:0] slot);
        begin
            inspected=0;inspect_slot=slot;
            for(part=0;part<5;part=part+1)begin
                inspect_limb=3'(part);inspect_valid=1;#1;
                check(inspect_ready,"register inspection");
                tick();inspect_valid=0;
                check(inspect_response_valid && !inspect_response_error,"inspection reply");
                inspected[16*part+:16]=inspect_response_data;
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    task exercise;
        begin
            restore();
            old_top=image[29:27];seed_c1=image[25];expected_c1=ENABLED && qualified ? want_c1 : seed_c1;
            expected_tags=image[47:32];
            seen=0;monitor=1;start(op,0);wait_response();
            if(store_size!=0)begin
                check(response_numeric && response_memory_write && response_code==code &&
                      response_memory_bytes==store_size && response_memory_data===result,"store proposal");
                check(!seen && stack_top==old_top && tag_word===image[47:32] && status_word[5:0]==0,
                      "no metadata before store acceptance");
                repeat(4)begin tick();check(response_valid && response_memory_write && !seen,"held packet");end
                step_enable=0;drain();
                repeat(3)begin tick();check(!seen && stack_top===old_top && status_word[9]==seed_c1,
                    "acknowledged store does not bypass disabled service edge");end
                step_enable=1;wait_response();
            end
            check(response_numeric && !response_memory_write && response_code===code && (response_exceptions|image[21:16])===flags,
                  "final response");
            check(seen && (status_word[9]==expected_c1 || (!FPREM_CC && op==16'hd9f8)) && status_word[5:0]==flags,
                  "flags and C1 final");
            // F2XM1 writes C1 through its condition codes, as it always did.
            if(op!=16'hd9f8)check(status_defined_mask[9]==(op==16'hd9f0),"empirical raw C1 does not invent defined-bit guarantee");
            else if(FPREM_CC)check((status_word&16'h4500)==(second[15:0]&16'h4500),"FPREM C0/C2/C3");
            monitor=0;
            repeat(2)begin tick();check(response_valid && (status_word[9]==expected_c1 || (!FPREM_CC && op==16'hd9f8)),"held final response");end
            drain();
            tangent=op==16'hd9f2;
            if(store_size==0) expected_tags[2*dest+:2]=result_tag;
            if(pop) expected_tags[2*old_top+:2]=3;
            if(tangent) expected_tags[2*3'(old_top-1)+:2]=0;
            check(tag_word===expected_tags && stack_top===(pop ? 3'(old_top+1) : tangent ? 3'(old_top-1) : old_top),"destination tag and final TOP");
            check(interrupt_pending===(code==2),"pending after P and IEM");
            inspect(dest);
            check(inspected===(store_size==0 ? result : image[191:112]),"exact destination or preserved source");
            if(tangent)begin inspect(3'(old_top-1));check(inspected===second,"pushed X");end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count) || count<1 || count>16384)
            $fatal(1,"C1 fixture missing");
        // With WITNESS_LAST the fixture carries one extra row for the cancellation witness.
        $readmemh(path,vectors,0,count-1+int'(WITNESS_LAST));
        initialize=1;pointer_power_initialize=1;tick();initialize=0;pointer_power_initialize=0;
        for(i=0;i<count;i=i+1)begin
            {second,image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[i];
            exercise();
        end
        // First corpus row is an increment witness; cancel after two
        // written limbs, before any retirement. No stale C1 on next job.
        {second,image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[WITNESS_LAST ? count : 0];
        restore();seed_c1=image[25];expected_c1=ENABLED && qualified ? want_c1 : seed_c1;
        monitor=1;seen=0;start(op,0);
        limit=0;while(!(dut.state==dut.WRITE_RESPONSE && dut.limb==2) && limit<1000)begin tick();limit=limit+1;end
        check(limit<1000 && !seen && status_word[9]==seed_c1,"FNINIT witness before retirement");
        monitor=0;start(16'hdbe3,0);wait_response();check(response_code==0,"FNINIT cancels");drain();
        repeat(100)begin tick();check(status_word[9]==0 && !response_valid && !busy && tag_word==16'hffff,
                                     "no stale C1 or retirement after cancellation");end
        exercise();
        $display("PASS rounding C1: %0d checks, %0d vectors, %0d final commits",checks,count,commits);
        $finish;
    end
endmodule
