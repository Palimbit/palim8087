// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module context_write_prepare_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0;
    wire request_ready;
    reg [111:0] request_environment=0;
    wire memory_write_valid,next_write_valid,after_next_write_valid;
    wire [15:0] after_next_write_data;
    reg memory_write_ready=0;
    wire [15:0] memory_write_data,next_write_data;
    wire [5:0] memory_word_index;
    wire register_request_valid,register_request_write,register_response_ready;
    wire [2:0] register_slot,register_limb;
    wire [15:0] register_write_data;
    wire response_valid,response_error,response_rejected,save_committed,context_full,working;
    wire header_valid,restore_valid,memory_read_ready;
    wire [111:0] restored_environment;
    reg pending=0,block_ram=0;
    integer delay_count=0,reads=0,replies=0,commits=0,checks=0,service=0,top=0,test_case=0,words=0,limit=0,fault_at=-1,races=0;
    reg [15:0] ram_data=0;
    reg ram_error=0;
    reg [111:0] expected_environment;
    wire register_request_ready=!pending && !block_ram && service%4!=0;
    wire register_response_valid=pending && delay_count==0;
    function [15:0] limb_at(input integer slot,input integer limb);limb_at=16'(slot*16'h1357+limb*16'h0173)^16'hc87a;endfunction
    function [15:0] word_at(input integer index);
        word_at=index<7 ? expected_environment[16*index +: 16] : limb_at((top+(index-7)/5)%8,(index-7)%5);
    endfunction
    palim8087_context_transfer #(.PREPARE_WRITES(1'b1)) dut(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(request_valid),.request_ready(request_ready),
        .request_load(1'b0),.request_full(1'b1),.request_supported(1'b1),.request_environment(request_environment),
        .memory_write_valid(memory_write_valid),.memory_write_ready(memory_write_ready),.memory_write_data(memory_write_data),
        .after_next_write_valid(after_next_write_valid),.after_next_write_data(after_next_write_data),.next_write_valid(next_write_valid),.next_write_data(next_write_data),.memory_word_index(memory_word_index),
        .memory_read_valid(1'b0),.memory_read_ready(memory_read_ready),.memory_read_data(16'd0),
        .register_request_valid(register_request_valid),.register_request_ready(register_request_ready),.register_request_write(register_request_write),
        .register_slot(register_slot),.register_limb(register_limb),.register_write_data(register_write_data),
        .register_response_valid(register_response_valid),.register_response_ready(register_response_ready),.register_read_data(ram_data),.register_response_error(ram_error),
        .header_valid(header_valid),.header_ready(1'b1),.header_supported(1'b1),.restore_valid(restore_valid),.restore_ready(1'b1),
        .restored_environment(restored_environment),.save_committed(save_committed),.context_full(context_full),
        .response_valid(response_valid),.response_ready(1'b0),.response_error(response_error),.response_rejected(response_rejected),.working(working));
    task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"top %0d case %0d word %0d: %s",top,test_case,words,why);end endtask
    always @(posedge clk)begin
        if(initialize)begin pending<=0;reads=0;replies=0;commits=0;end
        else begin
            if(pending && delay_count>0)delay_count<=delay_count-1;
            if(register_response_valid && register_response_ready)begin pending<=0;replies=replies+1;end
            if(register_request_valid && register_request_ready)begin
                check(!register_request_write && register_slot==3'((top+reads/5)%8) && register_limb==3'(reads%5),"pure local read, exact rotation and limb order");
                pending<=1;delay_count<=test_case==7 ? 3 : reads%3;ram_data<=limb_at(32'(register_slot),32'(register_limb));ram_error<=reads==fault_at;reads=reads+1;
            end
            if(save_committed)begin commits=commits+1;check(words==46 && memory_write_ready,"save effect waits for accepted final word");end
            check(!restore_valid && !header_valid,"save never restores metadata or admits an input header");
        end
    end
    task tick;begin @(posedge clk);#1;service=service+1;end endtask
    initial begin
        for(top=0;top<8;top=top+1)for(test_case=0;test_case<8;test_case=test_case+1)begin
            initialize=1;tick();initialize=0;step_enable=1;memory_write_ready=0;block_ram=0;words=0;races=0;
            fault_at=test_case==1 ? 0 : test_case==2 ? 7 : test_case==3 ? 39 : -1;
            for(integer i=0;i<7;i=i+1)request_environment[16*i +:16]=16'h80a7^16'(i*173);
            request_environment[29:27]=3'(top);expected_environment=request_environment;request_valid=1;tick();request_valid=0;
            request_environment=~request_environment;
            while(!response_valid && words<47)begin
                block_ram=0;step_enable=1;limit=0;
                while(!memory_write_valid && !response_valid && limit<60)begin tick();limit=limit+1;end
                if(!response_valid)begin
                    check(memory_write_valid && memory_word_index==6'(words) && memory_write_data===word_at(words),"current word remains ordered and captured");
                    block_ram=test_case==0 && words==6;
                    if((test_case==6 || test_case==7) && words>=6 && words<45)begin
                        // The accepted-read ordinal identifies the second
                        // future word without using the engine's state/tag.
                        limit=0;
                        while(!(reads==words-4 && (test_case==6 ? register_response_valid : pending && !register_response_valid)) && limit<40)begin tick();limit=limit+1;end
                        check(reads==words-4 && (test_case==6 ? register_response_valid : pending && !register_response_valid),"second future reply coincides with or follows current word acceptance");
                        races=races+1;
                    end else repeat(test_case==5 ? 0 : 12)begin
                        tick();check(memory_word_index==6'(words) && memory_write_data===word_at(words) && !response_valid && !response_error && commits==0,"preparation cannot acknowledge current word or publish an early error/effect");
                        if(next_write_valid)check(words<46 && next_write_data===word_at(words+1),"preview is next word without changing current index");
                        if(after_next_write_valid)check(words<45 && after_next_write_data===word_at(words+2),"second preview ordered without acknowledgement/index advance");
                    end
                    if(test_case==4 && words==6)begin
                        initialize=1;tick();initialize=0;tick();
                        check(!working && !next_write_valid && !response_valid && !pending,"cancel discards local preview/reply without save effect");words=47;
                    end else begin
                        if(!((test_case==6 || test_case==7) && words>=6 && words<45))begin
                            step_enable=0;repeat(3)begin tick();check(!memory_write_valid && !next_write_valid && !after_next_write_valid && !save_committed,"paused publication, local replies may drain");end
                        end
                        step_enable=1;memory_write_ready=1;tick();words=words+1;memory_write_ready=0;block_ram=0;
                    end
                end
            end
            if(test_case!=4)begin
                check(response_valid && response_error==(fault_at>=0) && !response_rejected,"completion reflects buffered local error only after prior word acknowledgement");
                check(words==(fault_at<0 ? 47 : 7+fault_at) && commits==(fault_at<0 ? 1 : 0),"exact successful prefix and one final save effect");
                if(fault_at<0)check(reads==40 && replies==40,"every local read accepted and consumed exactly once");
                if(test_case==6 || test_case==7)check(races==39,"all second-reply/advance races checked across limb and slot boundaries");
            end
        end
        $display("PASS context write prepare: %0d checks",checks);$finish;
    end
endmodule
