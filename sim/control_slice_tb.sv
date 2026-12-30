// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module control_slice_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,command_commit=0,cpu_waiting=0;
    reg [7:0] opcode=0,modrm=0;
    reg [15:0] operand_word=0;
    wire command_supported,memory_read,memory_write;
    wire [15:0] store_word,store_defined_mask;
    reg neu_valid=0,neu_data_write=0,neu_tag_write=0,neu_top_write=0;
    wire neu_ready;
    reg [2:0] neu_write_index=0,neu_top_next=0;
    reg [79:0] neu_write_data=0;
    reg [1:0] neu_write_tag=0;
    reg [5:0] neu_exception_set=0;
    reg neu_busy_set=0,neu_busy_clear=0;
    reg [3:0] neu_condition_write_mask=0,neu_condition_invalidate_mask=0,neu_condition_data=0;
    reg [3:0] neu_condition_unknown_mask=0;
    reg [2:0] read_a_index=0,read_b_index=0;
    wire [79:0] read_a_data,read_b_data;
    wire [1:0] read_a_tag,read_b_tag;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    reg [79:0] payload [0:7];
    integer slot,turn,checks=0;
    wire execution_active;
    palim8087_control_slice dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s check %0d",message,checks);end
    endtask
    task command(input [15:0] bytes);
        begin
            opcode=bytes[15:8];modrm=bytes[7:0];command_commit=1;#1;
            require(command_supported,"supported command");tick();command_commit=0;
        end
    endtask
    initial begin
        initialize=1;tick();initialize=0;
        require(control_word===16'h03ff && tag_word===16'hffff && stack_top===0,"whole slice init");
        // Load all slots through the future NEU commit boundary.
        neu_valid=1;neu_data_write=1;neu_tag_write=1;
        for(slot=0;slot<8;slot=slot+1) begin
            neu_write_index=slot;
            payload[slot]=80'habcd0123456789abcdef ^ (80'd1<<slot);
            neu_write_data=payload[slot];neu_write_tag=0;#1;
            require(neu_ready,"accept NEU slot");tick();
        end
        neu_valid=0;neu_data_write=0;neu_tag_write=0;
        for(turn=0;turn<16;turn=turn+1) begin
            command(16'hd9f6);require(stack_top===((15-turn)%8),"FDECSTP circular");
            require(tag_word===0,"rotation does not pop");
        end
        // Increment from 7 wraps to 0, preserving physical payload and tag slots.
        command(16'hd9f6);require(stack_top===7,"TOP seven");
        command(16'hd9f7);require(stack_top===0 && tag_word===0,"FINCSTP wrap");
        command(16'hd9f7); // TOP=1, FFREE ST(7) targets physical register 0.
        command(16'hddc7);read_a_index=7;#1;
        require(tag_word===16'h0003 && read_a_tag===3 && read_a_data===payload[0],"relative FFREE retains data");
        // FNOP may not mutate either stack state or control/status.
        command(16'hd9d0);
        require(stack_top===1 && tag_word===16'h0003 && control_word===16'h03ff,"FNOP preserves state");
        // Memory commands use a normalized operand/result interface only.
        operand_word=16'h033b;command(16'hd928);
        opcode=8'hd9;modrm=8'h38;#1;
        require(memory_write && !memory_read && store_word===16'h033b && store_defined_mask===16'h1fbf,"FNSTCW snapshot");
        opcode=8'hdd;modrm=8'h38;#1;
        require(memory_write && store_word===status_word,"FNSTSW snapshot");
        // Record a zero-divide event with an unmasked, enabled interrupt.
        neu_valid=1;neu_exception_set=4;tick();neu_valid=0;neu_exception_set=0;
        require(busy && interrupt_pin,"NEU exception to control");
        command(16'hdbe1);require(!interrupt_pin && busy,"FNDISI gate");
        cpu_waiting=1;#1;require(interrupt_pin,"WAIT rescue through composition");
        cpu_waiting=0;command(16'hdbe2);require(!interrupt_pin && !busy,"FNCLEX composition");
        // Command commits block a simultaneous NEU write; caller must retry.
        neu_valid=1;neu_data_write=1;neu_tag_write=1;neu_write_index=0;neu_write_data=0;neu_write_tag=0;
        opcode=8'hdb;modrm=8'he3;command_commit=1;#1;require(!neu_ready,"control serialization");
        tick();command_commit=0;neu_valid=0;neu_data_write=0;neu_tag_write=0;
        require(control_word===16'h03ff && stack_top===0 && tag_word===16'hffff,"FNINIT resets state and stack together");
        for(slot=0;slot<8;slot=slot+1) begin
            read_a_index=slot;#1;
            require(read_a_data===payload[slot],"FNINIT retains numeric payload");
        end
        // Outside-subset opcodes do not silently acquire modern semantics.
        opcode=8'hdf;modrm=8'he0;command_commit=1;tick();command_commit=0;
        require(!command_supported && control_word===16'h03ff,"no FNSTSW AX on this slice");
        step_enable=0;opcode=8'hdb;modrm=8'he0;command_commit=1;tick();command_commit=0;
        require(control_word===16'h03ff && !neu_ready,"step stalls both interfaces");
        step_enable=1;neu_valid=1;neu_condition_write_mask=15;neu_condition_data=6;tick();
        neu_valid=0;neu_condition_write_mask=0;neu_condition_unknown_mask=15;tick();
        require({status_defined_mask[14],status_defined_mask[10:8]}==15,"knowledge update requires NEU commit");
        neu_valid=1;command(16'hdbe2);
        require({status_defined_mask[14],status_defined_mask[10:8]}==15,"CU priority blocks knowledge-only commit");
        tick();neu_valid=0;neu_condition_unknown_mask=0;
        require({status_word[14],status_word[10:8]}==6 && {status_defined_mask[14],status_defined_mask[10:8]}==0,"composed qualification does not modify CC data");
        $display("PASS control slice: %0d checks",checks);$finish;
    end
endmodule
