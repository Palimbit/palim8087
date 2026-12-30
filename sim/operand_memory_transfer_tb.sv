// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module operand_memory_transfer_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,step_enable=1,request_valid=0,response_ready=0;
    reg request_write=0,memory_ready=0;
    reg [19:0] request_address=0;
    reg [3:0] request_bytes=0;
    reg [79:0] request_data=0;
    wire request_ready,response_valid,response_error,response_rejected,working,memory_valid,memory_write;
    wire [79:0] response_data;
    wire [19:0] memory_address;
    wire [7:0] memory_write_data;
    wire [7:0] memory_read_data=memory_address[7:0]^memory_address[15:8]^8'ha5;
    reg [255:0] vectors[0:2047];reg [4095:0] path;
    integer count,i,checks=0,bytes_done=0,cycles,j,k,limit;
    reg wr;reg [19:0] base;reg [3:0] length,fault;reg [79:0] data,expected,held;
    reg memory_error=0;
    reg [31:0] rng=32'h808710;
    palim8087_operand_memory_transfer dut(.*);
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"fixture %0d byte %0d: %s",i,bytes_done,why);end
    endtask
    task tick;begin @(posedge clk);#1;rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end endtask
    task reset;
        begin initialize=1;#1;check(!memory_valid && !response_valid && !request_ready,"INIT gates all handshakes");tick();
            initialize=0;step_enable=1;request_valid=0;response_ready=0;memory_ready=0;tick();check(request_ready && !working,"reset idle");end
    endtask
    task start;
        begin
            bytes_done=0;request_write=wr;request_address=base;request_bytes=length;request_data=data;request_valid=1;
            step_enable=0;#1;check(!request_ready,"paused admission");tick();step_enable=1;#1;check(request_ready,"request accepted");
            tick();request_valid=0;request_write=~wr;request_address=~base;request_bytes=~length;request_data=~data;
        end
    endtask
    task cycle;
        begin
            memory_error=fault!=0 && bytes_done==int'(fault)-1;#1;
            if(memory_valid)begin
                check(memory_address===20'(base+bytes_done),"latched base and sequential wrapped address");
                check(memory_write===wr,"latched direction");check(bytes_done<length,"bounded packet");
                if(wr)check(memory_write_data===data[8*bytes_done +: 8],"exact little-endian output");
            end
            if(!step_enable)check(!memory_valid,"paused byte port");
            if(memory_valid && memory_ready)bytes_done=bytes_done+1;
            tick();
        end
    endtask
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"fixtures required");
        $readmemh(path,vectors,0,count-1);reset();
        for(i=0;i<count;i=i+1)begin
            {length,wr,base,data,fault,expected}=vectors[i][188:0];start();cycles=0;
            while(!response_valid && cycles<250)begin
                step_enable=rng[0] || rng[2];memory_ready=rng[1] || rng[5];cycle();cycles=cycles+1;
            end
            check(response_valid,"bounded completion");
            check(response_rejected==!(length==2 || length==4 || length==8 || length==10),"length admission");
            check(response_error==(fault!=0 || response_rejected),"fault report");
            check(bytes_done==(response_rejected ? 0 : fault!=0 ? int'(fault) : int'(length)),"exact access count, stop on first fault");
            check(response_data===((wr || response_error) ? 80'd0 : expected),"complete zero-extended data, suppress partial read");
            held=response_data;step_enable=0;memory_ready=1;
            repeat(4)begin tick();check(response_valid && response_data===held && !memory_valid,"held response without extra access");end
            response_ready=1;tick();response_ready=0;check(!response_valid && !working,"paused response drains once");
        end
        // INIT at every byte boundary, including the held final word response.
        length=10;fault=0;base=20'hfffff;data=80'h9876543210fedcbaabcd;
        for(k=0;k<2;k=k+1)for(j=0;j<=10;j=j+1)begin
            reset();wr=1'(k);start();step_enable=1;memory_ready=1;limit=0;
            while(bytes_done<j && limit<200)begin cycle();limit=limit+1;end
            check(bytes_done==j,"cancel boundary reached");reset();repeat(3)begin tick();check(!response_valid && !memory_valid,"no stale packet after INIT");end
        end
        $display("PASS operand memory transfer: %0d checks",checks);$finish;
    end
endmodule
