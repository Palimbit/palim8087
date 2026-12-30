// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module fyl2x_power_two_tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg initialize = 1, step_enable = 1, request_valid = 0, response_ready = 0;
    reg [79:0] request_x, request_y;
    reg [1:0] request_precision, request_rounding;
    wire request_ready, response_valid, response_unsupported, working;
    wire [79:0] response_data;
    wire [1:0] response_tag;
    wire [5:0] response_exceptions;
    wire [6:0] response_cycles;
    reg [252:0] vectors [0:8191];
    reg [4095:0] path;
    reg [79:0] wanted;
    reg [1:0] tag;
    reg [5:0] flags;
    reg rejected;
    integer vector_index, count, edges, checks = 0;

    palim8087_fyl2x_power_two dut (.request_log_one_plus(1'b0),.request_overflow_mask(1'b1),.request_underflow_mask(1'b1),.*);

    task tick;
        @(posedge clk); #1;
    endtask

    task verify(input logic okay, input string why);
        checks = checks + 1;
        if (okay !== 1'b1)
            $fatal(1, "vector %0d, %s, got %020h expected %020h", vector_index, why, response_data, wanted);
    endtask

    task start_case(input integer which);
        {request_x, request_y, request_precision, request_rounding,
            wanted, tag, flags, rejected} = vectors[which];
        request_valid = 1;
        #1;
        verify(request_ready, "accept");
        tick();
        request_valid = 0;
        request_x = ~request_x;
        request_y = ~request_y;
        request_precision = ~request_precision;
        request_rounding = ~request_rounding;
    endtask

    task finish_case;
        edges = 0;
        while (!response_valid && edges < 100) begin
            verify(working && !request_ready, "working");
            if (vector_index % 79 == 0 && edges == 10) begin
                step_enable = 0;
                repeat (4) begin
                    tick();
                    verify(working && !response_valid, "pause");
                end
                step_enable = 1;
            end
            tick();
            edges = edges + 1;
        end
        verify(response_valid && !working && response_cycles === 7'(edges), "single completion and cycle count");
        verify({response_data,response_tag,response_exceptions,response_unsupported}
               === {wanted,tag,flags,rejected}, "payload");
        if (vector_index % 43 == 0) begin
            repeat (2) begin
                tick();
                verify(response_valid && !request_ready && response_data === wanted,
                       "hold while backpressured");
            end
        end
        response_ready = 1;
        step_enable = 0;
        tick();
        verify(!response_valid && !request_ready, "consume while paused");
        response_ready = 0;
        step_enable = 1;
    endtask

    initial begin
        if (!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count)
            || count < 1 || count > 8192)
            $fatal(1,"missing vectors");
        $readmemh(path,vectors,0,count-1);
        tick();
        initialize = 0;
        for (vector_index = 0; vector_index < count; vector_index = vector_index + 1) begin
            start_case(vector_index);
            finish_case();
        end
        start_case(0);
        repeat(12) tick();
        verify(working, "before initialize");
        initialize = 1;
        tick();
        initialize = 0;
        repeat (60) tick();
        verify(!working && !response_valid, "cancel product child");
        start_case(0);
        finish_case();
        $display("PASS FYL2X powers of two: %0d checks, %0d vectors",checks,count);
        $finish;
    end
endmodule
