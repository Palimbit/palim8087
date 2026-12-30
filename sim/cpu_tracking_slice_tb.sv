// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module cpu_tracking_slice_tb #(parameter bit MODE_8088=1'b0);
    wire memory_after_next_read,memory_after_next_write;
    wire [15:0] memory_after_next_write_data;
    wire memory_last_word,memory_next_read,memory_next_last,memory_next_write;
    wire [15:0] memory_next_write_data;
    wire memory_preview_valid=1'b0;
    wire [15:0] memory_preview_data=16'd0;
    wire memory_header_validated,memory_header_rejected;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,cpu_step=0,cpu_bus_owned=1,cpu_cycle_start=0,cpu_cycle_complete=0,cpu_cycle_error=0;
    reg [2:0] cpu_bus_status=7;
    reg [19:0] cpu_bus_address=0;
    reg cpu_bhe_n=1;
    reg [15:0] cpu_bus_read_data=0;
    reg [1:0] cpu_queue_status=0;
    reg pointer_power_initialize=1,cpu_waiting=0,response_ready=0;
    wire observation_fault=1'b0;
    wire tracking_faulted,wait_decoded,memory_faulted,memory_session,transport_cancelled;
    wire [2:0] tracked_queue_count,stack_top,pointer_defined_mask;
    wire [19:0] instruction_address,operand_address;
    wire [10:0] instruction_opcode;
    wire memory_valid,memory_write;
    reg memory_ready=0,memory_error=0;
    wire [19:0] memory_address;
    wire [7:0] memory_write_data,memory_read_data;
    wire response_valid,response_numeric,response_cycles_saturated;
    wire [1:0] response_code;
    wire [15:0] response_word,response_defined_mask,tag_word,control_word,status_word,status_defined_mask;
    wire [5:0] response_exceptions;
    wire [7:0] response_cycles;
    wire busy,interrupt_pin,interrupt_pending;
    reg inspect_valid=0,inspect_response_ready=0;
    wire inspect_ready,inspect_response_valid,inspect_response_error;
    reg [2:0] inspect_slot=0,inspect_limb=0;
    wire [15:0] inspect_response_data;
    palim8087_cpu_tracking_slice #(.CPU_8088(MODE_8088)) dut(.*);
    reg [7:0] memory[0:1048575];
    reg [751:0] vectors[0:31];reg [639:0] physical[0:31];
    reg [4095:0] path;
    reg [751:0] image;
    reg [19:0] base,ip;
    reg [79:0] value;
    reg [15:0] code,snapshot_word;
    reg monitor=0,writing=0,seeded=0;
    integer checks=0,commands=0,external_bytes=0,length=0,limit=0,i,j,k,mode;
    reg [31:0] rng=32'h8087c0;
    assign memory_read_data=memory[memory_address];
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"command %0d mode %0d extbytes %0d: %s",commands,MODE_8088,external_bytes,why);end
    endtask
    task tick;begin @(posedge clk);#1;rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end endtask
    always @(posedge clk)if(monitor && !initialize)begin
        check(!tracking_faulted,"tracking remains synchronized");
        if(memory_valid)begin
            check(memory_address===20'(base+external_bytes+(seeded ? 2 : 0)),"no reread of CPU first word; later external bytes ordered");
            check(memory_write===writing,"shared backend direction");
            check(external_bytes<length-(seeded ? 2 : 0),"external transfer bound");
            if(writing)begin
                if(length<=10)check(memory_write_data===value[8*external_bytes +: 8],"numeric/CU write data");
                else check(memory_write_data===image[8*external_bytes +: 8],"context write data");
            end
            if(memory_ready)begin
                if(memory_write && !memory_error)memory[memory_address]=memory_write_data;
                external_bytes=external_bytes+1;
            end
        end
    end
    task bus_start(input [2:0] kind,input [19:0] address,input reg pair);
        begin
            cpu_step=1;cpu_queue_status=0;cpu_cycle_start=1;cpu_bus_status=kind;cpu_bus_address=address;
            cpu_bhe_n=MODE_8088 ? 1'b1 : !(pair || address[0]);tick();cpu_cycle_start=0;
            cpu_bus_address=~address;cpu_bus_status=7;cpu_bhe_n=~cpu_bhe_n;cpu_step=0;tick();tick();
        end
    endtask
    task bus_finish(input [15:0] data);
        begin cpu_step=1;cpu_cycle_complete=1;cpu_bus_read_data=data;tick();cpu_cycle_complete=0;cpu_step=0;end
    endtask
    task execute_byte(input [19:0] address,input [7:0] byte_value,input [1:0] qs);
        begin
            bus_start(4,address,0);bus_finish(!MODE_8088 && address[0] ? {byte_value,8'haa} : {8'h55,byte_value});
            cpu_queue_status=qs;cpu_step=0;tick();cpu_step=1;tick();cpu_step=0;cpu_queue_status=0;
            check(!tracking_faulted,"qualified fetch/QS accepted");
        end
    endtask
    task observe_dummy;
        begin
            snapshot_word={memory[20'(base+1)],memory[base]};
            if(MODE_8088 || base[0])begin
                bus_start(5,base,0);bus_finish(MODE_8088 ? {8'd0,snapshot_word[7:0]} : {snapshot_word[7:0],8'd0});
                bus_start(5,base+20'd1,0);bus_finish({8'd0,snapshot_word[15:8]});
            end else begin bus_start(5,base,1);bus_finish(snapshot_word);end
            if(seeded)begin
                // Mutation after the CPU read proves the captured value is used.
                memory[base]=~memory[base];memory[20'(base+1)]=~memory[20'(base+1)];
            end
        end
    endtask
    task start_command;
        begin
            commands=commands+1;external_bytes=0;monitor=1;
            execute_byte(ip,code[15:8],1);execute_byte(ip+20'd1,code[7:0],3);
            if(code[7:6]!=3)begin
                if(code[7:6]==1)execute_byte(ip+20'd2,8'hd8,3);
                if(code[7:6]==2 || (code[7:6]==0 && code[2:0]==6))begin
                    execute_byte(ip+20'd2,8'hd8,3);execute_byte(ip+20'd3,8'hdf,3);
                end
                observe_dummy();
            end
        end
    endtask
    task finish(input [1:0] expected_code,input reg expected_numeric);
        begin
            limit=0;
            while(!response_valid && limit<5000)begin step_enable=rng[0] || rng[2];memory_ready=rng[1] || rng[5];tick();limit=limit+1;end
            check(response_valid && response_code==expected_code && response_numeric==expected_numeric,"completed core command");
            check(external_bytes==length-(seeded ? 2 : 0),"CPU first word excluded from external rereads");
            repeat(3)begin tick();check(response_valid,"held response");end
            step_enable=0;response_ready=1;tick();response_ready=0;step_enable=1;monitor=0;
            check(!response_valid && !tracking_faulted && memory_faulted==(expected_code==3),"completion/fault classification");
        end
    endtask
    task simple(input [15:0] instruction);
        begin code=instruction;length=0;writing=0;seeded=0;ip=20'h80000;start_command();finish(0,instruction==16'hd9e8);end
    endtask
    task operand_command(input [15:0] instruction,input [79:0] number,input integer size,input reg wr,input [19:0] address);
        begin
            code=instruction;value=number;length=size;writing=wr;seeded=!wr;base=address;ip=20'hbfffd;
            for(j=0;j<size;j=j+1)memory[20'(base+j)]=number[8*j +: 8] ^ (wr ? 8'hff : 8'd0);
            start_command();finish(0,instruction!=16'hd928 && instruction!=16'hd938 && instruction!=16'hdd38);
        end
    endtask
    task inspect_top(input [79:0] number);
        begin
            for(j=0;j<5;j=j+1)begin
                inspect_valid=1;inspect_slot=stack_top;inspect_limb=3'(j);#1;check(inspect_ready,"inspect ready");tick();inspect_valid=0;
                check(inspect_response_valid && !inspect_response_error && inspect_response_data===number[16*j +: 16],"assembled numeric payload");
                inspect_response_ready=1;tick();inspect_response_ready=0;
            end
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors missing");$readmemh(path,vectors);
        if(!$value$plusargs("physical=%s",path))$fatal(1,"physical missing");$readmemh(path,physical);
        tick();initialize=0;pointer_power_initialize=0;tick();
        // Merely fetching an ESC cannot execute or write state.
        bus_start(4,20'h10000,0);bus_finish(16'haaD9);cpu_step=1;cpu_queue_status=2;tick();cpu_step=0;cpu_queue_status=0;
        repeat(6)tick();check(stack_top==0 && tag_word==16'hffff && !response_valid,"discarded prefetch never executes");
        for(mode=0;mode<2;mode=mode+1)for(k=0;k<7;k=k+1)begin
            simple(16'hdbe3);
            case(k)
                0:begin code=16'hdf00;value=7;length=2;end
                1:begin code=16'hdb00;value=7;length=4;end
                2:begin code=16'hdf28;value=7;length=8;end
                3:begin code=16'hd900;value=80'h40e00000;length=4;end
                4:begin code=16'hdd00;value=80'h401c000000000000;length=8;end
                5:begin code=16'hdb28;value=80'h4001e000000000000000;length=10;end
                default:begin code=16'hdf20;value=7;length=10;end
            endcase
            operand_command(code,value,length,0,mode==0 ? 20'h10000 : 20'hfffff);inspect_top(80'h4001e000000000000000);
            check(instruction_address==20'hbfffd && operand_address==base && pointer_defined_mask==7,"tracked ESC and CPU-acquired operand pointers");
            case(k)0:code=16'hdf18;1:code=16'hdb18;2:code=16'hdf38;3:code=16'hd918;4:code=16'hdd18;5:code=16'hdb38;default:code=16'hdf30;endcase
            operand_command(code,value,length,1,mode==0 ? 20'h20000 : 20'hfffff);
            check(stack_top==0 && tag_word==16'hffff,"observed store retires pop");
        end
        operand_command(16'hd928,80'h037f,2,0,20'hfffff);check(control_word==16'h037f,"FLDCW entirely uses CPU word");
        operand_command(16'hd938,80'h037f,2,1,20'hfffff);
        simple(16'hd9e8);operand_command(16'hde00,80'd1,2,0,20'h12345);inspect_top(80'h40008000000000000000); // 2
        // All displacements/mode markers: DD /0 disp16 and disp8 forms.
        simple(16'hdbe3);operand_command(16'hdd86,80'h401c000000000000,8,0,20'h10001);inspect_top(80'h4001e000000000000000);
        simple(16'hdbe3);operand_command(16'hdd46,80'h401c000000000000,8,0,20'h10000);inspect_top(80'h4001e000000000000000);
        for(i=0;i<32;i=i+4)begin
            simple(16'hdbe3);image=vectors[i];image[31:16]=image[31:16]&16'h7f3f;image[21:16]=image[21:16]&image[5:0];
            length=94;writing=0;seeded=1;base=20'hfffff;ip=20'h70001;code=16'hdd20;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=image[8*j +: 8];
            start_command();finish(0,0);
            check(control_word===image[15:0] && tag_word===image[47:32] && stack_top===image[29:27],"context restore through seeded word");
            check(instruction_address==={image[79:76],image[63:48]} && operand_address==={image[111:108],image[95:80]},"restored pointers override history atomically");
            length=94;writing=1;seeded=0;base=20'h30001;code=16'hdd30;
            for(j=0;j<94;j=j+1)memory[20'(base+j)]=~image[8*j +: 8];
            start_command();finish(0,0);check(control_word==16'h03ff && tag_word==16'hffff,"FNSAVE post-effect after physical address acquisition");
        end
        // An observed FNINIT cancels a seeded operand while later bytes stall.
        simple(16'hdbe3);length=8;writing=0;seeded=1;base=20'h12345;ip=20'h70000;code=16'hdd00;
        for(j=0;j<8;j=j+1)memory[20'(base+j)]=8'd0;
        memory_ready=0;start_command();limit=0;
        while(!memory_valid && limit<300)begin tick();limit=limit+1;end
        check(memory_valid && memory_address==base+20'd2 && external_bytes==0,"seed consumed before stalled external remainder");
        // Observe FNINIT before replacing the old transfer's scoreboard contract.
        monitor=0;commands=commands+1;execute_byte(20'h80000,8'hdb,1);execute_byte(20'h80001,8'he3,3);
        length=0;writing=0;seeded=0;external_bytes=0;monitor=1;finish(0,0);
        check(!memory_valid && stack_top==0,"observed FNINIT cancels stalled remainder");
        operand_command(16'hdf00,80'd7,2,0,20'hfffff);inspect_top(80'h4001e000000000000000);
        // A remainder fault stays separate from observation synchronization.
        simple(16'hdbe3);length=4;writing=0;seeded=1;base=20'h10000;ip=20'h70000;code=16'hd900;
        for(j=0;j<4;j=j+1)memory[20'(base+j)]=8'd0;
        memory_ready=0;start_command();length=3;memory_error=1;memory_ready=1;
        finish(3,1);check(memory_faulted && !tracking_faulted,"memory error does not desynchronize CPU observations");memory_error=0;
        simple(16'hdbe3);check(!memory_faulted,"observed FNINIT recovers memory quarantine");
        // Resynchronization failure blocks new descriptors, not an invented FPU flag.
        cpu_step=1;cpu_queue_status=1;tick();cpu_step=0;cpu_queue_status=0;check(tracking_faulted,"orphan QS event quarantines observer");
        initialize=1;tick();initialize=0;tick();check(!tracking_faulted,"external initialization resynchronizes observer");
        simple(16'hd9e8);inspect_top(80'h3fff8000000000000000);
        $display("PASS CPU tracking slice: %0d checks, %0d commands mode %0d",checks,commands,MODE_8088);$finish;
    end
endmodule
