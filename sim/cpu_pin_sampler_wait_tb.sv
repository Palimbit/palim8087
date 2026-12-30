// SPDX-License-Identifier: GPL-3.0-or-later
// CPU cycle completion in palim8087_cpu_pin_sampler with wait states.
// Shapes: zero-wait, waits with passive status across the T4 fall, and
// waits where passive status is visible only at the last sampling rise and
// the next command is already announced at the T4 fall (PC1512 CPU model).
`timescale 1ns/1ps
module cpu_pin_sampler_wait_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,cpu_rise=0,cpu_fall=0;
    reg [15:0] ad=0;
    reg [3:0] a_status=0;
    reg [2:0] status=7;
    reg [1:0] qs=0;
    wire observed_step,cycle_start,cycle_complete,bhe_n,faulted;
    wire [19:0] address;
    wire [2:0] kind;
    wire [15:0] data;
    wire [1:0] queue_status;
    palim8087_cpu_pin_sampler dut(.clk(clk),.initialize(initialize),.cpu_rise(cpu_rise),.cpu_fall(cpu_fall),
        .cpu_owned(1'b1),.ad(ad),.a_status(a_status),.bhe_status(1'b1),.status(status),.qs(qs),
        .observed_step(observed_step),.cycle_start(cycle_start),.cycle_complete(cycle_complete),
        .address(address),.kind(kind),.bhe_n(bhe_n),.data(data),.queue_status(queue_status),.faulted(faulted));
    integer errors=0,completions=0,starts=0;
    reg [15:0] last_data;
    reg [19:0] last_address;
    always @(posedge clk)begin
        if(cycle_complete)begin completions=completions+1;last_data=data;last_address=address;end
        if(cycle_start)starts=starts+1;
    end
    task tick;begin @(posedge clk);#1;end endtask
    task rise;begin cpu_rise=1;tick();cpu_rise=0;tick();tick();end endtask
    task fall;begin cpu_fall=1;tick();cpu_fall=0;tick();tick();end endtask
    integer cur_shape=0,cur_waits=0,w,prev_count;
    task check(input c,input integer what);begin if(!c)begin errors=errors+1;$display("FAIL check %0d shape %0d waits %0d",what,cur_shape,cur_waits);end end endtask
    // shape 0: zero wait; 1: waits, passive across the fall; 2: waits, passive
    // only at the last rise and next status announced prev_count the T4 fall.
    task cycle(input integer shape,input integer waits,input [19:0] addr,input [15:0] value,input [2:0] next);
        begin
            cur_shape=shape;cur_waits=waits;prev_count=completions;
            status=4;rise();fall();                     // T1
            ad=addr[15:0];a_status=addr[19:16];rise();  // address sampled
            fall();ad=value;                            // T2
            rise();                                     // T3
            if(shape==0)begin status=7;fall();end
            else begin
                for(w=0;w<waits;w=w+1)begin fall();rise();end
                fall();
                if(shape==1)begin status=7;rise();fall();end
                else begin status=7;rise();status=next;fall();end
            end
            ad=16'hdead;
            status=7;rise();fall();                     // Ti
            check(completions==prev_count+1,1);
            check(last_data==value,2);
            check(last_address==addr,3);
            check(!faulted,4);
            status=7;
        end
    endtask
    integer s,n;
    initial begin
        tick();tick();initialize=0;tick();
        for(s=0;s<3;s=s+1)for(n=(s==0 ? 0 : 1);n<=4;n=n+1)begin
            cycle(s,n,20'hffff0+20'(n),16'h1000*s[15:0]+16'(n),3'd4);
            rise();fall();rise();fall();
        end
        check(completions==13 && starts==13,5);
        if(errors==0)$display("PASS cpu_pin_sampler_wait_tb cycles=%0d",completions);
        else $display("FAILED %0d",errors);
        $finish;
    end
endmodule
