// SPDX-License-Identifier: GPL-3.0-or-later
// Register compares/test/examine and original compare aliases.
`timescale 1ns/1ps
module palim8087_compare_decode (
    input wire [7:0] opcode,modrm,
    output reg supported,
    output reg examine,test_zero,
    output reg [1:0] pop_count,
    output reg [2:0] stack_index
);
    always_comb begin
        supported=0;examine=0;test_zero=0;pop_count=0;stack_index=modrm[2:0];
        if(modrm[7:6]==3)begin
            if((opcode==8'hd8 || opcode==8'hdc) && (modrm[5:3]==2 || modrm[5:3]==3))begin
                supported=1;pop_count=modrm[3] ? 2'd1 : 2'd0;
            end else if(opcode==8'hde && modrm[5:3]==2)begin supported=1;pop_count=1;end
            else if(opcode==8'hde && modrm==8'hd9)begin supported=1;pop_count=2;stack_index=1;end
            else if(opcode==8'hd9 && modrm==8'he4)begin supported=1;test_zero=1;end
            else if(opcode==8'hd9 && modrm==8'he5)begin supported=1;examine=1;end
        end
    end
endmodule
