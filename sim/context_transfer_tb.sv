// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_transfer_tb;
    reg clk=0,initialize=1,step_enable=1;
    reg request_valid=0,request_load=0,request_full=0;
    reg [111:0] request_environment=0;
    wire request_ready,memory_write_valid,memory_read_ready;
    reg memory_write_ready=0,memory_read_valid=0;
    wire [15:0] memory_write_data;
    wire [5:0] memory_word_index;
    reg [15:0] memory_read_data=0;
    wire register_request_valid,register_request_write,register_response_ready;
    wire [2:0] register_slot,register_limb;
    wire [15:0] register_write_data;
    wire restore_valid,save_committed,context_full,response_valid,response_error,working;
    reg restore_ready=0,response_ready=0;
    wire [111:0] restored_environment;
    reg host=1,host_valid=0,host_write=0;
    reg [2:0] host_slot=0,host_limb=0;
    reg [15:0] host_data=0;
    wire ram_ready,ram_valid,ram_error;
    wire [15:0] ram_data;
    wire [2:0] unused_top;
    wire [15:0] unused_tags;
    reg force_error=0;
    wire header_valid,response_rejected;
    reg header_ready=1,header_supported=1;
    reg request_supported=1;
    reg register_allow=1,response_allow=1;
    palim8087_context_transfer dut(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(request_valid),.request_ready(request_ready),
        .request_load(request_load),.request_full(request_full),.request_supported(request_supported),.request_environment(request_environment),
        .memory_write_valid(memory_write_valid),.memory_write_ready(memory_write_ready),
        .memory_write_data(memory_write_data),.memory_word_index(memory_word_index),
        .memory_read_valid(memory_read_valid),.memory_read_ready(memory_read_ready),.memory_read_data(memory_read_data),
        .register_request_valid(register_request_valid),.register_request_ready(ram_ready && !host && register_allow),
        .register_request_write(register_request_write),.register_slot(register_slot),.register_limb(register_limb),
        .register_write_data(register_write_data),.register_response_valid(ram_valid && !host && response_allow),
        .register_response_ready(register_response_ready),.register_read_data(ram_data),
        .register_response_error(ram_error || force_error),.restore_valid(restore_valid),.restore_ready(restore_ready),
        .header_valid(header_valid),.header_ready(header_ready),.header_supported(header_supported),
        .restored_environment(restored_environment),.save_committed(save_committed),.context_full(context_full),
        .response_valid(response_valid),.response_ready(response_ready),.response_error(response_error),
        .response_rejected(response_rejected),.working(working));
    palim8087_serial_register_file ram(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .request_valid(host ? host_valid : (register_request_valid && register_allow)),.request_ready(ram_ready),
        .request_write(host ? host_write : register_request_write),
        .request_slot(host ? host_slot : register_slot),.request_limb(host ? host_limb : register_limb),
        .request_data(host ? host_data : register_write_data),.response_valid(ram_valid),
        .response_ready(host ? 1'b1 : (register_response_ready && response_allow)),.response_data(ram_data),.response_error(ram_error),
        .state_commit(1'b0),.top_write(1'b0),.tag_write(1'b0),.top_next(3'd0),
        .tag_index(3'd0),.tag_data(2'd0),.context_restore(1'b0),.context_top(3'd0),.context_tags(16'd0),
        .stack_top(unused_top),.tag_word(unused_tags));
    reg [751:0] vectors [0:255];
    reg [639:0] physical [0:255];
    reg [1023:0] path;
    integer checks=0,commits=0,restores=0,reads=0,writes=0,replies=0;
    integer v,i,j,limit,n,prior_commits,prior_restores,prior_writes,prior_reads,prior_replies;
    reg [31:0] random_state=32'h808794;
    reg [751:0] image;
    reg [15:0] expected;
    reg accepted;
    task check(input reg ok,input string why);
        begin checks=checks+1;if (!ok) $fatal(1,"case %0d: %s",v,why);end
    endtask
    task tick;
        begin
            #2;clk=1;#2;clk=0;
            random_state={random_state[30:0],random_state[31]^random_state[21]^random_state[1]^random_state[0]};
            register_allow=random_state[9] || random_state[10];
            response_allow=random_state[11] || random_state[12];#1;
        end
    endtask
    always @(posedge clk) if (!initialize) begin
        if (save_committed) begin
            commits=commits+1;
            check(memory_write_valid && memory_write_ready && memory_word_index==(context_full ? 46 : 6),"save side effect only on accepted final word");
        end
        if (restore_valid && restore_ready) restores=restores+1;
        if (!host && ram_valid && register_response_ready && response_allow) replies=replies+1;
        if (!host && memory_write_valid && !memory_write_ready)
            check(!register_request_valid,"stalled outgoing word cannot launch next RAM read");
        if (!host && register_request_valid && ram_ready && register_allow) begin
            if (register_request_write) writes=writes+1;else reads=reads+1;
            check(register_limb<5,"illegal register limb");
        end
    end
    task host_word(input reg wr,input integer index,input [15:0] data);
        begin
            host=1;step_enable=1;host_valid=1;host_write=wr;
            host_slot=3'(index/5);host_limb=3'(index%5);host_data=data;
            #1;check(ram_ready,"host RAM ready");tick();host_valid=0;
            check(ram_valid && !ram_error,"host RAM response");
            if (!wr) check(ram_data===data,"physical payload exact, including empty tags");
            tick();
        end
    endtask
    task seed(input reg invert);
        begin for (j=0;j<40;j=j+1) host_word(1,j,physical[v][j*16 +: 16] ^ (invert ? 16'hffff : 16'h0000));end
    endtask
    task verify_payload(input reg invert);
        begin for (j=0;j<40;j=j+1) host_word(0,j,physical[v][j*16 +: 16] ^ (invert ? 16'hffff : 16'h0000));end
    endtask
    task begin_request(input reg loading,input reg full);
        begin
            host=0;step_enable=1;request_load=loading;request_full=full;
            request_environment=image[111:0];
            if (loading) request_environment[29:27]=~image[29:27];
            request_valid=1;#1;
            check(request_ready,"idle accepts request");tick();request_valid=0;
            // Caller may immediately change its inputs; snapshot must survive.
            request_environment=~image[111:0];request_load=~loading;request_full=~full;
            check(working && !request_ready,"transaction owns engine");
        end
    endtask
    task finish_response(input reg error_expected);
        begin
            step_enable=1;memory_write_ready=0;memory_read_valid=0;restore_ready=0;
            limit=0;
            while (!response_valid && limit<300) begin tick();limit=limit+1;end
            check(response_valid && response_error==error_expected,"completion/error");
            repeat (3) begin tick();check(response_valid,"completion held under backpressure");end
            // Completion consumes once on service clock, also when paused.
            step_enable=0;response_ready=1;tick();response_ready=0;
            check(!response_valid && !working,"paused completion drains once");step_enable=1;
        end
    endtask
    task save_image(input reg full);
        begin
            prior_commits=commits;prior_restores=restores;prior_writes=writes;prior_reads=reads;prior_replies=replies;
            begin_request(0,full);i=0;limit=0;
            while (!response_valid && limit<3000) begin
                step_enable=random_state[0] || random_state[3];
                memory_write_ready=random_state[1] || random_state[4];#1;
                accepted=memory_write_valid && memory_write_ready;
                if (memory_write_valid) begin
                    check(memory_word_index==i,"save word order");
                    expected=image[i*16 +: 16];
                    check(memory_write_data===expected,"save byte layout and logical rotation");
                end
                if (!step_enable) check(!save_committed && !memory_write_valid && !register_request_valid,"paused save publication");
                tick();if (accepted) i=i+1;limit=limit+1;
            end
            check(i==(full ? 47 : 7),"exact save length");
            check(commits==prior_commits+1 && restores==prior_restores,"save side effect exactly once");
            check(writes==prior_writes,"save never writes payload");
            check(reads==prior_reads+(full ? 40 : 0) && replies==prior_replies+(full ? 40 : 0),"each save RAM read accepted and consumed once");
            finish_response(0);
        end
    endtask
    task load_prefix(input integer count);
        begin
            i=0;limit=0;
            while (i<count && limit<3000) begin
                step_enable=random_state[0] || random_state[2];memory_read_valid=random_state[1] || random_state[4];
                memory_read_data=image[i*16 +: 16];#1;
                accepted=memory_read_valid && memory_read_ready;
                if (memory_read_ready) check(memory_word_index==i,"load word order");
                if (!step_enable) check(!memory_read_ready && !restore_valid && !register_request_valid,"paused load publication");
                tick();if (accepted) i=i+1;limit=limit+1;
            end
            check(i==count,"input accepted within bound");memory_read_valid=0;step_enable=1;
        end
    endtask
    task load_image(input reg full);
        begin
            prior_commits=commits;prior_restores=restores;prior_writes=writes;prior_reads=reads;prior_replies=replies;
            begin_request(1,full);load_prefix(full ? 47 : 7);
            limit=0;restore_ready=0;
            while (!restore_valid && limit<500) begin tick();limit=limit+1;end
            check(restore_valid && restored_environment===image[111:0],"restore metadata after complete payload");
            check(writes==prior_writes+(full ? 40 : 0),"all full-state writes, no environment-only writes");
            check(reads==prior_reads && replies==prior_replies+(full ? 40 : 0),"restore waits for every write acknowledgement exactly once");
            repeat (3) begin tick();check(restore_valid && restored_environment===image[111:0],"metadata held for acceptance");end
            step_enable=0;restore_ready=1;tick();check(restores==prior_restores,"pause blocks metadata acceptance");
            step_enable=1;tick();restore_ready=0;
            check(restores==prior_restores+1 && commits==prior_commits,"restore exactly once, no save effect");
            finish_response(0);
        end
    endtask
    task cancel;
        begin
            initialize=1;step_enable=0;#1;
            check(!memory_write_valid && !memory_read_ready && !register_request_valid && !restore_valid && !save_committed && !response_valid,"INIT immediately suppresses publication");
            tick();initialize=0;step_enable=1;memory_read_valid=0;memory_write_ready=0;#1;
            check(!working && request_ready && !ram_valid,"INIT cancels engine and RAM reply");
        end
    endtask
    initial begin
        if (!$value$plusargs("vectors=%s",path)) $fatal(1,"missing vectors");$readmemh(path,vectors);
        if (!$value$plusargs("physical=%s",path)) $fatal(1,"missing physical");$readmemh(path,physical);
        tick();initialize=0;
        step_enable=0;request_valid=1;tick();
        check(!working && !request_ready,"paused idle cannot accept request");
        request_valid=0;step_enable=1;
        for (v=0;v<256;v=v+1) begin
            image=vectors[v];seed(0);save_image(0);save_image(1);verify_payload(0);
            // No payload alteration for FLDENV, even with arbitrary tags/TOP.
            load_image(0);verify_payload(0);
            seed(1);load_image(1);verify_payload(0);save_image(1);
            // Truncated receive must not begin any physical register writes.
            prior_writes=writes;prior_restores=restores;begin_request(1,1);load_prefix(46);
            repeat (8) tick();
            check(writes==prior_writes && restores==prior_restores,"truncated input leaves architectural storage alone");
            cancel();verify_payload(0);
        end
        v=0;image=vectors[0];
        // Cancel every reachable transfer state, including held metadata and
        // completion; RAM is initialized alongside the transfer controller.
        for (n=1;n<=10;n=n+1) begin
            if (n==5 || n==6 || n==7 || n==8 || n==10) begin
                begin_request(1,1);
                if (n==10) begin header_ready=0;load_prefix(7);end
                else if (n!=5) load_prefix(47);
            end else begin_request(0,n!=1);
            memory_write_ready=1;restore_ready=0;limit=0;
            while (dut.state!=n && limit<1000) begin
                memory_write_ready=n!=4 || dut.state==1;
                tick();limit=limit+1;
            end
            check(dut.state==n,$sformatf("reach cancellation state %0d",n));cancel();
            header_ready=1;
        end
        // Admission is a real barrier: no payload input or RAM write before
        // approval, including a ready consumer while steps are paused.
        seed(0);prior_writes=writes;prior_restores=restores;
        header_ready=0;begin_request(1,1);load_prefix(7);
        check(header_valid && restored_environment===image[111:0],"complete header offered for admission");
        memory_read_valid=1;memory_read_data=16'hffff;
        repeat (5) begin tick();check(!memory_read_ready && writes==prior_writes && restores==prior_restores,"header barrier blocks payload and publication");end
        header_ready=1;header_supported=0;step_enable=0;tick();
        check(!header_valid && !response_valid,"paused admission cannot reject or continue");
        step_enable=1;tick();memory_read_valid=0;
        check(response_valid && response_rejected && writes==prior_writes && restores==prior_restores,"unsupported header rejected without mutation");
        finish_response(1);header_supported=1;verify_payload(0);
        // Request-level policy is decided before any stream/RAM side effect.
        for(n=0;n<4;n=n+1)begin
            prior_writes=writes;prior_restores=restores;prior_commits=commits;
            request_supported=0;begin_request(n[0],n[1]);
            check(response_valid && response_error && response_rejected && !memory_write_valid && !memory_read_ready && !register_request_valid,"unsupported request rejected before transport");
            finish_response(1);request_supported=1;
            check(writes==prior_writes && restores==prior_restores && commits==prior_commits,"policy rejection has no side effects");
        end
        // Error replies never publish restore metadata or save side effects.
        prior_commits=commits;prior_restores=restores;
        begin_request(0,1);memory_write_ready=1;
        while (dut.state!=3) tick();
        force_error=1;finish_response(1);force_error=0;
        check(commits==prior_commits && restores==prior_restores,"read error has no architectural side effect");
        begin_request(1,1);load_prefix(47);force_error=1;finish_response(1);force_error=0;
        check(commits==prior_commits && restores==prior_restores,"write error prevents restore publication");
        // A later backend failure is deliberately not called a rollback: only
        // the received/acknowledged prefix is changed, with no metadata commit.
        seed(1);prior_writes=writes;begin_request(1,1);load_prefix(47);
        while (writes<prior_writes+20) tick();
        force_error=1;finish_response(1);force_error=0;
        check(restores==prior_restores && writes==prior_writes+20,"late write failure stops before metadata");
        for (j=0;j<40;j=j+1) host_word(0,j,physical[0][j*16 +: 16] ^ (j<20 ? 16'h0000 : 16'hffff));
        cancel();
        $display("PASS context transfer: %0d checks",checks);$finish;
    end
    initial begin #20000000;$fatal(1,"context test watchdog");end
endmodule
