// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module serial_control_slice_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,command_commit=0,cpu_waiting=0;
    reg [7:0] opcode=0,modrm=0;
    reg [15:0] operand_word=0;
    wire command_supported,memory_read,memory_write;
    wire [15:0] store_word,store_defined_mask;
    reg payload_valid=0,payload_write=0;
    wire payload_ready;
    reg [2:0] payload_slot=0,payload_limb=0;
    reg [15:0] payload_data=0;
    wire payload_response_valid;
    reg payload_response_ready=0;
    wire [15:0] payload_response_data;
    wire payload_response_error;
    reg neu_valid=0,neu_tag_write=0,neu_top_write=0;
    wire neu_ready;
    reg [2:0] neu_tag_index=0,neu_top_next=0;
    reg [1:0] neu_tag_data=0;
    reg [5:0] neu_exception_set=0;
    reg neu_busy_set=0,neu_busy_clear=0;
    reg [3:0] neu_condition_write_mask=0,neu_condition_invalidate_mask=0,neu_condition_data=0;
    reg [3:0] neu_condition_unknown_mask=0;
    reg context_restore_valid=0;
    wire context_restore_ready,context_restore_supported;
    reg [15:0] context_control=0,context_status=0,context_tags=0;
    reg [3:0] context_condition_mask=0;
    wire [2:0] stack_top;
    wire [15:0] tag_word,control_word,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    integer slot,limb,i,checks=0;
    reg [15:0] expected[0:39];
    wire execution_active;
    palim8087_serial_control_slice dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s check %0d",message,checks);end
    endtask
    task command(input [15:0] bytes);
        begin
            opcode=bytes[15:8];modrm=bytes[7:0];command_commit=1;#1;
            require(command_supported && !neu_ready && !payload_ready,"serialized command");
            tick();command_commit=0;
        end
    endtask
    task transfer(input wr,input [2:0] s,input [2:0] l,input [15:0] data);
        begin
            payload_valid=1;payload_write=wr;payload_slot=s;payload_limb=l;payload_data=data;
            payload_response_ready=1;#1;require(payload_ready,"payload request ready");tick();payload_valid=0;
            require(payload_response_valid && !payload_response_error,"payload response valid");
            require(payload_response_data===(wr ? data : expected[s*5+l]),"payload exact");
            tick();payload_response_ready=0;
        end
    endtask
    initial begin
        initialize=1;tick();initialize=0;
        require(control_word===16'h03ff && tag_word===16'hffff && stack_top===0,"compact reset");
        for(slot=0;slot<8;slot=slot+1) begin
            for(limb=0;limb<5;limb=limb+1) begin
                expected[slot*5+limb]=16'h1234 ^ (slot*5+limb);
                transfer(1,slot,limb,expected[slot*5+limb]);
            end
            // Publish the tag only after all five limbs complete.
            neu_valid=1;neu_tag_write=1;neu_tag_index=slot;neu_tag_data=0;tick();neu_valid=0;neu_tag_write=0;
        end
        require(tag_word===0,"publish all registers");
        for(i=0;i<8;i=i+1)command(16'hd9f6);
        require(stack_top===0 && tag_word===0,"compact TOP circular, no pop");
        command(16'hd9f6);command(16'hddc1);
        require(stack_top===7 && tag_word===16'h0003,"compact relative FFREE");
        command(16'hd9f7);require(stack_top===0,"increment wraps");
        operand_word=16'h033b;command(16'hd928);
        opcode=8'hd9;modrm=8'h38;#1;
        require(store_word===16'h033b && store_defined_mask===16'h1fbf && memory_write,"compact control snapshot");
        neu_valid=1;neu_exception_set=4;tick();neu_valid=0;neu_exception_set=0;
        require(interrupt_pin && busy && interrupt_pending,"compact exception");
        command(16'hdbe1);require(!interrupt_pin && interrupt_pending,"compact disable");
        cpu_waiting=1;#1;require(interrupt_pin,"compact WAIT rescue");cpu_waiting=0;
        command(16'hdbe2);require(!interrupt_pin && !busy,"compact clear");
        // Hold a RAM response, then initialize both banks with a pending write
        // and NEU commit. Neither incoming request may be accepted.
        payload_valid=1;payload_write=0;payload_slot=0;payload_limb=0;tick();payload_valid=0;
        require(payload_response_valid,"held payload response");
        payload_valid=1;payload_write=1;payload_data=0;neu_valid=1;neu_tag_write=1;neu_tag_index=0;
        command(16'hdbe3);payload_valid=0;neu_valid=0;neu_tag_write=0;
        require(!payload_response_valid && control_word===16'h03ff && tag_word===16'hffff && stack_top===0,"compact FNINIT flush");
        for(slot=0;slot<8;slot=slot+1)
            for(limb=0;limb<5;limb=limb+1)transfer(0,slot,limb,0);
        opcode=8'hdf;modrm=8'he0;command_commit=1;tick();command_commit=0;
        require(!command_supported && control_word===16'h03ff,"compact modern opcode excluded");
        neu_valid=1;neu_condition_write_mask=15;neu_condition_data=6;tick();
        neu_valid=0;neu_condition_write_mask=0;neu_condition_unknown_mask=15;tick();
        require({status_defined_mask[14],status_defined_mask[10:8]}==15,"compact knowledge update requires NEU commit");
        step_enable=0;neu_valid=1;tick();
        require(!neu_ready && {status_defined_mask[14],status_defined_mask[10:8]}==15,"compact pause blocks qualification event");
        step_enable=1;command(16'hdbe2);
        require({status_defined_mask[14],status_defined_mask[10:8]}==15,"compact CU priority preserves knowledge");
        tick();neu_valid=0;neu_condition_unknown_mask=0;
        require({status_word[14],status_word[10:8]}==6 && {status_defined_mask[14],status_defined_mask[10:8]}==0,"compact qualification independent of data");
        $display("PASS serial control slice: %0d checks",checks);$finish;
    end
endmodule
