// SPDX-License-Identifier: GPL-3.0-or-later
// Intel 1981 S-26/S-97: physical pointers retained by architectural INIT.
// Power initialization only defines diagnostic payload and clears knowledge.
`timescale 1ns/1ps
module palim8087_pointer_state (
    input wire clk,power_initialize,step_enable,
    input wire restore_valid,
    input wire [19:0] restore_instruction_address,restore_operand_address,
    input wire [10:0] restore_opcode,
    input wire track_valid,track_metadata_valid,track_memory,
    input wire [19:0] track_instruction_address,track_operand_address,
    input wire [10:0] track_opcode,
    output reg [19:0] instruction_address,operand_address,
    output reg [10:0] instruction_opcode,
    // bit 0 IP, bit 1 opcode, bit 2 operand address. Not an 8087 register.
    output reg [2:0] defined_mask
);
    always @(posedge clk) begin
        if (power_initialize) begin
            instruction_address<=0;operand_address<=0;instruction_opcode<=0;defined_mask<=0;
        end else if (step_enable) begin
            if (restore_valid) begin
                instruction_address<=restore_instruction_address;operand_address<=restore_operand_address;
                instruction_opcode<=restore_opcode;defined_mask<=7;
            end else if (track_valid) begin
                defined_mask[1:0]<={2{track_metadata_valid}};
                if (track_metadata_valid) begin instruction_address<=track_instruction_address;instruction_opcode<=track_opcode;end
                if (track_memory) begin
                    defined_mask[2]<=track_metadata_valid;
                    if (track_metadata_valid) operand_address<=track_operand_address;
                end
            end
        end
    end
endmodule
