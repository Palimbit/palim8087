// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module register_file_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,commit_enable=0,top_write=0,data_write=0,tag_write=0;
    reg [2:0] top_next=0,physical_write_index=0,read_a_index=0,read_b_index=0;
    reg [79:0] write_data=0;
    reg [1:0] write_tag=0;
    wire [79:0] read_a_data,read_b_data;
    wire [1:0] read_a_tag,read_b_tag;
    wire [2:0] stack_top;
    wire [15:0] tag_word;
    reg [79:0] expected [0:7];
    integer slot,bit_index,top_index,relative_index,other_index,checks=0;
    palim8087_register_file dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition !== 1'b1) $fatal(1,"%0s, check %0d",message,checks);
        end
    endtask
    initial begin
        initialize=1;tick();initialize=0;
        require(stack_top===0 && tag_word===16'hffff,"initial TOP/tags");
        commit_enable=1;data_write=1;tag_write=1;
        for(slot=0;slot<8;slot=slot+1) begin
            physical_write_index=slot;read_a_index=slot;
            for(bit_index=0;bit_index<80;bit_index=bit_index+1) begin
                write_data=80'd1<<bit_index;write_tag=slot%4;tick();
                require(read_a_data===write_data,"80-bit payload or slot alias");
            end
            // Give each slot a distinct nonzero pattern for subsequent reads.
            expected[slot]=80'hf0e1d2c3b4a596877869 ^ (80'd1<<slot);
            write_data=expected[slot];tick();
        end
        data_write=0;tag_write=0;top_write=1;
        for(top_index=0;top_index<8;top_index=top_index+1) begin
            top_next=top_index;tick();
            for(relative_index=0;relative_index<8;relative_index=relative_index+1)
                for(other_index=0;other_index<8;other_index=other_index+1) begin
                    read_a_index=relative_index;read_b_index=other_index;#1;
                    require(read_a_data===expected[(top_index+relative_index)%8],"ST(a) wrap");
                    require(read_b_data===expected[(top_index+other_index)%8],"ST(b) wrap");
                    require(read_a_tag===((top_index+relative_index)%4),"physical tag a");
                    require(read_b_tag===((top_index+other_index)%4),"physical tag b");
                end
        end
        // A disabled commit must hold TOP, tags and payload despite active strobes.
        commit_enable=0;top_next=3;data_write=1;tag_write=1;
        physical_write_index=7;write_data=0;write_tag=0;tick();
        read_a_index=0;#1;
        require(stack_top===7 && read_a_data===expected[7] && read_a_tag===3,"disabled commit");
        // Simultaneously change TOP and write a specified physical register.
        commit_enable=1;top_next=2;physical_write_index=2;
        write_data=80'h0123456789abcdefabcd;write_tag=0;tick();
        expected[2]=write_data;
        require(stack_top===2 && read_a_data===write_data && read_a_tag===0,"atomic physical commit");
        // Free a slot without changing its payload, then change payload only.
        top_write=0;data_write=0;write_tag=3;tick();
        require(read_a_tag===3 && read_a_data===expected[2],"tag-only free");
        tag_write=0;data_write=1;write_data=80'hffffffffffffffffffff;tick();
        expected[2]=write_data;
        require(read_a_tag===3 && read_a_data===expected[2],"data-only write");
        // Initialization wins over all write strobes and preserves every payload.
        initialize=1;top_write=1;tag_write=1;top_next=6;
        write_data=0;write_tag=0;tick();initialize=0;commit_enable=0;
        require(stack_top===0 && tag_word===16'hffff,"initialization precedence");
        for(slot=0;slot<8;slot=slot+1) begin
            read_a_index=slot;#1;
            require(read_a_data===expected[slot] && read_a_tag===3,"payload retained by init");
        end
        $display("PASS register storage: %0d checks",checks);
        $finish;
    end
endmodule
