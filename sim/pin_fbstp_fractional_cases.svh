// SPDX-License-Identifier: GPL-3.0-or-later
// Included after the shared pin driver and its bus assertions.
    reg [840:0] bcd_vectors[0:127];
    reg [79:0] bcd_result;
    reg [5:0] bcd_flags;
    reg [1:0] bcd_code;
    reg bcd_write,bcd_monitor=0;
    integer bcd_count,bcd_case,bcd_requests;
    wire [2:0] bcd_old_top=image[29:27];
    wire [15:0] bcd_new_tags=16'hffff;
    wire bcd_writes_finished=last_t4_cycle_number==expected_cycles && falls>=last_t4_start+1;

    always @(posedge clk)if(bcd_monitor && bcd_write && !bcd_writes_finished)begin
        check(!response_valid && stack_top===bcd_old_top && tag_word===image[47:32],
            "packed BCD completes and pops only after the final write T4");
        check(status_word[5:0]===0 && !interrupt_pending,
            "masked invalid does not publish before acknowledging the destination");
    end

    initial begin
        if(!$value$plusargs("empty=%s",path) || !$value$plusargs("count=%d",bcd_count))
            $fatal(1,"FBSTP fixtures missing");
        if(bcd_count<1 || bcd_count>128)$fatal(1,"FBSTP fixture count");
        $readmemh(path,bcd_vectors,0,bcd_count-1);
        tick();initialize=0;pointer_power_initialize=0;clock_cycle();
        for(bcd_case=0;bcd_case<bcd_count;bcd_case=bcd_case+1)begin
            init_command();
            {image,bcd_result,bcd_flags,bcd_code,bcd_write}=bcd_vectors[bcd_case];
            base=bcd_case[0] ? 20'hfffff : 20'h50000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j+:8];
            cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);observed_command(16'hdd20);
            memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
            finish(0);
            check(control_word===image[15:0] && status_word===image[31:16] && tag_word===image[47:32],
                "complete FRSTOR captured the starting context");
            bcd_requests=requests;
            for(j=0;j<10;j=j+1)memory[20'(base+j)]=~bcd_result[8*j+:8];
            cycles=0;expected_cycles=bcd_write ? bus_cycles(10) : 0;
            pause_final=bcd_write && bcd_case[1];
            bcd_monitor=1;observed_command(16'hdf30);finish_expected(bcd_code,1);bcd_monitor=0;
            check(requests==bcd_requests+int'(bcd_write),"only admitted writeback can acquire RQ/GT");
            check(response_exceptions===bcd_flags && status_word[5:0]===bcd_flags,
                "FBSTP flags follow the response and masked write");
            check(interrupt_pending===(bcd_code==2) && interrupt_pin===(bcd_code==2 && !control_word[7]),
                "unmasked invalid pending and IEM routing");
            check(control_word===image[15:0] && tag_word===(bcd_write ? bcd_new_tags : image[47:32]),
                "FBSTP changes the source tag only when popped");
            check(stack_top===(bcd_write ? 3'(bcd_old_top+1) : bcd_old_top),
                "FBSTP final TOP follows completed destination");
            check(instruction_address==20'h80000 && instruction_opcode==11'h730 && operand_address==base,
                "FBSTP records physical instruction and destination pointers");
            for(j=0;j<10;j=j+1)
                check(memory[20'(base+j)]===(bcd_write ? bcd_result[8*j+:8] : ~bcd_result[8*j+:8]),
                    "FBSTP writes precisely the admitted ten bytes");
        end
        $display("PASS pin fbstp: %0d checks, %0d scenarios, %0d commands",checks,bcd_count,commands);
        $finish;
    end
endmodule
