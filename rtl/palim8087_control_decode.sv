// SPDX-License-Identifier: GPL-3.0-or-later
// Exact encodings of the first control/stack subset. Not a full ISA decoder.
// Zero selector means outside this subset, NOT an original-chip invalid opcode.
`timescale 1ns/1ps
module palim8087_control_decode (
    input wire [7:0] opcode,
    input wire [7:0] modrm,
    output reg [3:0] operation,
    output wire supported,
    output reg memory_read,
    output reg memory_write,
    output wire [2:0] stack_index
);
    // Internal operation identifiers are documented in docs/control.md.
    assign supported = operation != 0;
    assign stack_index = modrm[2:0];
    wire [1:0] address_mode = modrm[7:6];
    wire [2:0] group_number = modrm[5:3];
    wire [4:0] register_prefix = modrm[7:3];
    always_comb begin
        operation=0;
        memory_read=0;
        memory_write=0;
        if (opcode==8'hdb) begin
            case (modrm)
                8'he3: operation=1; // FNINIT
                8'he2: operation=2; // FNCLEX
                8'he0: operation=3; // FNENI
                8'he1: operation=4; // FNDISI
                default: ;
            endcase
        end else if (opcode==8'hd9) begin
            if (address_mode!=2'b11) begin
                case (group_number)
                    3'd5: begin operation=5;memory_read=1;end // FLDCW
                    3'd7: begin operation=6;memory_write=1;end // FNSTCW
                    default: ;
                endcase
            end else begin
                case (modrm)
                    8'hd0: operation=8; // FNOP
                    8'hf7: operation=9; // FINCSTP
                    8'hf6: operation=10; // FDECSTP
                    default: ;
                endcase
            end
        end else if (opcode==8'hdd) begin
            if (address_mode!=2'b11 && group_number==3'd7) begin
                operation=7;memory_write=1; // FNSTSW, memory only on 8087
            end else if (register_prefix==5'b11000) begin
                operation=11; // FFREE ST(i)
            end
        end
    end
endmodule
