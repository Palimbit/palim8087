// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_memory_transfer_tb;
    reg clk=0,initialize=1,step_enable=1;
    reg request_valid=0,request_load=0,request_full=0,request_supported=1;
    reg [19:0] request_base=0;
    reg [111:0] request_environment=0;
    wire request_ready,memory_valid,memory_write;
    reg memory_ready=0;
    wire [19:0] memory_address;
    wire [7:0] memory_write_data;
    wire [7:0] memory_read_data;
    wire memory_error;
    wire register_request_valid,register_request_write,register_response_ready;
    wire [2:0] register_slot,register_limb;
    wire [15:0] register_write_data;
    reg host=1,host_valid=0,host_write=0;
    reg [2:0] host_slot=0,host_limb=0;
    reg [15:0] host_data=0;
    wire ram_ready,ram_valid,ram_error;
    wire [15:0] ram_data;
    wire [2:0] unused_top;
    wire [15:0] unused_tags;
    reg register_allow=1,response_allow=1;
    wire header_valid,restore_valid,save_committed,context_full;
    reg header_ready=0,header_supported=1,restore_ready=0,response_ready=0;
    wire [111:0] restored_environment;
    wire response_valid,response_error,response_rejected,memory_faulted,working;
    palim8087_context_memory_transfer dut(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(request_valid),.request_ready(request_ready),.request_load(request_load),
        .request_full(request_full),.request_supported(request_supported),.request_base(request_base),
        .request_environment(request_environment),.memory_valid(memory_valid),.memory_ready(memory_ready),
        .memory_write(memory_write),.memory_address(memory_address),.memory_write_data(memory_write_data),
        .memory_read_data(memory_read_data),.memory_error(memory_error),
        .register_request_valid(register_request_valid),.register_request_ready(ram_ready && !host && register_allow),
        .register_request_write(register_request_write),.register_slot(register_slot),.register_limb(register_limb),
        .register_write_data(register_write_data),.register_response_valid(ram_valid && !host && response_allow),
        .register_response_ready(register_response_ready),.register_read_data(ram_data),.register_response_error(ram_error),
        .header_valid(header_valid),.header_ready(header_ready),.header_supported(header_supported),
        .restore_valid(restore_valid),.restore_ready(restore_ready),.restored_environment(restored_environment),
        .save_committed(save_committed),.context_full(context_full),.response_valid(response_valid),
        .response_ready(response_ready),.response_error(response_error),.response_rejected(response_rejected),
        .memory_faulted(memory_faulted),.working(working));
    palim8087_serial_register_file ram(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(host ? host_valid : (register_request_valid && register_allow)),.request_ready(ram_ready),
        .request_write(host ? host_write : register_request_write),
        .request_slot(host ? host_slot : register_slot),.request_limb(host ? host_limb : register_limb),
        .request_data(host ? host_data : register_write_data),.response_valid(ram_valid),
        .response_ready(host ? 1'b1 : (register_response_ready && response_allow)),.response_data(ram_data),.response_error(ram_error),
        .state_commit(1'b0),.top_write(1'b0),.tag_write(1'b0),.top_next(3'd0),.tag_index(3'd0),.tag_data(2'd0),
        .context_restore(1'b0),.context_top(3'd0),.context_tags(16'd0),.stack_top(unused_top),.tag_word(unused_tags));
    reg [771:0] vectors[0:31];
    reg [639:0] physical[0:31];
    reg [1023:0] path;
    reg [751:0] image;
    reg [7:0] external_memory[0:1048575];
    reg [19:0] base;
    reg loading,full,monitor=0,header_seen=0;
    reg [31:0] rng=32'h80874707;
    integer v,i,j,k,f,n,limit,fault_byte=-1,cancel_byte;
    integer checks=0,cases=0,bytes_done=0,acks=0,commits=0,restores=0,reads=0,writes=0;
    integer completed_store_bytes=0,saved_store_bytes=0;
    assign memory_read_data=external_memory[memory_address];
    assign memory_error=fault_byte>=0 && bytes_done==fault_byte;
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"v=%0d load=%0d full=%0d byte=%0d fault=%0d: %s",v,loading,full,bytes_done,fault_byte,why);end
    endtask
    task tick;
        begin #2;clk=1;#2;clk=0;
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};#1;
        end
    endtask
    task varied_tick;
        begin
            step_enable=rng[0] || rng[3];memory_ready=rng[1] || rng[4];
            register_allow=rng[5] || rng[7];response_allow=rng[8] || rng[10];tick();
        end
    endtask
    always @(posedge clk) if(monitor && !initialize)begin
        if(header_valid && header_ready && header_supported)header_seen<=1;
        if(dut.word_request_valid && dut.word_ready && loading && dut.word_index>=7)
            check(header_seen || (header_valid && header_ready && header_supported && step_enable),"payload request only on or after actual header admission");
        check(!request_ready,"exclusive command ownership through report");
        if(!step_enable)check(!memory_valid && !register_request_valid && !save_committed && !restore_valid,"pause gates publication");
        if(memory_valid)begin
            if(loading && bytes_done>=14)check(header_seen,"payload byte strictly after admitted header edge");
            check(memory_address===20'(base+bytes_done),"latched base + ordered byte offset, including wrap");
            check(memory_write===!loading,"latched transfer direction");
            if(memory_write)check(memory_write_data===image[8*bytes_done +: 8],"exact save payload and TOP rotation");
            check(bytes_done<(full ? 94 : 14),"no extra byte");
            if(memory_ready)begin
                if(memory_write && !memory_error)begin
                    completed_store_bytes=completed_store_bytes+1;
                    external_memory[memory_address]=memory_write_data;
                end
                bytes_done=bytes_done+1;
            end
        end
        if((dut.write_valid && dut.write_ready) || (dut.read_valid && dut.read_ready))begin
            check(bytes_done>=2*(acks+1),"word acknowledgement follows both byte completions");
            check(fault_byte<0 || bytes_done<=fault_byte,"failed word never acknowledged");
            check(dut.word_index==acks,"each word acknowledged once in order");acks=acks+1;
        end
        if(register_request_valid && ram_ready && register_allow)begin
            if(register_request_write)begin
                writes=writes+1;check(bytes_done==94 && loading && full,"restore payload only after all memory bytes");
            end else reads=reads+1;
        end
        if(save_committed)begin
            commits=commits+1;check(bytes_done==(full ? 94 : 14) && acks==(full ? 47 : 7),"save commits after final complete word");
        end
        if(restore_valid && restore_ready)begin
            restores=restores+1;check(bytes_done==(full ? 94 : 14),"restore only after complete memory input");
            check(restored_environment===image[111:0],"restored environment exact");
        end
    end
    task reset_all;
        begin
            monitor=0;initialize=1;step_enable=1;host=1;host_valid=0;request_valid=0;
            response_ready=0;header_ready=0;restore_ready=0;memory_ready=0;
            request_supported=1;header_supported=1;register_allow=1;response_allow=1;
            tick();initialize=0;tick();check(request_ready && !working && !memory_faulted,"INIT recovery");
        end
    endtask
    task host_word(input reg wr,input integer index,input [15:0] data);
        begin
            host=1;step_enable=1;host_valid=1;host_write=wr;
            host_slot=3'(index/5);host_limb=3'(index%5);host_data=data;
            #1;check(ram_ready,"host RAM ready");tick();host_valid=0;
            check(ram_valid && !ram_error,"host RAM response");
            if(!wr)check(ram_data===data,"physical register payload preserved/restored");tick();
        end
    endtask
    task seed(input reg invert);
        begin for(j=0;j<40;j=j+1)host_word(1,j,physical[v][16*j +: 16] ^ (invert ? 16'hffff : 16'd0));end
    endtask
    task verify_ram(input reg invert);
        begin for(j=0;j<40;j=j+1)host_word(0,j,physical[v][16*j +: 16] ^ (invert ? 16'hffff : 16'd0));end
    endtask
    task start(input reg load_arg,input reg full_arg);
        begin
            loading=load_arg;full=full_arg;bytes_done=0;acks=0;commits=0;restores=0;reads=0;writes=0;header_seen=0;cases=cases+1;
            image=vectors[v][751:0];base=vectors[v][771:752];host=0;step_enable=0;
            for(j=0;j<94;j=j+1)external_memory[20'(base+j)]=image[8*j +: 8] ^ (loading ? 8'd0 : 8'hff);
            request_valid=1;request_load=loading;request_full=full;request_base=base;request_environment=image[111:0];
            #1;check(!request_ready,"paused command not admitted");tick();step_enable=1;
            #1;check(request_ready,"command admitted");tick();request_valid=0;monitor=1;
            request_load=~loading;request_full=~full;request_base=~base;request_environment=~image[111:0];
        end
    endtask
    task finish(input reg error_arg,input reg rejected_arg);
        begin
            step_enable=1;limit=0;
            while(!response_valid && limit<2000)begin varied_tick();limit=limit+1;end
            check(response_valid && response_error==error_arg && response_rejected==rejected_arg,"expected held completion");
            repeat(4)begin varied_tick();check(response_valid,"completion backpressure");end
            step_enable=0;response_ready=1;tick();response_ready=0;
            check(!response_valid,"paused completion consumed once");monitor=0;
        end
    endtask
    task run_success(input reg load_arg,input reg full_arg);
        begin
            reset_all();seed(load_arg);fault_byte=-1;start(load_arg,full_arg);
            // Hold the load header, proving no speculative payload reads.
            if(loading)begin
                limit=0;while(!header_valid && limit<2000)begin varied_tick();limit=limit+1;end
                step_enable=1;#1;check(header_valid && bytes_done==14 && acks==7,"header gates payload");
                repeat(6)begin varied_tick();check(bytes_done==14 && writes==0,"header wait retains session");end
                step_enable=1;memory_ready=0;header_ready=1;#1;
                check(!memory_valid && bytes_done==14 && acks==7,"no payload byte or extra ack before admission edge");
                if(full)check(dut.word_request_valid && dut.word_ready,"first payload request captured on validated admission edge");
                else check(!dut.word_request_valid,"environment-only admission cannot request payload");
                tick();
                if(full)begin
                    check(header_seen && memory_valid && memory_address===20'(base+14) && bytes_done==14 && acks==7,"payload becomes visible after admission without early acknowledgement");
                    step_enable=0;tick();check(!memory_valid && bytes_done==14 && acks==7,"pause immediately after admission holds captured first payload");
                end
                limit=0;while(!restore_valid && limit<5000)begin varied_tick();limit=limit+1;end
                step_enable=1;#1;check(restore_valid && writes==(full ? 40 : 0),"restore awaits payload acknowledgements");
                repeat(6)begin varied_tick();check(!response_valid && !request_ready,"restore wait retains ownership");end
                restore_ready=1;
            end
            finish(0,0);
            check(bytes_done==(full ? 94 : 14) && acks==(full ? 47 : 7),"exact byte/word counts");
            check(commits==(!loading ? 1 : 0) && restores==(loading ? 1 : 0),"one architectural completion event");
            check(reads==(!loading && full ? 40 : 0) && writes==(loading && full ? 40 : 0),"exact register request counts");
            check(!working && !memory_faulted,"normal completion releases session");
            if(!loading)for(j=0;j<(full ? 94 : 14);j=j+1)
                check(external_memory[20'(base+j)]===image[8*j +: 8],"saved memory bytes exact");
            verify_ram(loading && !full);
        end
    endtask
    task run_fault(input reg load_arg,input reg full_arg,input integer byte_arg);
        begin
            reset_all();seed(load_arg);fault_byte=byte_arg;start(load_arg,full_arg);header_ready=1;restore_ready=1;
            limit=0;while(!memory_faulted && limit<5000)begin varied_tick();limit=limit+1;end
            check(memory_faulted && response_valid && response_error,"byte fault latches report and quarantine");
            check(bytes_done==fault_byte+1 && acks==fault_byte/2,"no partial word or later byte after fault");
            check(commits==0 && restores==0 && writes==0,"fault prevents architectural completion and restore writes");
            if(!loading)for(j=0;j<(full ? 94 : 14);j=j+1)
                check(external_memory[20'(base+j)]===(image[8*j +: 8] ^ (j<fault_byte ? 8'd0 : 8'hff)),"fault retains only prior accepted store bytes");
            finish(1,0);request_valid=1;step_enable=1;memory_ready=1;
            repeat(5)begin tick();check(!memory_valid && !request_ready && !response_valid && working,"fault requires explicit INIT, no retry");end
            request_valid=0;verify_ram(load_arg);
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path))$fatal(1,"vectors missing");$readmemh(path,vectors);
        if(!$value$plusargs("physical=%s",path))$fatal(1,"physical missing");$readmemh(path,physical);
        for(v=0;v<32;v=v+1)begin
            run_success(0,0);run_success(0,1);run_success(1,0);run_success(1,1);
        end
        // Every byte fault position, both directions and sizes, at eight bases.
        for(v=0;v<8;v=v+1)for(f=0;f<2;f=f+1)for(n=0;n<2;n=n+1)
            for(i=0;i<(n ? 94 : 14);i=i+1)run_fault(1'(f),1'(n),i);
        v=0;
        for(f=0;f<2;f=f+1)begin
            // Cancel at byte boundaries, including a half-written word.
            for(k=0;k<6;k=k+1)begin
                case(k)0:cancel_byte=0;1:cancel_byte=1;2:cancel_byte=13;3:cancel_byte=14;4:cancel_byte=93;default:cancel_byte=94;endcase
                reset_all();seed(1'(f));fault_byte=-1;start(1'(f),1);header_ready=1;
                step_enable=1;memory_ready=1;limit=0;
                while(bytes_done<cancel_byte && limit<2000)begin tick();limit=limit+1;end
                check(bytes_done==cancel_byte,"cancel boundary reached");saved_store_bytes=completed_store_bytes;
                initialize=1;#1;check(!memory_valid && !request_ready && !response_valid && !save_committed && !restore_valid,"INIT suppresses events");
                tick();monitor=0;initialize=0;tick();
                check(!working && !memory_faulted && completed_store_bytes==saved_store_bytes,"cancel does not undo accepted external bytes");
                if(!loading)for(j=0;j<94;j=j+1)
                    check(external_memory[20'(base+j)]===(image[8*j +: 8] ^ (j<cancel_byte ? 8'd0 : 8'hff)),"cancel retains stored prefix without finishing transfer");
            end
        end
        // Cancel at architectural admission/report states, not only byte edges.
        for(k=0;k<3;k=k+1)begin
            reset_all();seed(k!=2);fault_byte=-1;start(k!=2,1);header_ready=k!=0;
            step_enable=1;memory_ready=1;limit=0;
            while(!(k==0 ? header_valid : k==1 ? restore_valid : response_valid) && limit<2000)begin tick();limit=limit+1;end
            check(limit<2000,"cancel reaches header/restore/report state");
            check(!request_ready,"session still owns base at final admission/report");
            initialize=1;#1;check(!restore_valid && !save_committed && !response_valid && !memory_valid,"INIT suppresses pending publication");
            tick();monitor=0;initialize=0;tick();check(!working && request_ready,"INIT releases held transaction");
        end
        // Unsupported command: zero byte access. Unsupported header: seven words only.
        for(f=0;f<2;f=f+1)begin
            reset_all();fault_byte=-1;request_supported=0;start(1'(f),1);finish(1,1);
            check(bytes_done==0 && !memory_faulted && !working,"request rejection before memory");
        end
        reset_all();fault_byte=-1;header_supported=0;start(1,1);header_ready=1;finish(1,1);
        check(bytes_done==14 && acks==7 && writes==0 && !memory_faulted && !working,"header rejection before payload");
        // Reset wins even when validation and header_ready would admit now.
        reset_all();fault_byte=-1;start(1,1);step_enable=1;memory_ready=1;
        limit=0;while(!header_valid && limit<2000)begin tick();limit=limit+1;end
        check(header_valid && bytes_done==14 && !header_seen,"reset test holds complete unadmitted header");
        header_ready=1;initialize=1;#1;
        check(!memory_valid && !dut.word_request_valid && !restore_valid,"reset suppresses coincident admission and payload capture");
        tick();monitor=0;initialize=0;tick();check(request_ready && !working,"coincident-admission reset recovers cleanly");
        // Recovery ends with an ordinary full transfer in each direction.
        run_success(0,1);run_success(1,1);
        // Consecutive commands reuse the live engine with a different base/TOP.
        for(v=1;v<4;v=v+1)begin
            seed(0);fault_byte=-1;header_ready=0;restore_ready=0;start(0,1);finish(0,0);
            check(bytes_done==94 && acks==47 && commits==1 && !working,"next command captures a fresh base without INIT");
        end
        $display("PASS context memory transfer: %0d checks, %0d cases",checks,cases);$finish;
    end
endmodule
