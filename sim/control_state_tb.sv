// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module control_state_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=0;
    reg [3:0] operation=0;
    reg [15:0] operand_word=0;
    reg [15:0] restore_status_word=0;
    reg [3:0] restore_condition_mask=0;
    reg [2:0] stack_top=0;
    reg [5:0] exception_set=0;
    reg busy_set=0,busy_clear=0,cpu_waiting=0;
    reg [3:0] condition_write_mask=0,condition_invalidate_mask=0,condition_data=0;
    reg [3:0] condition_unknown_mask=0;
    wire [15:0] control_word,control_defined_mask,status_word,status_defined_mask;
    wire busy,interrupt_pin,interrupt_pending;
    integer flags,masks,iem,w,bit_number,checks=0;
    reg expected_pending;
    reg [15:0] restored_snapshot,restored_mask;
    wire execution_active;
    palim8087_control_state dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin
            checks=checks+1;
            if(condition !== 1'b1) $fatal(1,"%0s, check %0d",message,checks);
        end
    endtask
    task fresh;
        begin
            initialize=1;tick();initialize=0;operation=0;exception_set=0;
            busy_set=0;busy_clear=0;condition_write_mask=0;condition_invalidate_mask=0;condition_unknown_mask=0;cpu_waiting=0;
            step_enable=1;
        end
    endtask
    initial begin
        fresh();
        require(control_word===16'h03ff,"8087 initialization CW");
        require(status_defined_mask===16'hb8bf,"undefined initialized CC/reserved");
        require((status_word & status_defined_mask)===0,"initialized known status");
        require(control_defined_mask===16'h1fbf,"CW defined fields");
        // Exhaust all six exception flags and masks, both IEM and WAIT states.
        // Determine pending by inspecting each independent flag/mask pair.
        for(flags=0;flags<64;flags=flags+1)
            for(masks=0;masks<64;masks=masks+1)
                for(iem=0;iem<2;iem=iem+1) begin
                    fresh();operation=5;
                    operand_word=16'h0300 | (iem<<7) | masks;tick();operation=0;
                    exception_set=flags;tick();exception_set=0;
                    expected_pending=0;
                    for(bit_number=0;bit_number<6;bit_number=bit_number+1)
                        if(((flags>>bit_number)%2)==1 && ((masks>>bit_number)%2)==0)
                            expected_pending=1;
                    require(status_word[5:0]===flags[5:0],"exception flags");
                    require(interrupt_pending===expected_pending,"mask/pending matrix");
                    require(busy===expected_pending,"unmasked exception holds BUSY");
                    for(w=0;w<2;w=w+1) begin
                        cpu_waiting=w;#1;
                        require(interrupt_pin===(expected_pending && (iem==0 || w==1)),
                                "8087 WAIT overrides IEM");
                    end
                end
        // A masked recorded exception becomes pending immediately on FLDCW.
        fresh();exception_set=6'b000100;tick();exception_set=0;
        require(!interrupt_pending,"masked zero divide");
        operation=5;operand_word=16'h033b;tick();operation=0;
        require(interrupt_pending && interrupt_pin && busy,"FLDCW unmask old exception");
        operation=4;tick();operation=0;
        require(interrupt_pending && !interrupt_pin && busy,"FDISI retains pending");
        cpu_waiting=1;#1;require(interrupt_pin,"WAIT rescue");
        cpu_waiting=0;operation=3;tick();operation=0;
        require(interrupt_pin && control_word[7]===0,"FENI emits pending interrupt");
        // Re-masking exception flags must not erase the sticky request.
        operation=5;operand_word=16'h033f;tick();operation=0;
        require(interrupt_pending && interrupt_pin,"mask is not acknowledgement");
        stack_top=5;condition_write_mask=15;condition_data=4'b1010;tick();
        condition_write_mask=0;operation=2;tick();operation=0;
        require(!busy && !interrupt_pin && !interrupt_pending && status_word[5:0]===0,"CLEX clear");
        require(status_word[14]===1 && status_word[10:8]===3'b010 && status_word[13:11]===5,
                "CLEX preserves condition and TOP");
        require(control_word===16'h033f,"CLEX preserves control");
        require(status_defined_mask===16'hffbf,"written CC become defined");
        condition_invalidate_mask=4'b1101;tick();condition_invalidate_mask=0;
        require(status_defined_mask===16'hbabf && status_word[14]===1 && status_word[10:8]===3'b010,
                "invalidate CC without fabricating payload");
        condition_invalidate_mask=15;condition_write_mask=8;condition_data=8;tick();
        condition_invalidate_mask=0;condition_write_mask=0;
        require(status_defined_mask===16'hf8bf && status_word[14]===1,"explicit CC write wins invalidation");
        // Busy is independent from exceptions during ordinary NEU execution.
        busy_set=1;tick();busy_set=0;require(busy && !interrupt_pin,"normal busy");
        busy_clear=1;tick();busy_clear=0;require(!busy,"normal finish");
        // A stopped step must not consume control, busy or exception pulses.
        step_enable=0;operation=5;operand_word=0;busy_set=1;exception_set=63;tick();
        require(control_word===16'h033f && !busy && status_word[5:0]===0,"step stall");
        // INIT wins over events and does not trust pre-initialization CC values.
        step_enable=1;operation=1;tick();operation=0;busy_set=0;exception_set=0;
        require(control_word===16'h03ff && !busy && status_word[5:0]===0,"INIT priority");
        require(status_defined_mask===16'hb8bf,"INIT undefines CC");
        // Partial CC updates must not certify untouched fields.
        condition_write_mask=4'b0010;condition_data=4'b0010;tick();condition_write_mask=0;
        require(status_defined_mask===16'hbabf && status_word[9]===1,"partial CC validity");
        // CLEX has documented clears even when the internal caller supplied
        // colliding event pulses. This priority is our interface convention.
        operation=2;busy_set=1;exception_set=63;tick();operation=0;
        require(!busy && !interrupt_pending && status_word[5:0]===0,"clear priority");
        // All four-bit values must be written identically regardless of which
        // output bits are qualified; this mask is not a silicon write enable.
        busy_set=0;exception_set=0;condition_write_mask=15;
        for(flags=0;flags<16;flags=flags+1)begin
            for(masks=0;masks<16;masks=masks+1)begin
                condition_data=4'(flags);condition_unknown_mask=4'(masks);tick();
                require({status_word[14],status_word[10:8]}===4'(flags),"knowledge cannot alter raw CC values");
                require({status_defined_mask[14],status_defined_mask[10:8]}===(~4'(masks)),"qualification independent of CC data");
            end
        end
        condition_data=6;condition_unknown_mask=0;tick();condition_write_mask=0;
        step_enable=0;condition_unknown_mask=15;tick();
        require({status_defined_mask[14],status_defined_mask[10:8]}==15,"paused qualification event not consumed");
        step_enable=1;tick();condition_unknown_mask=0;
        require({status_word[14],status_word[10:8]}==6 && {status_defined_mask[14],status_defined_mask[10:8]}==0,"knowledge-only invalidation retains data");
        initialize=1;step_enable=0;tick();
        require(control_word===16'h03ff && !busy,"reset independent of step");
        // Direct callers cannot bypass the bounded restore guard. An explicit
        // restore replaces the selected state, ignoring colliding NEU events.
        fresh();stack_top=0;operation=12;operand_word=16'h13ff;restore_status_word=16'h430f;restore_condition_mask=5;
        exception_set=63;busy_set=1;condition_write_mask=15;condition_data=0;tick();
        require(control_word==16'h13ff && status_word==16'h430f && !busy,"quiescent direct restore replaces events");
        require({status_defined_mask[14],status_defined_mask[10:8]}==5,"restore preserves supplied CC qualification");
        restored_snapshot=status_word;restored_mask=status_defined_mask;
        for (w=0;w<4;w=w+1) begin
            operand_word=w==3 ? 16'h13fe : 16'h13ff;
            restore_status_word=w==0 ? 16'h8000 : w==1 ? 16'h0080 : w==2 ? 16'h0040 : 16'h8080;
            tick();
            require(control_word==16'h13ff && status_word==restored_snapshot && status_defined_mask==restored_mask,"out-of-domain direct restore is inert");
        end
        operation=0;exception_set=0;busy_set=0;condition_write_mask=0;
        $display("PASS control state: %0d checks",checks);$finish;
    end
endmodule
