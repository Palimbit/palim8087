// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module numeric_slice_tb;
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
    reg [191:0] sequences[0:7];
    reg [4095:0] sequence_path;
    reg [7:0] sample_opcode,sample_modrm;
    reg [63:0] sample_data;
    reg [79:0] sample_expected,expected_slots[0:7];
    reg [1:0] sample_tag;
    reg [5:0] sample_flags;
    reg [15:0] expected_tags;
    reg [79:0] inspected;
    reg [15:0] held_inspection;
    reg [1:0] held_code;
    reg [5:0] held_flags;
    reg [7:0] held_cycles;
    reg [2:0] saved_top;
    integer i,j,timeout,checks=0,accepted_writes=0,published_loads=0;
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
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s check %0d state %0d",message,checks,dut.state);end
    endtask
    task reset_all;
        begin
            initialize=1;tick();initialize=0;request_valid=0;response_ready=0;
            inspect_valid=0;inspect_response_ready=0;step_enable=1;cpu_waiting=0;
        end
    endtask
    task start_command(input [15:0] bytes,input [79:0] data);
        begin
            request_opcode=bytes[15:8];request_modrm=bytes[7:0];request_data=data;request_valid=1;#1;
            timeout=0;
            while(!request_ready)begin tick();timeout=timeout+1;if(timeout>200)$fatal(1,"request timeout");end
            tick();request_valid=0;
        end
    endtask
    task wait_response(input [1:0] code,input [5:0] flags);
        begin
            timeout=0;
            while(!response_valid)begin tick();timeout=timeout+1;if(timeout>200)$fatal(1,"response timeout");end
            require(response_code===code && response_exceptions===flags,"completion code/exception flags");
        end
    endtask
    task drain_response;
        begin response_ready=1;tick();response_ready=0;require(!response_valid,"completion consumed once");end
    endtask
    task command(input [15:0] bytes,input [63:0] data);
        begin start_command(bytes,data);wait_response(0,0);require(!response_numeric,"CU completion identified");drain_response();end
    endtask
    task inspect_register(input [2:0] slot);
        integer part;
        begin
            inspected=0;
            for(part=0;part<5;part=part+1)begin
                inspect_slot=slot;inspect_limb=part;inspect_valid=1;inspect_response_ready=0;#1;
                require(inspect_ready,"inspection accepts only idle RAM");tick();inspect_valid=0;
                require(inspect_response_valid && !inspect_response_error,"inspection response");
                inspected[16*part +: 16]=inspect_response_data;
                inspect_response_ready=1;tick();inspect_response_ready=0;
                require(!inspect_response_valid,"inspection consumed once");
            end
        end
    endtask
    // Independent commit-order invariant: no tag/TOP publication until five
    // payload handshakes. Aborts must not publish a partially written register.
    always @(posedge clk)begin
        if(initialize || dut.cancel_load)accepted_writes=0;
        else begin
            if(dut.load_begin)accepted_writes=0;
            if(dut.writing && dut.ram_request_ready)accepted_writes=accepted_writes+1;
            if(dut.metadata_accept && dut.commit_payload)begin
                if(accepted_writes!=5)$fatal(1,"payload publication before all five writes");
                published_loads=published_loads+1;
            end
            if(dut.metadata_accept && !dut.commit_payload && accepted_writes!=0)$fatal(1,"unexpected writes on aborted load");
        end
    end
    initial begin
        if(!$value$plusargs("sequences=%s",sequence_path))$fatal(1,"missing sequence vectors");
        $readmemh(sequence_path,sequences);
        reset_all();expected_tags=16'hffff;
        // Fill every physical slot, checking exact values and tag order.
        for(i=0;i<8;i=i+1)begin
            {sample_opcode,sample_modrm,sample_data,sample_expected,sample_tag,sample_flags}=sequences[i][167:0];
            saved_top=stack_top;
            start_command({sample_opcode,sample_modrm},sample_data);
            require(busy && stack_top===saved_top,"load begins busy without publishing TOP");
            wait_response(0,sample_flags);
            require(response_numeric,"load completion identified");
            expected_slots[7-i]=sample_expected;expected_tags[2*(7-i)+:2]=sample_tag;
            require(stack_top===(7-i) && tag_word===expected_tags && !busy,"load publishes TOP and tag together");
            require(!response_cycles_saturated && response_cycles>=12,"measured internal load latency");
            if(i==0)begin
                held_code=response_code;held_flags=response_exceptions;held_cycles=response_cycles;
                request_opcode=8'hdb;request_modrm=8'he3;request_valid=1;
                repeat(3)begin #1;require(!request_ready && response_valid,"held result blocks new command");tick();
                    require(response_code===held_code && response_exceptions===held_flags && response_cycles===held_cycles,"completion fields stable");end
                request_valid=0;
            end
            drain_response();inspect_register(7-i);
            require(inspected===sample_expected,"loaded 80-bit payload exact");
        end
        require(status_word[5:0]===2,"masked denormal exception retained");
        // Full-stack invalid takes precedence over a denormal input.
        start_command(16'hd900,64'd1);wait_response(0,1);drain_response();
        expected_slots[7]=80'hffffc000000000000000;expected_tags[15:14]=2;
        require(stack_top===7 && tag_word===expected_tags && !interrupt_pending,"masked stack overflow");
        for(i=0;i<8;i=i+1)begin inspect_register(i);require(inspected===expected_slots[i],"overflow touches only destination");end
        // Unmask invalid after clearing old flags. Abort leaves prior payload,
        // TOP and tags intact while recording a pending interrupt.
        command(16'hdbe2,0);command(16'hd928,64'h03fe);saved_top=stack_top;
        start_command(16'hdf00,7);wait_response(2,1);drain_response();
        require(stack_top===saved_top && tag_word===expected_tags && busy && interrupt_pending && !interrupt_pin,"unmasked overflow abort");
        cpu_waiting=1;#1;require(interrupt_pin,"pending overflow WAIT rescue");cpu_waiting=0;
        inspect_register(6);require(inspected===expected_slots[6],"abort does not overwrite target");
        command(16'hdbe2,0);require(!busy && !interrupt_pending,"clear after abort");
        // Every original NaN raises I; no modern quiet/signaling split is
        // assumed. A masked load preserves the payload, an unmasked one aborts.
        reset_all();start_command(16'hdd00,64'h7ff8000000000001);wait_response(0,1);drain_response();
        inspect_register(7);require(inspected===80'h7fffc000000000000800 && tag_word[15:14]==2,"masked NaN load preserves payload");
        reset_all();command(16'hd928,64'h03fe);
        start_command(16'hdd00,64'h7ff8000000000001);wait_response(2,1);drain_response();
        require(stack_top==0 && tag_word==16'hffff && interrupt_pending,"unmasked NaN load aborts");
        reset_all();start_command(16'hdd00,64'hfff0000000000000);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===80'hffff8000000000000000 && tag_word[15:14]==2,"infinity load");
        reset_all();start_command(16'hdb28,80'h40000000000000000001);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===80'h40000000000000000001 && tag_word[15:14]==0,"temporary unnormal load retains significance");
        reset_all();start_command(16'hdb28,80'd1);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===80'd1 && tag_word[15:14]==2,"temporary denormal copy");
        reset_all();start_command(16'hdf20,80'hff000000000000000000);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===80'h80000000000000000000 && tag_word[15:14]==1,"BCD negative zero ignores unused sign-byte bits");
        reset_all();start_command(16'hdf20,80'h00999999999999999999);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===80'h403ade0b6b3a763ffff0 && tag_word[15:14]==0,"exact 18-digit BCD maximum");
        reset_all();start_command(16'hdf20,80'h00a00000000000000000);wait_response(1,0);drain_response();
        require(stack_top==0 && tag_word==16'hffff && status_word[5:0]==0,"undefined BCD digits do not fabricate invalid or publish");
        start_command(16'hdf20,80'd1);repeat(4)tick();require(dut.convert.bcd_working,"BCD accumulation active before FNINIT");
        command(16'hdbe3,0);repeat(100)tick();require(!response_valid && !busy && tag_word==16'hffff,"FNINIT cancels BCD accumulation");
        reset_all();
        command(16'hd928,64'h03fd);
        start_command(16'hdd00,1);wait_response(2,2);drain_response();
        require(stack_top===0 && tag_word===16'hffff && interrupt_pending && busy,"unmasked denormal no publication");
        command(16'hdbe2,0);
        start_command(16'hd9f2,0);wait_response(1,0);drain_response();
        require(tag_word===16'hffff,"FPTAN outside this subset");
        // CU commands are accepted while integer normalization runs.
        reset_all();start_command(16'hdf28,1);
        start_command(16'hdd38,0);wait_response(0,0);
        require(!response_numeric,"CU response distinguished from pending numeric load");
        require(response_word[15] && response_defined_mask[15],"FNSTSW observes active NEU");drain_response();
        command(16'hdbe0,0);require(control_word[7]===0,"FNENI while running");
        command(16'hdbe1,0);require(control_word[7]===1,"FNDISI while running");
        wait_response(0,0);drain_response();inspect_register(7);
        require(inspected===80'h3fff8000000000000000,"normalization survives CU commands");
        // Stall precisely when RAM acknowledgement is pending, then insert a
        // CU command. Neither path may drain the acknowledgement invisibly.
        reset_all();start_command(16'hdf00,0);timeout=0;
        while(dut.state!=3)begin tick();timeout=timeout+1;if(timeout>10)$fatal(1,"no RAM response phase");end
        step_enable=0;repeat(3)tick();require(dut.ram_response_valid && busy,"stalled RAM acknowledgement retained");
        step_enable=1;command(16'hdd38,0);wait_response(0,0);drain_response();
        inspect_register(7);require(inspected===0 && stack_top===7,"resume after RAM/CU stall");
        // A held inspection response must remain valid across a CU command.
        inspect_slot=7;inspect_limb=4;inspect_valid=1;tick();inspect_valid=0;
        held_inspection=inspect_response_data;
        start_command(16'hdd38,0);wait_response(0,0);
        require(inspect_response_valid && inspect_response_data===held_inspection,"inspection stable across CU command");
        drain_response();inspect_response_ready=1;tick();inspect_response_ready=0;
        // FNINIT preempts normalization, suppressing the cancelled completion.
        reset_all();start_command(16'hdf28,1);repeat(4)tick();command(16'hdbe3,0);
        repeat(75)tick();require(!response_valid && !busy && stack_top===0 && tag_word===16'hffff,"FNINIT cancels active converter");
        // FNINIT can also cancel a partially written payload.
        start_command(16'hdf00,123);timeout=0;
        while(accepted_writes<2)begin tick();timeout=timeout+1;if(timeout>35)$fatal(1,"no partial writes");end
        command(16'hdbe3,0);repeat(30)tick();
        require(!response_valid && !busy && tag_word===16'hffff,"FNINIT cancels partial payload publication");
        // Counter saturation is explicit under prolonged internal arbitration.
        start_command(16'hdf28,1);request_opcode=8'hd9;request_modrm=8'h38;request_data=0;
        request_valid=1;response_ready=1;
        repeat(300)begin #1;require(request_ready,"continuous CU request");tick();end
        request_valid=0;tick();response_ready=0;
        wait_response(0,0);require(response_cycles_saturated && response_cycles===255,"latency counter saturates explicitly");
        drain_response();inspect_register(7);require(inspected===80'h3fff8000000000000000,"saturated measurement retains result");
        $display("PUBLISHED loads=%0d",published_loads);
        $display("PASS numeric slice: %0d checks",checks);$finish;
    end
endmodule
