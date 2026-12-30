// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module pointer_state_tb;
    reg clk=0,power_initialize=1,step_enable=1,restore_valid=0;
    reg [19:0] restore_instruction_address=0,restore_operand_address=0;
    reg [10:0] restore_opcode=0;
    reg track_valid=0,track_metadata_valid=0,track_memory=0;
    reg [19:0] track_instruction_address=0,track_operand_address=0;
    reg [10:0] track_opcode=0;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire [2:0] defined_mask;
    reg [19:0] expected_ip=0,expected_dp=0;
    reg [10:0] expected_opcode=0;
    reg [2:0] expected_mask=0;
    reg [31:0] rng=32'h80872011;
    integer i,checks=0;
    palim8087_pointer_state dut(.*);
    task tick;
        begin #2;clk=1;#2;clk=0;#1;end
    endtask
    task verify;
        begin checks=checks+1;
            if ({instruction_address,operand_address,instruction_opcode,defined_mask}!=={expected_ip,expected_dp,expected_opcode,expected_mask}) $fatal(1,"pointer state step %0d",i);
        end
    endtask
    initial begin
        tick();verify();power_initialize=0;
        // Walking every raw field bit and independent memory/valid/paused
        // cases. Then random event collisions: restore has project priority.
        for(i=0;i<8192;i=i+1)begin
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
            track_valid=rng[0];track_metadata_valid=rng[1];track_memory=rng[2];step_enable=rng[3];restore_valid=rng[4] && rng[5];
            track_instruction_address=20'(1<<(i%20)) ^ rng[19:0];track_operand_address=~rng[19:0];track_opcode=11'(1<<(i%11));
            restore_instruction_address=~track_instruction_address;restore_operand_address=track_instruction_address;restore_opcode=~track_opcode;
            if(step_enable)begin
                if(restore_valid)begin expected_ip=restore_instruction_address;expected_dp=restore_operand_address;expected_opcode=restore_opcode;expected_mask=7;end
                else if(track_valid)begin
                    if(track_metadata_valid)begin expected_ip=track_instruction_address;expected_opcode=track_opcode;end
                    expected_mask[1:0]=track_metadata_valid ? 2'b11 : 2'b00;
                    if(track_memory)begin expected_mask[2]=track_metadata_valid;if(track_metadata_valid)expected_dp=track_operand_address;end
                end
            end
            tick();verify();
        end
        power_initialize=1;step_enable=0;tick();expected_ip=0;expected_dp=0;expected_opcode=0;expected_mask=0;verify();
        $display("PASS pointer state: %0d checks",checks);$finish;
    end
endmodule
