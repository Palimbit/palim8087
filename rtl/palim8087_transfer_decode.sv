// SPDX-License-Identifier: GPL-3.0-or-later
// Register transfers, seven original constants and sign operations, plus S-114 aliases.
`timescale 1ns/1ps
module palim8087_transfer_decode (
    input wire [7:0] opcode,modrm,
    output wire supported,
    output reg [3:0] operation,
    output wire [2:0] stack_index,
    output wire push_stack,pop_stack,
    output reg [79:0] constant_data
);
    assign stack_index=modrm[2:0];
    assign supported=operation!=0;
    assign push_stack=operation==1 || operation==7 || operation==8 || operation==10 || operation>=11;
    assign pop_stack=operation==3 || operation==9;
    always_comb begin
        operation=0;constant_data=0;
        if(modrm[7:6]==3)begin
            case({opcode,modrm[5:3]})
                {8'hd9,3'd0}:operation=1; // FLD ST(i)
                {8'hdd,3'd2}:operation=2; // FST ST(i)
                {8'hdd,3'd3},{8'hd9,3'd3},{8'hdf,3'd2},{8'hdf,3'd3}:operation=3;
                {8'hd9,3'd1},{8'hdd,3'd1},{8'hdf,3'd1}:operation=4; // FXCH aliases
                {8'hdf,3'd0}:operation=9; // FFREE ST(i), then pop (S-114)
                default: ;
            endcase
            if(opcode==8'hd9)case(modrm)
                8'he0:operation=5;
                8'he1:operation=6;
                8'hee:operation=7;
                8'he8:begin operation=8;constant_data=80'h3fff8000000000000000;end
                // Intel 1987 C-5 fixed/chopped original 8087 profile. RC ignored.
                8'he9:begin operation=11;constant_data=80'h4000d49a784bcd1b8afe;end
                8'hea:begin operation=12;constant_data=80'h3fffb8aa3b295c17f0bb;end
                8'heb:begin operation=13;constant_data=80'h4000c90fdaa22168c234;end
                8'hec:begin operation=14;constant_data=80'h3ffd9a209a84fbcff798;end
                8'hed:begin operation=15;constant_data=80'h3ffeb17217f7d1cf79ab;end
                8'hf4:operation=10;
                default: ;
            endcase
        end
    end
endmodule
