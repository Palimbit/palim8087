// SPDX-License-Identifier: GPL-3.0-or-later
// Intel August 1981 S-41 image fields. No instruction/pointer tracking here.
`timescale 1ns/1ps
module palim8087_environment_codec (
    input wire [15:0] control_word,status_word,tag_word,
    input wire [19:0] instruction_address,operand_address,
    input wire [10:0] instruction_opcode,
    output wire [111:0] packed_environment,
    input wire [111:0] memory_environment,
    output wire [15:0] restored_control,restored_status,restored_tags,
    output wire [19:0] restored_instruction_address,restored_operand_address,
    output wire [10:0] restored_opcode,
    output wire [12:0] ignored_reserved
);
    // Byte zero is bits 7:0. Addresses are physical, not segment selectors.
    assign packed_environment={operand_address[19:16],12'b0,operand_address[15:0],
        instruction_address[19:16],1'b0,instruction_opcode,
        instruction_address[15:0],tag_word,status_word,control_word};
    assign restored_control=memory_environment[15:0];
    assign restored_status=memory_environment[31:16];
    assign restored_tags=memory_environment[47:32];
    assign restored_instruction_address={memory_environment[79:76],memory_environment[63:48]};
    assign restored_operand_address={memory_environment[111:108],memory_environment[95:80]};
    assign restored_opcode=memory_environment[74:64];
    // Exposed for verification/diagnostics; these bits are not address bits.
    assign ignored_reserved={memory_environment[107:96],memory_environment[75]};
endmodule
