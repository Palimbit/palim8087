// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module serial_register_file_tb;
    reg clk=0;
    always #5 clk=~clk;
    reg initialize=0,step_enable=1,request_valid=0,request_write=0;
    wire request_ready;
    reg [2:0] request_slot=0,request_limb=0;
    reg [15:0] request_data=0;
    wire response_valid;
    reg response_ready=0;
    wire [15:0] response_data;
    wire response_error;
    reg state_commit=0,top_write=0,tag_write=0;
    reg [2:0] top_next=0,tag_index=0;
    reg [1:0] tag_data=0;
    reg context_restore=0;
    reg [2:0] context_top=0;
    reg [15:0] context_tags=0;
    wire [2:0] stack_top;
    wire [15:0] tag_word;
    reg [15:0] expected[0:39];
    integer slot,limb,bit_number,i,checks=0;
    reg [15:0] held_data;
    palim8087_serial_register_file dut(.*);
    task tick;
        begin @(posedge clk);#1;end
    endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s check %0d",message,checks);end
    endtask
    task transfer(input wr,input [2:0] s,input [2:0] l,input [15:0] data);
        begin
            request_write=wr;request_slot=s;request_limb=l;request_data=data;
            request_valid=1;response_ready=1;#1;
            require(request_ready,"ready for transfer");tick();request_valid=0;
            require(response_valid,"one-edge response");
            require(response_error===(l>=5),"limb address validation");
            if(l>=5)require(response_data===0,"invalid limb deterministic response");
            else if(wr)require(response_data===data,"write acknowledgement data");
            else require(response_data===expected[s*5+l],"read payload exact");
            tick();require(!response_valid,"response consumed once");response_ready=0;
        end
    endtask
    initial begin
        initialize=1;tick();initialize=0;
        require(stack_top===0 && tag_word===16'hffff,"initial metadata");
        for(slot=0;slot<8;slot=slot+1)
            for(limb=0;limb<5;limb=limb+1) begin
                for(bit_number=0;bit_number<16;bit_number=bit_number+1) begin
                    expected[slot*5+limb]=16'd1<<bit_number;
                    transfer(1,slot,limb,expected[slot*5+limb]);
                    transfer(0,slot,limb,0);
                end
                expected[slot*5+limb]=16'h5a00 ^ (slot*5+limb);
                transfer(1,slot,limb,expected[slot*5+limb]);
            end
        // Requests to limbs 5..7 must never alias another register.
        for(slot=0;slot<8;slot=slot+1)
            for(limb=5;limb<8;limb=limb+1) begin transfer(1,slot,limb,0);transfer(0,slot,limb,0);end
        for(slot=0;slot<8;slot=slot+1)
            for(limb=0;limb<5;limb=limb+1) transfer(0,slot,limb,0);
        // Backpressure must hold both response data and error while request
        // inputs change, including a write that must not be accepted.
        request_slot=3;request_limb=2;request_write=0;request_valid=1;tick();
        request_valid=0;held_data=response_data;
        for(i=0;i<10;i=i+1) begin
            request_valid=1;request_write=1;request_slot=i%8;request_limb=i%5;request_data=0;#1;
            require(!request_ready && response_valid,"backpressure blocks next request");tick();
            require(response_data===held_data && !response_error,"held response stable");
        end
        request_valid=0;response_ready=1;tick();response_ready=0;
        // Metadata writes can be atomic but never overwrite payload.
        state_commit=1;top_write=1;top_next=7;tag_write=1;tag_index=3;tag_data=0;tick();
        state_commit=0;
        require(stack_top===7 && tag_word===16'hff3f,"metadata commit");
        // An in-flight response is flushed by initialization; storage survives.
        request_slot=0;request_limb=0;request_write=0;request_valid=1;tick();request_valid=0;
        require(response_valid,"pending before initialize");
        initialize=1;request_write=1;request_valid=1;request_data=0;tick();
        initialize=0;request_valid=0;
        require(!response_valid && stack_top===0 && tag_word===16'hffff,"init flushes response and metadata");
        for(slot=0;slot<8;slot=slot+1)
            for(limb=0;limb<5;limb=limb+1) transfer(0,slot,limb,0);
        // A stopped step blocks requests/metadata but may drain an old response.
        request_slot=1;request_limb=1;request_write=0;request_valid=1;tick();
        step_enable=0;request_write=1;request_data=0;state_commit=1;response_ready=1;#1;
        require(!request_ready,"step blocks acceptance");tick();
        require(!response_valid && stack_top===0 && tag_word===16'hffff,"step drain and metadata hold");
        request_valid=0;state_commit=0;step_enable=1;response_ready=0;
        transfer(0,1,1,0);
        // Consecutive reads replace a consumed response without a bubble.
        request_valid=1;request_write=0;request_slot=0;response_ready=1;
        for(limb=0;limb<5;limb=limb+1) begin
            request_limb=limb;#1;require(request_ready,"stream ready");tick();
            require(response_valid && response_data===expected[limb],"stream response order");
        end
        request_valid=0;tick();require(!response_valid,"stream drain");
        // Whole-tag publication wins ordinary metadata, without rotating tags
        // or touching any payload word. This is an internal serialized event.
        state_commit=1;top_write=1;top_next=3;tag_write=1;tag_index=2;tag_data=0;
        context_restore=1;
        for (i=0;i<16;i=i+1) begin
            context_top=3'(i);context_tags=16'(16'he4e4 ^ (i*16'h1111));tick();
            require(stack_top===context_top && tag_word===context_tags,"full metadata restore priority and physical tags");
        end
        step_enable=0;context_top=0;context_tags=0;tick();
        require(stack_top===7 && tag_word===16'h1b1b,"pause blocks full metadata publication");
        initialize=1;tick();initialize=0;context_restore=0;state_commit=0;step_enable=1;
        require(stack_top===0 && tag_word===16'hffff,"INIT wins full metadata restore during pause");
        for(slot=0;slot<8;slot=slot+1) for(limb=0;limb<5;limb=limb+1) transfer(0,slot,limb,0);
        $display("PASS serial register storage: %0d checks",checks);$finish;
    end
endmodule
