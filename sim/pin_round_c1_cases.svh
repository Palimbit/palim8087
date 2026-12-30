// SPDX-License-Identifier: GPL-3.0-or-later
// Included after the established pin driver and its T4/READY assertions.
    reg [867:0] c1_vectors[0:511];
    reg [15:0] c1_opcode,c1_tags;
    reg [79:0] c1_result,c1_inspected;
    reg [1:0] c1_tag,c1_code;
    reg [5:0] c1_flags;
    reg [2:0] c1_dest;
    reg c1_pop,c1_qualified,c1_target,c1_monitor=0,c1_seed,c1_expected;
    reg [3:0] c1_size;
    integer c1_count,c1_case,c1_requests,c1_part;
    wire [2:0] c1_top=image[29:27];
    wire c1_writes_finished=last_t4_cycle_number==expected_cycles && falls>=last_t4_start+1;
    always @(posedge clk)if(c1_monitor)begin
        if(c1_size!=0 && !c1_writes_finished)begin
            check(!response_valid && stack_top===c1_top && tag_word===image[47:32],
                "FIST/FISTP cannot complete or pop before the final write T4");
            check(status_word[9]===c1_seed && status_word[5:0]===0 && !interrupt_pending,
                "C1 and operation exceptions wait for the final byte acknowledgement");
        end
        if(status_word[9]!==c1_seed && c1_pop)
            check(stack_top===3'(c1_top+1),"C1 pop forms publish only with final TOP");
    end
    initial begin
        if(!$value$plusargs("empty=%s",path) || !$value$plusargs("count=%d",c1_count) ||
           c1_count<1 || c1_count>512)$fatal(1,"C1 pin fixtures missing");
        $readmemh(path,c1_vectors,0,c1_count-1);
        tick();initialize=0;pointer_power_initialize=0;clock_cycle();
        for(c1_case=0;c1_case<c1_count;c1_case=c1_case+1)begin
            init_command();
            {image,c1_opcode,c1_result,c1_tag,c1_flags,c1_code,c1_dest,c1_pop,c1_size,c1_qualified,c1_target}
                =c1_vectors[c1_case];
            // The pin driver observes only the two ESC bytes plus the
            // CPU's effective-address bus cycle; use the equivalent
            // ModRM [BX+SI] form without a disp16.
            if(c1_size!=0)c1_opcode={c1_opcode[15:8],2'b00,c1_opcode[5:3],3'b000};
            c1_seed=image[25];c1_expected=c1_qualified ? c1_target : c1_seed;
            c1_tags=image[47:32];
            base=c1_case[0] ? 20'hfffff : 20'h50000;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j+:8];
            cycles=0;expected_cycles=bus_cycles(12)+bus_cycles(80);
            observed_command(16'hdd20);
            memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
            finish(0);
            check(control_word===image[15:0] && status_word===image[31:16] && tag_word===image[47:32],
                   "FRSTOR seeds raw C1 before operation");
            c1_requests=requests;
            for(j=0;j<10;j=j+1)memory[20'(base+j)]=~c1_result[8*j+:8];
            cycles=0;expected_cycles=bus_cycles(int'(c1_size));pause_final=c1_size!=0 && c1_case[1];
            c1_monitor=1;observed_command(c1_opcode);finish_expected(c1_code,1);c1_monitor=0;
            check(requests==c1_requests+int'(c1_size!=0),"only actual memory destination acquires RQ/GT");
            check(status_word[9]===c1_expected && status_word[5:0]===c1_flags && response_exceptions===c1_flags,
                  "C1 and exact flags after final completion");
            check((status_word&16'h4500)==(image[31:16]&16'h4500) && !status_defined_mask[9],
                  "separate C1 raw observation without claiming other condition codes");
            if(c1_size==0)c1_tags[2*c1_dest+:2]=c1_tag;
            if(c1_pop)c1_tags[2*c1_top+:2]=3;
            check(tag_word===c1_tags && stack_top===(c1_pop ? 3'(c1_top+1) : c1_top),
                  "final TOP and destination tag");
            check(interrupt_pending===(c1_code==2) && interrupt_pin===(c1_code==2 && !control_word[7]),
                  "unmasked P pending and IEM routing");
            if(c1_size!=0)begin
                for(j=0;j<10;j=j+1)check(memory[20'(base+j)]===
                    (j<c1_size ? c1_result[8*j+:8] : ~c1_result[8*j+:8]),"exact store bytes and guard");
            end else begin
                c1_inspected=0;
                for(c1_part=0;c1_part<5;c1_part=c1_part+1)begin
                    inspect_slot=c1_dest;inspect_limb=3'(c1_part);inspect_response_ready=0;
                    inspect_valid=1;#1;limit=0;
                    while(!inspect_ready && limit<100)begin tick();limit=limit+1;end
                    check(inspect_ready,"destination inspection accepted");tick();inspect_valid=0;
                    limit=0;while(!inspect_response_valid && limit<100)begin tick();limit=limit+1;end
                    check(inspect_response_valid && !inspect_response_error,"destination inspection reply");
                    c1_inspected[16*c1_part+:16]=inspect_response_data;
                    inspect_response_ready=1;tick();
                end
                check(c1_inspected===c1_result,"exact rounded register result");
            end
        end
        $display("PASS pin rounding C1: %0d checks, %0d scenarios, %0d commands",checks,c1_count,commands);
        $finish;
    end
endmodule
