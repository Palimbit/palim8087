// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module f2xm1_software_words_tb #(parameter bit ENABLE_PC24=0, ENABLE_PC53=0);
    reg clk = 0;
    always #5 clk = ~clk;

    reg initialize = 1, step_enable = 1, request_valid = 0, response_ready = 0;
    reg [79:0] request_data;
    reg request_pc24=0, request_pc53=0;
    wire request_ready, response_valid, response_unsupported, working;
    wire [79:0] response_data;
    wire [8:0] response_cycles;
    reg [162:0] vectors [0:8191];
    reg [4095:0] fixture;
    integer count, checks = 0, which, edges, cancellation;
    reg [79:0] expected;
    reg expected_error;

    palim8087_f2xm1_software_words #(.ENABLE_PC24(ENABLE_PC24), .ENABLE_PC53(ENABLE_PC53)) dut (.*);

    task tick;
        @(posedge clk); #1;
    endtask

    task check(input bit okay, input string description);
        checks = checks + 1;
        if (!okay) $fatal(1, "vector %0d after %0d edges: %s, got %020h expected %020h",
                         which, edges, description, response_data, expected);
    endtask

    task start(input [79:0] value);
        request_data = value;
        request_valid = 1;
        #1;
        check(request_ready === 1'b1, "request ready");
        tick();
        request_valid = 0;
        request_data = ~value;
        request_pc24 = !request_pc24;
        request_pc53 = !request_pc53;
    endtask

    task run_case(input integer index);
        {request_pc53, request_pc24, request_data, expected, expected_error} = vectors[index];
        start(request_data);
        edges = 0;
        while (!response_valid && edges < 400) begin
            check(working === 1'b1 && request_ready === 1'b0, "busy rejects a new operand");
            if (index % 111 == 0 && edges == 12) begin
                step_enable = 0;
                repeat (4) begin
                    tick();
                    check(working === 1'b1 && response_valid === 1'b0, "pause in progress");
                end
                step_enable = 1;
            end
            tick();
            edges = edges + 1;
        end
        check(response_valid === 1'b1 && working === 1'b0, "completed exactly once");
        check(response_cycles === 9'(edges), "elapsed service steps");
        check(response_data === expected && response_unsupported === expected_error, "result word");
        if (index % 47 == 0) begin
            request_valid = 1;
            repeat (3) begin
                tick();
                check(response_valid === 1'b1 && request_ready === 1'b0, "backpressure");
                check(response_data === expected && response_unsupported === expected_error
                      && response_cycles === 9'(edges), "retained response");
            end
            request_valid = 0;
        end
        response_ready = 1;
        step_enable = 0;
        tick();
        check(response_valid === 1'b0 && request_ready === 1'b0, "drain while paused");
        step_enable = 1;
        response_ready = 0;
    endtask

    initial begin
        if (!$value$plusargs("vectors=%s", fixture) || !$value$plusargs("count=%d", count)
            || count < 1 || count > 8192)
            $fatal(1, "missing or invalid fixture");
        $readmemh(fixture, vectors, 0, count - 1);
        tick();
        initialize = 0;
        for (which = 0; which < count; which = which + 1)
            run_case(which);
        for (cancellation = 1; cancellation <= 12; cancellation = cancellation + 1) begin
            edges = 0;
            request_pc24 = ENABLE_PC24;
            request_pc53 = 0;
            start(80'h3ffe8000000000000000);
            while (dut.state != cancellation[3:0] && edges < 350) begin
                tick();
                edges = edges + 1;
            end
            check(working === 1'b1 && dut.state == cancellation[3:0], "test reaches cancellation stage");
            initialize = 1;
            request_valid = 1;
            tick();
            check(response_valid === 1'b0 && working === 1'b0 && request_ready === 1'b0,
                  "INIT suppresses result and request");
            initialize = 0;
            request_valid = 0;
            repeat (2) tick();
            check(response_valid === 1'b0 && working === 1'b0, "no deferred completion");
            run_case(0);
        end
        $display("PASS F2XM1 software words: %0d checks, %0d vectors and %0d cancellation stages",
                 checks, count, cancellation - 1);
        $finish;
    end
endmodule
