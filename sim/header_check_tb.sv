// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module header_check_tb;
    reg [15:0] control_word=0,status_word=0;
    reg [12:0] reserved_bits=0;
    wire supported;
    integer checks=0,flags,masks,mode,bit_index;
    reg expected,pending;
    palim8087_context_header_check dut(.*);
    task check(input reg ok);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"mode %0d flags %0d mask %0d reserved %h",mode,flags,masks,reserved_bits);end endtask
    initial begin
        // Exhaustive admission table of the pre-existing bounded profile:
        // quiet B/IR/bit6=000; canonical pending=110 with an unmasked flag.
        for(flags=0;flags<64;flags=flags+1)for(masks=0;masks<64;masks=masks+1)for(mode=0;mode<8;mode=mode+1)begin
            control_word=16'h03c0|16'(masks);
            status_word=16'(flags);status_word[15]=mode[2];status_word[7]=mode[1];status_word[6]=mode[0];
            pending=(flags & (63^masks))!=0;expected=mode==0 || (mode==6 && pending);
            reserved_bits=0;#1;check(supported===expected);
            for(bit_index=0;bit_index<13;bit_index=bit_index+1)begin
                reserved_bits=13'b1<<bit_index;#1;check(!supported);
            end
        end
        $display("PASS header check: %0d checks",checks);$finish;
    end
endmodule
