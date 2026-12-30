// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module memory_word_port_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg request_write=0,memory_ready=0,memory_error=0;
    reg [19:0] request_address=0;
    reg [15:0] request_data=0;
    wire request_ready,response_valid,response_error,working,memory_valid,memory_write;
    wire [15:0] response_data;
    wire [19:0] memory_address;
    wire [7:0] memory_write_data;
    wire [7:0] memory_read_data=memory_address[7:0]^memory_address[15:8];
    reg [79:0] vectors[0:4095];reg [4095:0] path;
    integer count,i,checks=0,j,byte_index,cycles,abort_phase;
    reg wr;reg [19:0] addr,expected_address;reg [15:0] value,expected_read;
    reg [1:0] fault;reg [15:0] held;
    palim8087_memory_word_port dut(.*);
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s fixture %0d",message,i);end
    endtask
    function [7:0] byte_at(input [19:0] a);byte_at=a[7:0]^a[15:8];endfunction
    task reset_port;
        begin initialize=1;#1;require(!memory_valid && !response_valid && !request_ready,"INIT gates channels");
            tick;initialize=0;request_valid=0;memory_ready=0;response_ready=0;step_enable=1;memory_error=0;tick;
            require(request_ready && !working && !response_valid,"reset idle");end
    endtask
    task start(input w,input [19:0] a,input [15:0] d);
        begin request_write=w;request_address=a;request_data=d;request_valid=1;step_enable=0;#1;
            require(!request_ready,"paused admission");tick;step_enable=1;#1;require(request_ready,"admission");
            tick;request_valid=0;request_write=~w;request_address=~a;request_data=~d;end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures required");
        $readmemh(path,vectors,0,count-1);reset_port;
        for(i=0;i<count;i=i+1)begin
            {wr,addr,value,fault,expected_read}=vectors[i][54:0];
            start(wr,addr,value);byte_index=0;cycles=0;
            while(!response_valid && cycles<24)begin
                step_enable=(cycles%4)!=0;memory_ready=(cycles%3)==2;
                memory_error=(fault==1 && byte_index==0)||(fault==2 && byte_index==1);
                #1;expected_address=addr+20'(byte_index);
                require(working,"transaction active");require(memory_valid==step_enable,"service gate");
                require(memory_address==expected_address,"latched/wrapped address");
                require(memory_write==wr,"latched direction");
                require(memory_write_data==(byte_index==0 ? value[7:0] : value[15:8]),"little endian captured data");
                if(memory_valid && memory_ready)byte_index=byte_index+1;
                tick;cycles=cycles+1;
            end
            require(response_valid && !working,"completion watchdog");
            require(byte_index==(fault==1 ? 1 : 2),"one/two memory handshakes");
            require(response_error==(fault!=0),"fault reported");
            require(response_data==(!wr && fault==0 ? expected_read : 16'd0),"read assembly/error suppression");
            held=response_data;step_enable=0;memory_ready=1;memory_error=1;
            for(j=0;j<3;j=j+1)begin tick;require(response_valid && response_data==held && !memory_valid,"response held without duplicate bytes");end
            response_ready=1;tick;response_ready=0;require(!response_valid,"paused response drain");
            step_enable=1;memory_ready=0;memory_error=0;
        end
        // Cancel before low, after low, after high/report. Accepted writes are
        // external side effects and are intentionally not rolled back.
        for(abort_phase=0;abort_phase<3;abort_phase=abort_phase+1)begin
            for(j=0;j<2;j=j+1)begin
                start(j==1,20'hfffff,16'h1234);memory_ready=1;step_enable=1;
                if(abort_phase>=1)tick;
                if(abort_phase>=2)tick;
                initialize=1;#1;require(!memory_valid && !response_valid,"cancel gates output");tick;
                initialize=0;request_valid=0;memory_ready=0;response_ready=0;step_enable=1;tick;
                require(!working && !response_valid && request_ready,"cancel recovers");
            end
        end
        // Consume an old response and accept a distinct new request on the
        // same edge. No byte from the new word may be emitted before capture.
        start(0,20'hfffff,16'h0000);memory_ready=1;step_enable=1;tick;tick;
        require(response_valid && response_data=={byte_at(20'h00000),byte_at(20'hfffff)},"old read before handoff");
        response_ready=1;request_valid=1;request_write=1;request_address=20'h20123;request_data=16'h7856;#1;
        require(request_ready && !memory_valid,"replacement admission without old transaction");tick;
        response_ready=0;request_valid=0;request_address=0;request_data=0;request_write=0;#1;
        require(!response_valid && memory_valid && memory_write && memory_address==20'h20123 && memory_write_data==8'h56,"new low byte captured");tick;
        require(memory_valid && memory_address==20'h20124 && memory_write_data==8'h78,"new high byte captured");tick;
        require(response_valid && !response_error && response_data==0 && !memory_valid,"replacement completion");
        response_ready=1;tick;
        $display("PASS memory word port: %0d checks",checks);$finish;
    end
endmodule
