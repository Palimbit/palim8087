// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module environment_codec_tb;
    reg [335:0] vectors [0:4209];
    reg [111:0] image,fields;
    wire [111:0] packed_environment;
    wire [15:0] cw,sw,tags;
    wire [19:0] ip,dp;
    wire [10:0] opcode;
    wire [12:0] reserved;
    integer i,checks=0;
    reg [1023:0] path;
    palim8087_environment_codec dut(
        .control_word(fields[111:96]),.status_word(fields[95:80]),.tag_word(fields[79:64]),
        .instruction_address(fields[63:44]),.instruction_opcode(fields[43:33]),.operand_address(fields[32:13]),
        .packed_environment(packed_environment),.memory_environment(image),
        .restored_control(cw),.restored_status(sw),.restored_tags(tags),
        .restored_instruction_address(ip),.restored_operand_address(dp),.restored_opcode(opcode),.ignored_reserved(reserved));
    initial begin
        if (!$value$plusargs("vectors=%s",path)) $fatal(1,"missing vectors");$readmemh(path,vectors);
        for (i=0;i<4210;i=i+1) begin
            image=vectors[i][335:224];fields=vectors[i][111:0];#1;
            checks=checks+1;
            if ({cw,sw,tags,ip,opcode,dp,reserved}!==fields) $fatal(1,"decode case %0d",i);
            checks=checks+1;
            if (packed_environment!==vectors[i][223:112]) $fatal(1,"encode case %0d",i);
        end
        $display("PASS environment codec: %0d checks",checks);$finish;
    end
endmodule
