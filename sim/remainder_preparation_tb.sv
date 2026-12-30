// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module remainder_preparation_tb;
 reg clk=0;always #5 clk=~clk;
 reg initialize=0,step_enable=1,request_valid=0,response_ready=0;
 reg [79:0] request_a=0,request_b=0;
 reg [1:0] request_tag_a=0,request_tag_b=0;
 reg [3:0] request_condition=0,request_condition_mask=15;
 reg request_underflow_mask=1,request_denormal_mask=1;
 wire [1:0] request_precision=3,request_rounding=0;
 wire request_ready,response_valid,working,response_unsupported;
 wire [79:0] response_data;wire [1:0] response_tag;
 wire [3:0] response_condition,response_condition_mask;
 wire [5:0] response_exceptions;wire [7:0] response_cycles;
 reg [79:0] expected_data;reg [1:0] expected_tag;
 reg [5:0] expected_flags;reg [3:0] expected_cc,expected_mask;
 integer checks=0,requests=0,elapsed=0,profile,phase,abort_case;
 // The unit keeps its own rounder; the shared-rounder ports stay idle.
 wire [71:0] round_request;
 wire [67:0] round_response=68'd0;
 palim8087_remainder dut(.*);
 task tick;begin @(posedge clk);#1;end endtask
 task check(input reg ok,input string why);begin checks=checks+1;if(ok!==1'b1)$fatal(1,"profile%0d phase%0d: %s data=%020x expected=%020x",profile,phase,why,response_data,expected_data);end endtask
 task select_case(input integer n);
 begin
  request_a=80'h4001b000000000000000;request_b=80'h40008000000000000000;
  request_tag_a=0;request_tag_b=0;request_condition=8;request_condition_mask=15;
  request_underflow_mask=1;request_denormal_mask=1;
  expected_data=80'h3fffc000000000000000;expected_tag=0;expected_flags=0;expected_cc=8;expected_mask=15;
  case(n)
   1:begin request_a[79]=1;expected_data[79]=1;end
   2,3,4:begin
    request_a=80'h00000000000000000001;request_b=80'h3fff8000000000000000;request_tag_a=2;
    // Measured on an Intel D8087-2: the tiny dividend is rounded (issue #2).
    expected_data=80'h00000000000000000001;expected_tag=2;expected_flags=18;expected_cc=0;expected_mask=4;
    if(n==3)begin
     request_b=80'h00018000000000000000;request_underflow_mask=0;
     expected_data=80'h5fc28000000000000000;expected_tag=0;expected_flags=18;
    end
    if(n==4)begin request_denormal_mask=0;expected_data=0;expected_tag=3;expected_flags=2;expected_cc=0;expected_mask=0;end
   end
   5,6:begin
    request_a=80'h00010000000000000001;request_b=80'h3fff8000000000000000;
    expected_data=80'h00000000000000000001;expected_tag=2;expected_flags=16;expected_cc=0;expected_mask=4;
    if(n==6)begin
     request_b=80'h00018000000000000000;request_underflow_mask=0;
     expected_data=80'h5fc28000000000000000;expected_tag=0;expected_flags=16;
    end
   end
   7:begin request_a=80'h7fff8000000000000001;request_tag_a=2;expected_data=request_a;expected_tag=2;expected_flags=1;expected_cc=0;expected_mask=0;end
   8:begin request_tag_a=3;expected_data=80'hffffc000000000000000;expected_tag=2;expected_flags=1;expected_cc=0;expected_mask=0;end
   9:begin request_a=80'h7fff8000000000000000;request_tag_a=2;expected_data=80'hffffc000000000000000;expected_tag=2;expected_flags=1;expected_cc=0;expected_mask=4;end
   10:begin request_a=80'h80000000000000000000;request_tag_a=1;expected_data=request_a;expected_tag=1;expected_cc=0;end
   default:;
  endcase
 end endtask
 task exercise(input integer selected,input integer stopped_phase,input reg cancel);
 begin
  select_case(selected);request_valid=1;response_ready=0;#1;check(request_ready,"acceptance");tick();request_valid=0;elapsed=0;requests=requests+1;
  if(stopped_phase==1)begin tick();elapsed=elapsed+1;end
  check(working && !response_valid,"no early preparation completion");
  request_a=~request_a;request_b=~request_b;request_tag_a=3;request_tag_b=3;
  request_condition=~request_condition;request_condition_mask=0;request_underflow_mask=~request_underflow_mask;request_denormal_mask=~request_denormal_mask;
  step_enable=0;repeat(4)begin tick();check(working && !response_valid && !request_ready,"pause prevents dispatch/publication");end
  if(cancel)begin
   initialize=1;request_valid=1;tick();initialize=0;request_valid=0;step_enable=1;
   check(!working && !response_valid,"INIT cancels preparation");
   repeat(145)begin tick();check(!response_valid && !working,"no delayed response after cancelled preparation");end
  end else begin
   step_enable=1;
   while(!response_valid)begin tick();elapsed=elapsed+1;if(elapsed>140)$fatal(1,"preparation result timeout");end
   check({response_data,response_tag,response_exceptions,response_condition,response_condition_mask,response_unsupported}===
    {expected_data,expected_tag,expected_flags,expected_cc,expected_mask,1'b0},"captured literal result/CC/masks/exception policy");
   check(int'(response_cycles)==elapsed,"enabled service edge count");
   step_enable=0;repeat(3)begin tick();check(response_valid && response_data===expected_data,"held result remains stable");end
   response_ready=1;tick();check(!response_valid,"result drains while paused");response_ready=0;step_enable=1;
  end
 end endtask
 initial begin
  initialize=1;tick();initialize=0;
  for(abort_case=0;abort_case<2;abort_case=abort_case+1)
   for(profile=0;profile<11;profile=profile+1)
    for(phase=0;phase<2;phase=phase+1)begin exercise(profile,phase,abort_case!=0);if(abort_case!=0)exercise(0,0,0);end
  $display("PASS FPREM preparation: %0d checks, %0d requests",checks,requests);$finish;
 end
endmodule
