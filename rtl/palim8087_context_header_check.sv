// SPDX-License-Identifier: GPL-3.0-or-later
// Shared existing bounded admission policy, not new silicon qualification.
`timescale 1ns/1ps
module palim8087_context_header_check(
    input wire [15:0] control_word,status_word,
    input wire [12:0] reserved_bits,
    output wire supported
);
    wire pending_flags=|(status_word[5:0] & ~control_word[5:0]);
    wire unused_fields=^{control_word[15:6],status_word[14:8]};
    assign supported=!(|reserved_bits) && !status_word[6] &&
        ((!status_word[15] && !status_word[7]) ||
         (status_word[15] && status_word[7] && pending_flags));
endmodule
