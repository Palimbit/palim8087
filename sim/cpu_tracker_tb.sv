// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module cpu_tracker_tb #(parameter bit MODE_8088=1'b0);
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cpu_step=0,cpu_bus_owned=1,cycle_start=0,cycle_complete=0,cycle_error=0;
    reg [2:0] bus_status=7;
    reg [19:0] bus_address=0;
    reg bus_bhe_n=1;
    reg [15:0] bus_read_data=0;
    wire fetch_valid,read_valid,capture_fault;
    wire [19:0] observed_address;
    wire [1:0] observed_lanes;
    wire [15:0] observed_data;
    reg [1:0] queue_status=0;
    wire command_valid,command_memory,wait_decoded,tracker_fault;
    reg command_ready=0;
    wire [7:0] command_opcode,command_modrm;
    wire [19:0] command_instruction_address,command_operand_address;
    wire [15:0] command_first_word;
    wire [2:0] queue_count;
    palim8087_cpu_bus_capture #(.CPU_8088(MODE_8088)) capture(
        .clk(clk),.initialize(initialize),.cpu_step(cpu_step),.cpu_bus_owned(cpu_bus_owned),
        .cycle_start(cycle_start),.cycle_complete(cycle_complete),.cycle_error(cycle_error),
        .bus_status(bus_status),.queue_status(queue_status),.bus_address(bus_address),.bus_bhe_n(bus_bhe_n),.bus_read_data(bus_read_data),
        .fetch_valid(fetch_valid),.read_valid(read_valid),.observed_address(observed_address),.observed_lanes(observed_lanes),.observed_data(observed_data),.faulted(capture_fault));
    palim8087_cpu_tracker #(.CPU_8088(MODE_8088)) tracker(
        .clk(clk),.initialize(initialize),.cpu_step(cpu_step),.queue_status(queue_status),
        .fetch_valid(fetch_valid),.fetch_address(observed_address),.fetch_lanes(observed_lanes),.fetch_data(observed_data),
        .read_valid(read_valid),.read_address(observed_address),.read_lanes(observed_lanes),.read_data(observed_data),
        .command_valid(command_valid),.command_ready(command_ready),.command_opcode(command_opcode),.command_modrm(command_modrm),
        .command_instruction_address(command_instruction_address),.command_operand_address(command_operand_address),
        .command_memory(command_memory),.command_first_word(command_first_word),.wait_decoded(wait_decoded),.faulted(tracker_fault),.queue_count(queue_count));
    reg [79:0] vectors[0:2047];reg [4095:0] path;
    integer checks=0,i,j,k,n;
    reg [7:0] opcode,modrm;
    reg [19:0] ip,operand;
    reg [15:0] seed;
    reg [1:0] displacement;
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d mode %0d: %s",i,MODE_8088,why);end
    endtask
    task tick;begin @(posedge clk);#1;end endtask
    task reset;
        begin initialize=1;tick();initialize=0;cpu_step=0;queue_status=0;cycle_start=0;cycle_complete=0;cycle_error=0;cpu_bus_owned=1;command_ready=0;tick();
            check(!tracker_fault && !capture_fault && !command_valid && queue_count==0,"reset empty");end
    endtask
    task start_cycle(input [2:0] kind,input [19:0] address,input reg both);
        begin
            cpu_step=1;queue_status=0;cycle_start=1;bus_status=kind;bus_address=address;bus_bhe_n=MODE_8088 ? 1'b1 : !(both || address[0]);tick();cycle_start=0;
            // T1 address/status may be replaced by status/data before completion.
            bus_address=~address;bus_status=0;bus_bhe_n=~bus_bhe_n;
            cpu_step=0;tick();tick();
        end
    endtask
    task finish_cycle(input [15:0] data);
        begin cpu_step=1;cycle_complete=1;bus_read_data=data;tick();cycle_complete=0;cpu_step=0;end
    endtask
    task fetch_byte(input [19:0] address,input [7:0] data);
        begin
            start_cycle(4,address,0);finish_cycle(!MODE_8088 && address[0] ? {data,8'h55} : {8'haa,data});
            check(!tracker_fault && !capture_fault,"fetch accepted");
        end
    endtask
    task pop_byte(input [1:0] qs);
        begin
            cpu_step=0;queue_status=qs;tick();tick();
            cpu_step=1;tick();queue_status=0;cpu_step=0;
            check(!tracker_fault && !capture_fault,"one pop per qualified CPU edge");
        end
    endtask
    task instruction_byte(input [19:0] address,input [7:0] data,input [1:0] qs);
        begin fetch_byte(address,data);pop_byte(qs);end
    endtask
    task read_word(input [19:0] address,input [15:0] value);
        begin
            if(MODE_8088 || address[0])begin
                start_cycle(5,address,0);finish_cycle(MODE_8088 ? {8'd0,value[7:0]} : {value[7:0],8'd0});
                check(!command_valid,"split first word cannot publish half operand");
                start_cycle(5,address+20'd1,0);finish_cycle({8'd0,value[15:8]});
            end else begin start_cycle(5,address,1);finish_cycle(value);end
        end
    endtask
    task verify_command;
        begin
            check(command_valid && command_opcode==opcode && command_modrm==modrm && command_instruction_address==ip,"executed ESC identity and physical IP");
            check(command_memory==(modrm[7:6]!=3),"memory class");
            check(command_operand_address==(modrm[7:6]!=3 ? operand : 20'd0) && command_first_word==(modrm[7:6]!=3 ? seed : 16'd0),"captured dummy address/data");
            repeat(3)begin tick();check(command_valid,"held descriptor");end
            command_ready=1;tick();command_ready=0;check(!command_valid && queue_count==0,"service-clock descriptor drain");
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors missing");$readmemh(path,vectors);reset();
        for(i=0;i<2048;i=i+1)begin
            {opcode,modrm,ip,operand,seed,displacement}=vectors[i][73:0];
            instruction_byte(ip,opcode,1);check(!command_valid,"opcode fetch/decode alone is insufficient");
            instruction_byte(ip+20'd1,modrm,3);
            for(j=0;j<displacement;j=j+1)begin
                check(!command_valid,"wait for displacement");instruction_byte(ip+20'(j)+20'd2,j==0 ? 8'hd8 : 8'hdf,3);
            end
            if(modrm[7:6]!=3)begin
                check(!command_valid,"memory ESC awaits CPU dummy read");
                // Non-CPU bus traffic must not become an operand or prefetch.
                cpu_bus_owned=0;start_cycle(5,20'h55555,1);finish_cycle(16'hdead);cpu_bus_owned=1;
                check(!command_valid && !capture_fault,"other owner ignored");read_word(operand,seed);
            end
            verify_command();
        end
        // Prefixes can be marked first or subsequent by the qualified source.
        for(k=0;k<2;k=k+1)begin
            reset();ip=20'habcd1;opcode=8'hd9;modrm=8'he8;
            instruction_byte(ip-20'd2,8'h26,1);instruction_byte(ip-20'd1,8'hf3,1'(k) ? 3 : 1);
            instruction_byte(ip,opcode,1'(k) ? 3 : 1);instruction_byte(ip+20'd1,modrm,3);verify_command();
        end
        reset();fetch_byte(20'h10000,8'h9b);cpu_step=1;queue_status=1;#1;check(wait_decoded,"WAIT observation only");tick();cpu_step=0;queue_status=0;
        check(!command_valid,"WAIT is not an ESC");
        // ESC-looking immediate/subsequent bytes must be ignored.
        instruction_byte(20'h10001,8'hb8,1);instruction_byte(20'h10002,8'hd9,3);instruction_byte(20'h10003,8'he8,3);check(!command_valid,"no immediate false positive");
        // Prefetch annulment and executed descriptor retention across flush.
        reset();fetch_byte(20'hfffff,8'hd9);cpu_step=1;queue_status=2;tick();cpu_step=0;queue_status=0;
        check(queue_count==0 && !command_valid,"unexecuted prefetched ESC discarded");
        opcode=8'hd9;modrm=8'he8;ip=20'h11111;instruction_byte(ip,opcode,1);instruction_byte(ip+20'd1,modrm,3);
        fetch_byte(20'h33333,8'h90);cpu_step=1;queue_status=2;tick();cpu_step=0;queue_status=0;verify_command();
        // Full queue: simultaneous old-byte removal/new-byte insertion, wrap.
        reset();n=MODE_8088 ? 4 : 6;
        for(j=0;j<n;j=j+1)fetch_byte(20'h40000+20'(j),8'h90);
        for(j=0;j<64;j=j+1)begin
            start_cycle(4,20'h50000+20'(j),0);queue_status=1;
            finish_cycle(!MODE_8088 && j[0] ? 16'h9055 : 16'haa90);
            queue_status=0;check(queue_count==n && !tracker_fault,"full simultaneous push/pop preserves occupancy");
        end
        // A concurrent fetch at a flush edge is annulled by this event contract.
        start_cycle(4,20'h60000,0);queue_status=2;finish_cycle(16'haa90);queue_status=0;check(queue_count==0,"flush dominates concurrent old fetch");
        if(!MODE_8088)begin
            reset();ip=20'h70000;opcode=8'hd9;modrm=8'he8;
            start_cycle(4,ip,1);finish_cycle({modrm,opcode});check(queue_count==2,"paired instruction fetch");
            pop_byte(1);pop_byte(3);verify_command();
        end
        // Operand completion concurrent with the ModR/M queue observation.
        reset();opcode=8'hd9;modrm=0;ip=20'h10000;operand=20'h20000;seed=16'h7b12;
        instruction_byte(ip,opcode,1);fetch_byte(ip+20'd1,modrm);
        start_cycle(5,operand,!MODE_8088);queue_status=3;finish_cycle(MODE_8088 ? 16'h0012 : seed);queue_status=0;
        if(MODE_8088)begin start_cycle(5,operand+20'd1,0);finish_cycle(16'h007b);end
        verify_command();
        // A captured word cannot hide unconsumed displacement bytes.
        reset();opcode=8'hdd;modrm=8'h06;ip=20'h10000;operand=20'h20000;seed=16'h7b12;
        instruction_byte(ip,opcode,1);instruction_byte(ip+20'd1,modrm,3);
        read_word(operand,seed);check(!command_valid,"captured word waits for displacement observations");
        instruction_byte(ip+20'd2,8'hd8,3);check(!command_valid,"first displacement cannot complete direct address");
        instruction_byte(ip+20'd3,8'hdf,3);verify_command();
        // Flushing partial decode/partial address acquisition cannot issue it.
        for(k=0;k<2;k=k+1)begin
            reset();instruction_byte(20'h10000,8'hdd,1);
            if(k)begin instruction_byte(20'h10001,8'h06,3);read_word(20'h20000,16'h1234);end
            cpu_step=1;queue_status=2;tick();cpu_step=0;queue_status=0;check(!command_valid,"flush annuls partial ESC");
            opcode=8'hd9;modrm=8'he8;ip=20'h30000;
            instruction_byte(ip,opcode,1);instruction_byte(ip+20'd1,modrm,3);verify_command();
        end
        // Diagnostics: underflow, overflow, malformed split, descriptor overrun.
        reset();cpu_step=1;queue_status=1;tick();check(tracker_fault && !command_valid,"queue underflow quarantined");
        reset();for(j=0;j<n;j=j+1)fetch_byte(20'h40000+20'(j),8'h90);
        start_cycle(4,20'h60000,0);finish_cycle(16'haa90);check(tracker_fault,"queue overflow quarantined");
        reset();instruction_byte(20'h10000,8'hd9,1);instruction_byte(20'h10001,0,3);
        start_cycle(5,20'hfffff,0);finish_cycle(MODE_8088 ? 16'h0012 : 16'h1200);
        start_cycle(5,20'h00002,0);finish_cycle(16'h0034);check(tracker_fault && !command_valid,"noncontiguous split cannot fabricate operand");
        reset();instruction_byte(20'h10000,8'hd9,1);instruction_byte(20'h10001,8'he8,3);
        instruction_byte(20'h10002,8'hd9,1);fetch_byte(20'h10003,8'he8);cpu_step=1;queue_status=3;tick();check(tracker_fault && !command_valid,"descriptor overrun quarantined");
        reset();cpu_step=1;cycle_complete=1;tick();check(capture_fault,"orphan bus completion");
        reset();start_cycle(4,20'h10000,0);cpu_step=1;cycle_start=1;tick();check(capture_fault,"overlapping CPU cycles");
        reset();start_cycle(4,20'h10000,0);cycle_error=1;finish_cycle(16'hd9e8);check(capture_fault && !command_valid,"failed fetch never decoded");
        // A fetch already on the bus when the CPU flushes its queue ends after
        // the flush; the CPU discards those bytes, so the tracker must too.
        reset();start_cycle(4,20'h70000,0);cpu_step=1;queue_status=2;tick();cpu_step=0;queue_status=0;
        finish_cycle(16'haa90);check(queue_count==0 && !tracker_fault && !capture_fault,"fetch started before flush is discarded");
        fetch_byte(20'h80000,8'h90);check(queue_count==1,"fetch started after flush is kept");
        reset();check(!tracker_fault && !capture_fault,"explicit reset recovers diagnostics");
        $display("PASS CPU tracker: %0d checks mode %0d",checks,MODE_8088);$finish;
    end
endmodule
