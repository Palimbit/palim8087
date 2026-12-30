// SPDX-License-Identifier: GPL-3.0-or-later
// Original architectural-state primitive; see docs/control.md for limits.
// No timing, arithmetic exception detection or CPU bus protocol is implemented.
`timescale 1ns/1ps
module palim8087_control_state (
    input wire clk,
    input wire initialize,
    input wire step_enable,
    input wire [3:0] operation,
    input wire [15:0] operand_word,
    // Internal atomic restore event (operation 12), never a decoded opcode.
    // Admit idle images or canonical pending images. Recompute pending from
    // restored masks/flags; do not resume a serialized execution-BUSY bit.
    input wire [15:0] restore_status_word,
    input wire [3:0] restore_condition_mask,
    input wire [2:0] stack_top,
    // NEU events are one-step pulses, already serialized by the future controller.
    input wire [5:0] exception_set,
    input wire busy_set,
    input wire busy_clear,
    input wire [3:0] condition_write_mask,
    input wire [3:0] condition_invalidate_mask,
    // Knowledge bookkeeping is independent of the raw CC write. Explicitly
    // poison selected fields after a write without suppressing their values.
    input wire [3:0] condition_unknown_mask,
    input wire [3:0] condition_data,
    input wire cpu_waiting,
    output reg [15:0] control_word,
    output wire [15:0] control_defined_mask,
    output wire [15:0] status_word,
    output wire [15:0] status_defined_mask,
    output wire busy,
    output wire execution_active,
    output wire interrupt_pin,
    output reg interrupt_pending
);
    reg [5:0] exceptions, next_exceptions;
    reg [3:0] condition_code, condition_defined;
    reg execution_busy, next_execution_busy;
    reg [15:0] next_control;
    // TOP is restored by the compact register bank in the same commit.
    wire [2:0] unused_restore_top=restore_status_word[13:11];
    wire restore_pending=|(restore_status_word[5:0] & ~operand_word[5:0]);
    wire restore_supported=!restore_status_word[6] &&
        ((!restore_status_word[15] && !restore_status_word[7]) ||
         (restore_status_word[15] && restore_status_word[7] && restore_pending));

    // Reserved CW bits are retained internally on load, but are not certified.
    assign control_defined_mask=16'h1fbf;
    assign busy=execution_busy || interrupt_pending;
    assign execution_active=execution_busy;
    assign interrupt_pin=interrupt_pending && (!control_word[7] || cpu_waiting);
    assign status_word={busy,condition_code[3],stack_top,condition_code[2:0],
                        interrupt_pending,1'b0,exceptions};
    // CC values are architecturally indeterminate after initialization. Export
    // a validity mask instead of declaring our deterministic zero a chip fact.
    assign status_defined_mask=16'hb8bf |
        {1'b0,condition_defined[3],3'b0,condition_defined[2:0],8'b0};

    always_comb begin
        next_control=control_word;
        case (operation)
            4'd3: next_control[7]=0;
            4'd4: next_control[7]=1;
            4'd5: next_control=operand_word;
            default: ;
        endcase
        next_exceptions=exceptions | exception_set;
        next_execution_busy=execution_busy;
        if (busy_clear) next_execution_busy=0;
        if (busy_set) next_execution_busy=1;
    end

    always @(posedge clk) begin
        if (initialize || (step_enable && operation==4'd1)) begin
            control_word<=16'h03ff;
            exceptions<=0;
            interrupt_pending<=0;
            execution_busy<=0;
            condition_code<=0;
            condition_defined<=0;
        end else if (step_enable && operation==4'd12) begin
            if (restore_supported) begin
                control_word<=operand_word;
                exceptions<=restore_status_word[5:0];
                condition_code<={restore_status_word[14],restore_status_word[10:8]};
                condition_defined<=restore_condition_mask;
                execution_busy<=0;
                interrupt_pending<=restore_pending;
            end
        end else if (step_enable) begin
            control_word<=next_control;
            condition_code<=(condition_code & ~condition_write_mask) |
                            (condition_data & condition_write_mask);
            // The sequencer can invalidate condition fields left undefined by
            // an instruction without inventing a certified hardware value.
            condition_defined<=((condition_defined & ~condition_invalidate_mask) | condition_write_mask) & ~condition_unknown_mask;
            if (operation==4'd2) begin
                // FNCLEX clears flags, pending request and BUSY, preserving CW,
                // CC and TOP. The sequencer must serialize conflicting events.
                exceptions<=0;
                interrupt_pending<=0;
                execution_busy<=0;
            end else begin
                exceptions<=next_exceptions;
                execution_busy<=next_execution_busy;
                // IR is sticky until explicit clear; masking a pending event
                // does not acknowledge it. FLDCW can expose a stored exception.
                interrupt_pending<=interrupt_pending |
                    (|(next_exceptions & ~next_control[5:0]));
            end
        end
    end
endmodule
