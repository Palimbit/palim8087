// SPDX-License-Identifier: GPL-3.0-or-later
// Included after the shared pin driver and its bus assertions.
    localparam TRANS_CAPACITY=1024;
    localparam bit CHECK_LOG_WAIT=1'b0;
    reg [967:0] trans_vectors[0:TRANS_CAPACITY-1];
    reg [15:0] trans_opcode,trans_tags,trans_status;
    reg [79:0] trans_st0,trans_st1,trans_expected;
    reg [1:0] trans_code;
    reg [5:0] trans_flags;
    reg trans_monitor=0;
    integer trans_count,trans_case,trans_slot,trans_limb,trans_logical,trans_old_logical;
    wire [2:0] trans_top=trans_status[13:11];
    integer log_waits=0, previous_waits;
    always @(posedge clk)if(CHECK_LOG_WAIT && wait_decoded)log_waits<=log_waits+1;

    always @(posedge clk)if(trans_monitor && ((|status_word[5:3]) || interrupt_pending))
        check(stack_top===trans_top && tag_word===trans_tags,
            "O/U/P are published with the final push or pop");

    initial begin
        if(!$value$plusargs("empty=%s",path) || !$value$plusargs("count=%d",trans_count))
            $fatal(1,"transcendental fixtures missing");
        if(trans_count<1 || trans_count>TRANS_CAPACITY)$fatal(1,"transcendental fixture count");
        $readmemh(path,trans_vectors,0,trans_count-1);
        tick();initialize=0;pointer_power_initialize=0;clock_cycle();
        for(trans_case=0;trans_case<trans_count;trans_case=trans_case+1)begin
            init_command();
            {image,trans_opcode,trans_st0,trans_st1,trans_tags,trans_status,trans_code,trans_flags}
                =trans_vectors[trans_case];
            base=trans_case[0] ? 20'hfffff : 20'h50000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j+:8];
            cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);observed_command(16'hdd20);
            memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
            finish(0);
            check(control_word===image[15:0] && status_word===image[31:16] && tag_word===image[47:32],
                "FRSTOR captured complete starting context");
            cycles=0;expected_cycles=0;trans_monitor=1;
            observed_command(trans_opcode);finish_expected(trans_code,1);
            trans_monitor=0;
            check(response_exceptions===trans_flags && status_word===trans_status,"transcendental flags/status");
            check((status_defined_mask&16'h4700)===0,"transcendental condition codes undefined");
            check(stack_top===trans_top && tag_word===trans_tags && control_word===image[15:0],
                "transcendental stack and control");
            check(instruction_address==20'h80000 && instruction_opcode==trans_opcode[10:0] &&
                operand_address==20'h23456,"register instruction IP and retained DP");
            check(interrupt_pending===(trans_code==2) && interrupt_pin===(trans_code==2 && !control_word[7]),
                "exceptions pending and IEM routing");
            if(CHECK_LOG_WAIT && (trans_opcode==16'hd9f1 || trans_opcode==16'hd9f9) && trans_code!=1)begin
                check(busy===(trans_code==2),"BUSY reflects pending precision after retirement");
                previous_waits=log_waits;
                byte_code(20'h80002,8'h9b,1);
                cpu_waiting=1;idle_cycle();
                check(log_waits==previous_waits+1 && busy===(trans_code==2) && interrupt_pin===(trans_code==2),
                      "decoded WAIT exposes pending P despite IEM");
                cpu_waiting=0;idle_cycle();
                check(busy===(trans_code==2) && interrupt_pin===(trans_code==2 && !control_word[7]),
                      "IEM resumes when host exits WAIT");
                check(cycles==0 && !response_valid,"WAIT has no coprocessor memory cycle or command response");
                if(trans_code==2)begin
                    observed_command(16'hdbe2);finish(0);
                    cpu_waiting=1;idle_cycle();
                    check(!busy && !interrupt_pending && !interrupt_pin && status_word===(trans_status & 16'h7f00)
                          && stack_top===trans_top && tag_word===trans_tags && control_word===image[15:0],
                          "pin FNCLEX clears pending P and allows WAIT to finish");
                    cpu_waiting=0;idle_cycle();
                end
            end
            for(trans_slot=0;trans_slot<8;trans_slot=trans_slot+1)begin
                trans_logical=(trans_slot+8-trans_top)%8;
                trans_old_logical=(trans_slot+8-int'(image[29:27]))%8;
                trans_expected=image[112+80*trans_old_logical+:80];
                if(trans_logical==0)trans_expected=trans_st0;
                if(trans_logical==1 && trans_opcode==16'hd9f2)trans_expected=trans_st1;
                for(trans_limb=0;trans_limb<5;trans_limb=trans_limb+1)begin
                    inspect_slot=3'(trans_slot);inspect_limb=3'(trans_limb);inspect_response_ready=0;inspect_valid=1;#1;limit=0;
                    while(!inspect_ready && limit<100)begin tick();limit=limit+1;end
                    check(inspect_ready,"physical register inspection admitted");tick();inspect_valid=0;
                    limit=0;while(!inspect_response_valid && limit<100)begin tick();limit=limit+1;end
                    check(inspect_response_valid && !inspect_response_error &&
                        inspect_response_data===trans_expected[16*trans_limb+:16],
                        $sformatf("register slot %d limb %d got %04x expected %04x",trans_slot,trans_limb,
                            inspect_response_data,trans_expected[16*trans_limb+:16]));
                    inspect_response_ready=1;tick();
                end
            end
        end
        $display("PASS pin transcendentals: %0d checks, %0d scenarios, %0d commands",checks,trans_count,commands);
        $finish;
    end
endmodule
