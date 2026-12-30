// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module memory_arbiter_tb;
    reg clk=0;always #5 clk=~clk;
    reg initialize=1,a_request=0,a_valid=0,a_write=0,b_request=0,b_valid=0,b_write=1;
    reg [19:0] a_address=20'h12345,b_address=20'hfffff;
    reg [7:0] a_write_data=8'h12,b_write_data=8'hab;
    wire a_ready,b_ready,a_error,b_error,owner_valid,owner_b,memory_valid,memory_write;
    wire [7:0] a_read_data,b_read_data,memory_write_data;
    wire [19:0] memory_address;
    reg memory_ready=0,memory_error=0;reg [7:0] memory_read_data=0;
    integer checks=0,i,j,serviced_a=0,serviced_b=0;
    reg [31:0] rng=32'h8087ab;
    reg expected_owner;
    palim8087_memory_arbiter dut(.*);
    task check(input reg ok,input string why);
        begin checks=checks+1;if(ok!==1'b1)$fatal(1,"case %0d: %s",i,why);end
    endtask
    task tick;begin @(posedge clk);#1;rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};end endtask
    initial begin
        tick();initialize=0;tick();
        for(i=0;i<256;i=i+1)begin
            a_request=1;b_request=1;a_valid=1;b_valid=1;memory_ready=1;
            // Both clients persist. Alternation applies only between sessions.
            expected_owner=1'(i%2);tick();check(owner_valid && owner_b===expected_owner,"round-robin on simultaneous requests");
            for(j=0;j<24;j=j+1)begin
                a_valid=rng[0];b_valid=rng[1];memory_ready=rng[2];memory_error=rng[3];memory_read_data=rng[15:8];
                a_address=rng[19:0];b_address=~rng[19:0];a_write=rng[5];b_write=~rng[5];a_write_data=rng[23:16];b_write_data=~rng[23:16];#1;
                check(owner_valid && owner_b==expected_owner,"ownership survives byte gaps, waits and errors");
                check(memory_valid===(expected_owner ? b_valid : a_valid),"only selected valid routed");
                check(memory_address===(expected_owner ? b_address : a_address) && memory_write_data===(expected_owner ? b_write_data : a_write_data) && memory_write===(expected_owner ? b_write : a_write),"selected payload routed");
                check(expected_owner ? (!a_ready && a_read_data==0 && !a_error && b_ready==memory_ready && b_read_data==memory_read_data && b_error==memory_error) :
                    (!b_ready && b_read_data==0 && !b_error && a_ready==memory_ready && a_read_data==memory_read_data && a_error==memory_error),"ready/read/error isolation");
                if(memory_valid && memory_ready)begin if(expected_owner)serviced_b=serviced_b+1;else serviced_a=serviced_a+1;end
                tick();
            end
            // Release the owner; no byte may escape during the release bubble.
            a_request=0;b_request=0;#1;check(!memory_valid && !a_ready && !b_ready,"withdrawn owner cannot access memory");tick();check(!owner_valid,"owner released");
        end
        check(serviced_a>100 && serviced_b>100,"both contending clients make progress");
        a_request=1;b_request=1;a_valid=1;b_valid=1;tick();initialize=1;#1;
        check(!memory_valid && !a_ready && !b_ready,"INIT suppresses current owner");tick();initialize=0;a_request=0;b_request=0;tick();
        check(!owner_valid,"INIT cancels ownership");
        a_request=0;b_request=1;b_valid=1;tick();check(owner_valid && owner_b,"B-only request");
        $display("PASS memory arbiter: %0d checks",checks);$finish;
    end
endmodule
