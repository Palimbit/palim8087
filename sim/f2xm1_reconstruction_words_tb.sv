// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_reconstruction_words_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=0,step_enable=1,t_request=0,r_request=0,t_consume=0,r_consume=0;
    reg [67:0] t_input=0;
    reg [82:0] r_n=0;
    reg [66:0] r_d=0;
    reg [15:0] r_mask=0;
    wire t_ready,t_valid,t_bad,t_work,r_ready,r_valid,r_bad,r_work;
    wire [79:0] t_data;
    wire [68:0] t_n;
    wire [6:0] t_cycles;
    wire [86:0] r_result;
    wire [4:0] r_cycles;
    reg [224:0] tv[0:8191];reg [258:0] rv[0:8191];
    reg [4095:0] t_path,r_path;
    reg [79:0] expected_data;
    reg [68:0] expected_tn;
    reg [86:0] expected_rn;
    reg expected_bad;
    reg [6:0] expected_tc;
    reg [4:0] expected_rc;
    integer nt,nr,i,j,k,attempts,service,checks=0;
    palim8087_f2xm1_residual_transfer transfer_dut(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(t_request),
        .request_ready(t_ready),.request_value(t_input),.response_valid(t_valid),.response_ready(t_consume),
        .response_data(t_data),.response_numerator(t_n),.response_unsupported(t_bad),
        .response_cycles(t_cycles),.working(t_work));
    palim8087_f2xm1_reconstruct_words reconstruct_dut(
        .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(r_request),
        .request_ready(r_ready),.request_numerator(r_n),.request_denominator(r_d),.request_decisions(r_mask),
        .response_valid(r_valid),.response_ready(r_consume),.response_numerator(r_result),
        .response_unsupported(r_bad),.response_cycles(r_cycles),.working(r_work));
    task tick;begin @(posedge clk);#1;end endtask
    task require(input condition,input [511:0] message);
        begin checks=checks+1;if(condition!==1'b1)$fatal(1,"%0s vector %0d",message,i);end
    endtask
    task check_t;
        begin require(t_valid && !t_work && t_data==expected_data && t_n==expected_tn &&
            t_bad==expected_bad && t_cycles==expected_tc,"transfer result");end
    endtask
    task check_r;
        begin require(r_valid && !r_work && r_result==expected_rn && r_bad==expected_bad &&
            r_cycles==expected_rc,"reconstruction result");end
    endtask
    initial begin
        if(!$value$plusargs("transfer=%s",t_path) || !$value$plusargs("reconstruct=%s",r_path) ||
           !$value$plusargs("nt=%d",nt) || !$value$plusargs("nr=%d",nr))$fatal(1,"fixtures missing");
        if(nt<1 || nt>8192 || nr<1 || nr>8192)$fatal(1,"fixture count");
        $readmemh(t_path,tv,0,nt-1);$readmemh(r_path,rv,0,nr-1);
        initialize=1;tick();tick();initialize=0;
        for(i=0;i<nt;i=i+1)begin
            {t_input,expected_data,expected_tn,expected_bad,expected_tc}=tv[i];
            step_enable=1;t_consume=1;t_request=1;#1;require(t_ready,"transfer ready");tick();
            t_consume=0;t_request=0;t_input=~t_input;attempts=0;service=0;
            while(!t_valid && attempts<150)begin
                step_enable=attempts%5!=0;t_request=attempts%7==0;#1;require(!t_ready,"transfer overlap");
                if(step_enable)service=service+1;tick();
                if(!step_enable)require(t_work && !t_valid,"transfer pause");attempts=attempts+1;
            end
            t_request=0;require(t_valid && service==expected_tc,"transfer service");check_t();
            step_enable=0;repeat(2)begin tick();check_t();require(!t_ready,"transfer hold");end
            if(i%7==0)begin t_consume=1;tick();t_consume=0;require(!t_valid,"transfer paused consume");end
        end
        step_enable=1;t_consume=1;tick();t_consume=0;
        for(i=0;i<nr;i=i+1)begin
            {r_n,r_d,r_mask,expected_rn,expected_bad,expected_rc}=rv[i];
            step_enable=1;r_consume=1;r_request=1;#1;require(r_ready,"reconstruction ready");tick();
            r_consume=0;r_request=0;r_n=~r_n;r_d=0;r_mask=~r_mask;attempts=0;service=0;
            while(!r_valid && attempts<60)begin
                step_enable=attempts%5!=0;r_request=attempts%7==0;#1;require(!r_ready,"reconstruction overlap");
                if(step_enable)service=service+1;tick();
                if(!step_enable)require(r_work && !r_valid,"reconstruction pause");attempts=attempts+1;
            end
            r_request=0;require(r_valid && service==expected_rc,"reconstruction service");check_r();
            step_enable=0;repeat(2)begin tick();check_r();require(!r_ready,"reconstruction hold");end
            if(i%7==0)begin r_consume=1;tick();r_consume=0;require(!r_valid,"reconstruction paused consume");end
        end
        step_enable=1;r_consume=1;tick();r_consume=0;
        for(k=0;k<2;k=k+1)begin
            for(i=0;i<=(k==0 ? 67 : 16);i=i+1)begin
                t_input=1;r_n=0;r_d=67'h40000000000000000;r_mask=16'h0001;
                t_request=k==0;r_request=k==1;tick();t_request=0;r_request=0;
                for(j=0;j<i;j=j+1)tick();
                initialize=1;step_enable=0;t_request=1;r_request=1;t_consume=1;r_consume=1;#1;
                require(!t_ready && !r_ready && !t_valid && !r_valid,"INIT priority");tick();
                initialize=0;step_enable=1;t_request=0;r_request=0;t_consume=0;r_consume=0;
                repeat(70)begin tick();require(!t_work && !r_work && !t_valid && !r_valid,"canceled work");end
                t_input=1;r_n=0;r_d=67'h40000000000000000;r_mask=16'h0001;
                t_request=k==0;r_request=k==1;tick();t_request=0;r_request=0;
                repeat(68)tick();
                if(k==0)require(t_valid && !t_bad && t_data==80'h3fad8000000000000000 && t_n==2,"transfer recovery");
                else require(r_valid && !r_bad && r_result==(87'd1<<67),"reconstruction recovery");
                t_consume=1;r_consume=1;tick();t_consume=0;r_consume=0;
            end
        end
        $display("PASS F2XM1 reconstruction words: %0d checks, %0d transfer, %0d reconstruction",checks,nt,nr);$finish;
    end
endmodule
