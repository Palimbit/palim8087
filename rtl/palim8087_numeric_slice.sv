// SPDX-License-Identifier: GPL-3.0-or-later
// Internal command laboratory: control, loads and ordinary register arithmetic.
// No CPU queue tracking, operand bus collection or original latency schedule.
`timescale 1ns/1ps
module palim8087_numeric_slice #(
    parameter bit CONTEXT_BYTE_MEMORY=1'b0,
    parameter bit PREPARE_WRITES=1'b0,
    parameter bit STORE_COMMIT_RESPONSE=1'b0,
    parameter bit EXPERIMENTAL_FPTAN=1'b0,
    parameter bit EXPERIMENTAL_F2XM1=1'b0,
    parameter bit EXPERIMENTAL_LOGARITHM=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_TINY=1'b0,
    parameter bit EXPERIMENTAL_FBSTP_FRACTIONAL=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GAP33=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_SUB33=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_TABLE=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GAP31=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_GENERAL=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_D14=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_PC64_VECTORING=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_NO_ROTATION=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_ZERO_Y=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_SIGNED=1'b0,
    parameter bit EXPERIMENTAL_FPATAN_RAW_SPECIAL=1'b0,
    parameter bit EXPERIMENTAL_ROUND_C1=1'b0
) (
    input wire clk,initialize,step_enable,
    input wire request_valid,
    output wire request_ready,
    input wire [7:0] request_opcode,request_modrm,
    input wire [79:0] request_data,
    // Address metadata supplied by the future CPU tracker. A false valid bit
    // invalidates IP/opcode knowledge for accepted NEU work, not its execution.
    input wire pointer_power_initialize,request_pointer_valid,
    input wire [19:0] request_instruction_address,request_operand_address,
    output wire [19:0] instruction_address,operand_address,
    output wire [10:0] instruction_opcode,
    output wire [2:0] pointer_defined_mask,
    // Ordered 16-bit environment/full-context stream, separate from <=10-byte
    // numeric store packets. Completion follows final transfer and ISA effects.
    output wire context_memory_write_valid,
    input wire context_memory_write_ready,
    output wire [15:0] context_memory_write_data,
    output wire [5:0] context_memory_word_index,
    input wire context_memory_read_valid,
    output wire context_memory_read_ready,
    input wire [15:0] context_memory_read_data,
    output wire context_next_write_valid,
    output wire [15:0] context_next_write_data,
    output wire context_after_next_write_valid,
    output wire [15:0] context_after_next_write_data,
    output wire context_byte_valid,
    input wire context_byte_ready,
    output wire context_byte_write,
    output wire [19:0] context_byte_address,
    output wire [7:0] context_byte_write_data,
    input wire [7:0] context_byte_read_data,
    input wire context_byte_error,
    output wire context_faulted,
    input wire cpu_waiting,
    output wire response_valid,
    input wire response_ready,
    output reg [1:0] response_code,
    output reg response_numeric,
    output reg [15:0] response_word,response_defined_mask,
    output reg [5:0] response_exceptions,
    output reg [7:0] response_cycles,
    output reg response_cycles_saturated,
    // A store packet is accepted atomically by the normalized memory sink.
    // The physical CPU adapter must perform/guarantee that write on handshake.
    output reg response_memory_write,
    output reg [79:0] response_memory_data,
    output reg [3:0] response_memory_bytes,
    output wire [2:0] stack_top,
    output wire [15:0] tag_word,control_word,status_word,status_defined_mask,
    output wire busy,interrupt_pin,interrupt_pending,
    // Read-only internal inspection port; no physical CPU interface implied.
    input wire inspect_valid,
    output wire inspect_ready,
    input wire [2:0] inspect_slot,inspect_limb,
    output wire inspect_response_valid,
    input wire inspect_response_ready,
    output wire [15:0] inspect_response_data,
    output wire inspect_response_error
);
    localparam [4:0] IDLE=0,CONVERT=1,WRITE_REQUEST=2,WRITE_RESPONSE=3,METADATA=4,REPORT=5,
                     READ_REQUEST=6,READ_RESPONSE=7,ARITH_START=8,ARITH_WAIT=9,POP_METADATA=10,
                     STORE_START=11,STORE_WAIT=12,STORE_REPORT=13,STORE_DRAIN=14,SQRT_START=15,SQRT_WAIT=16,TRANSFER_EXECUTE=17,
                     ROUND_INTEGER_START=18,ROUND_INTEGER_WAIT=19,COMPARE_START=20,COMPARE_WAIT=21,MEMORY_CONVERT=22,
                     REMAINDER_START=24,REMAINDER_WAIT=25,CONTEXT_WAIT=26,CONTEXT_POST=27,
                     TANGENT_START=28,TANGENT_WAIT=29,F2XM1_START=30,F2XM1_WAIT=31;
    reg [4:0] state;
    reg [2:0] destination,limb,original_top,source_slot;
    reg arithmetic_kind,pop_after,read_second,reverse_after;
    reg store_kind,store_acknowledged,completion_reported;
    reg sqrt_kind;
    reg round_integer_kind;
    reg scale_kind;
    reg remainder_kind;
    reg tangent_kind;
    reg f2xm1_kind,logarithm_kind,fpatan_tiny_kind;
    reg fpatan_residue_pending,fpatan_residue_borrow;
    reg [2:0] fpatan_pc64_scan_index,fpatan_pc64_scan_count;
    reg context_kind,saved_context_full,saved_context_load;
    reg [1:0] pair_tag_a,pair_tag_b;
    reg [3:0] previous_condition,previous_condition_mask;
    reg compare_kind,saved_examine,saved_test,pop_twice;
    reg memory_kind;
    reg operand_denormal;
    reg [3:0] completion_condition,completion_condition_mask;
    // E8087 software-qualified direction of destination rounding. The
    // raw C1 latch is separate from the architectural defined-bit mask.
    reg rounding_c1_valid,rounding_c1;
    reg [1:0] compare_tag_a,compare_tag_b;
    reg transfer_kind,push_after,exchange_more,source_a_empty,source_b_empty;
    reg [3:0] saved_transfer;
    reg [1:0] saved_tag_a,saved_tag_b;
    reg [79:0] transfer_data;
    reg [2:0] saved_store_format;
    reg [3:0] saved_store_bytes;
    reg [1:0] saved_source_tag;
    reg [1:0] saved_operation,saved_precision,saved_rounding;
    reg [5:0] saved_masks;
    reg saved_affine,special_result;
    reg [79:0] special_data;
    reg [79:0] operand_a,operand_b;
    reg pending_response,indefinite_result,commit_payload;
    reg [1:0] completion_code,completion_tag;
    reg [5:0] completion_exceptions;
    reg [7:0] elapsed,completion_cycles;
    reg elapsed_saturated,completion_saturated;
    wire [7:0] elapsed_next=elapsed==8'hff ? elapsed : elapsed+8'd1;
    wire saturated_next=elapsed_saturated || elapsed==8'hff;
    wire [3:0] control_operation;
    wire control_supported,load_supported,arithmetic_supported,store_supported;
    wire context_supported,context_load,context_decode_full;
    wire [6:0] unused_context_bytes;
    wire context_request_ready,context_response_valid,context_response_error,context_response_rejected;
    wire unused_context_working,unused_context_save_committed,unused_context_full;
    wire restored_pointer_valid;
    wire [19:0] restored_instruction_address,restored_operand_address;
    wire [10:0] restored_instruction_opcode;
    wire control_command_ready,unused_execution_active;
    wire [2:0] store_format;
    wire [3:0] store_bytes;
    wire store_pop;
    wire transfer_supported,transfer_push,transfer_pop;
    wire compare_supported,compare_examine,compare_test;
    wire [1:0] compare_pops;
    wire [2:0] compare_index;
    wire [2:0] compare_slot=stack_top+compare_index;
    wire [2:0] scale_slot=stack_top+3'd1;
    wire memory_supported,memory_compare,memory_pop,memory_reverse;
    wire [1:0] memory_operation;
    wire [2:0] memory_format;
    wire [3:0] unused_memory_bytes;
    wire [3:0] transfer_operation;
    wire [79:0] transfer_constant_data;
    wire [2:0] transfer_index;
    wire [2:0] transfer_slot=stack_top+transfer_index;
    wire [1:0] top_tag=tag_word[2*stack_top +: 2];
    wire [1:0] indexed_tag=tag_word[2*transfer_slot +: 2];
    wire [1:0] transfer_source_tag=transfer_operation==1 ? indexed_tag : top_tag;
    wire transfer_constant=transfer_operation==7 || transfer_operation==8 || transfer_operation>=11;
    wire transfer_no_read=transfer_constant || transfer_operation==9;
    wire [1:0] arithmetic_operation;
    wire arithmetic_reverse,arithmetic_indexed,arithmetic_pop;
    wire [2:0] arithmetic_index;
    wire [2:0] load_format,unused_stack_index;
    wire [3:0] unused_operand_bytes;
    wire control_memory_read,control_memory_write;
    wire unused_control_supported,unused_control_memory_read,unused_control_memory_write;
    wire cu_command=control_supported && control_operation>=1 && control_operation<=7;
    wire slot_available=!pending_response || response_ready;
    wire ram_response_valid,ram_response_error,ram_request_ready,neu_ready;
    wire [15:0] ram_response_data,store_word,store_defined_mask;
    wire regular_idle=state==IDLE && !interrupt_pending && !ram_response_valid && !inspect_valid && !context_faulted;
    wire context_idle=state==IDLE && !ram_response_valid && !inspect_valid && !context_faulted;
    wire front_enabled=step_enable && !initialize && slot_available;
    wire context_state=state==CONTEXT_WAIT || state==CONTEXT_POST;
    wire control_allowed=(cu_command || (state==IDLE && !interrupt_pending)) &&
        (!context_state || control_operation==1);
    assign request_ready=front_enabled && (control_supported ? (control_allowed && control_command_ready) :
        context_supported ? (context_idle && context_request_ready) : regular_idle);
    wire accepted=request_valid && request_ready;
    // Keep ordinary NEU acceptance independent of context readiness.
    wire numeric_accepted=request_valid && front_enabled && !control_supported && !context_supported && regular_idle;
    // Keep control acceptance independent of RAM response_valid: FNINIT
    // combinationally suppresses that channel during cancellation.
    wire control_attempt=request_valid && front_enabled && control_supported && control_allowed;
    wire control_commit=control_attempt && control_command_ready;
    wire post_command=state==CONTEXT_POST && !control_attempt;
    wire post_commit=post_command && control_command_ready;
    wire context_begin=accepted && context_supported;
    wire load_begin=numeric_accepted && load_supported;
    wire arithmetic_begin=numeric_accepted && !load_supported && arithmetic_supported;
    wire store_begin=numeric_accepted && !load_supported && !arithmetic_supported && store_supported;
    wire sqrt_supported=request_opcode==8'hd9 && request_modrm==8'hfa;
    wire sqrt_begin=numeric_accepted && sqrt_supported;
    wire round_integer_supported=request_opcode==8'hd9 && request_modrm==8'hfc;
    wire round_integer_begin=numeric_accepted && round_integer_supported;
    wire scale_supported=request_opcode==8'hd9 && request_modrm==8'hfd;
    wire scale_begin=numeric_accepted && scale_supported;
    // An unmasked I or D from FPREM: C1 and C2 are written, C0 and C3 kept.
    wire remainder_trap=|(completion_exceptions[1:0] & ~saved_masks[1:0]);
    wire remainder_supported=request_opcode==8'hd9 && request_modrm==8'hf8;
    wire remainder_begin=numeric_accepted && remainder_supported;
    wire compare_begin=numeric_accepted && compare_supported;
    wire memory_begin=numeric_accepted && memory_supported;
    wire transfer_begin=numeric_accepted && transfer_supported;
    wire [2:0] proposed_top=stack_top-3'd1;
    wire overflow=tag_word[2*proposed_top +: 2]!=2'b11;
    // FPTAN has I/P, not the later x87 D/U/domain policy (Intel S-53).
    // Admit only qualified stack responses until its numeric profile is ready.
    // Masked overflow overwrites the pushed slot and preserves the old ST(0).
    // Masked empty source without overflow remains outside coverage.
    wire tangent_stack_fault=top_tag==3 || overflow;
    wire tangent_stack_supported=request_opcode==8'hd9 && request_modrm==8'hf2 &&
        tangent_stack_fault && (!control_word[0] || overflow);
    wire tangent_stack_begin=numeric_accepted && tangent_stack_supported;
    wire tangent_numeric_supported=EXPERIMENTAL_FPTAN && request_opcode==8'hd9 && request_modrm==8'hf2 &&
        !tangent_stack_fault && (top_tag==0 || top_tag==1);
    wire tangent_numeric_begin=numeric_accepted && tangent_numeric_supported;
    wire f2xm1_supported=EXPERIMENTAL_F2XM1 && request_opcode==8'hd9 && request_modrm==8'hf0 && (top_tag==0 || top_tag==1);
    wire f2xm1_begin=numeric_accepted && f2xm1_supported;
    wire [1:0] logarithm_y_tag=tag_word[2*scale_slot +: 2];
    wire logarithm_one_plus_supported=EXPERIMENTAL_LOGARITHM && request_modrm==8'hf9 && top_tag<=2'd1 && logarithm_y_tag<=2'd1;
    wire logarithm_supported=request_opcode==8'hd9 && (logarithm_one_plus_supported ||
        (EXPERIMENTAL_LOGARITHM && request_modrm==8'hf1 && top_tag==0 && logarithm_y_tag<=2'd1));
    wire logarithm_begin=numeric_accepted && logarithm_supported;
    wire fpatan_tiny_supported=EXPERIMENTAL_FPATAN_TINY && request_opcode==8'hd9
        && request_modrm==8'hf3 && control_word[9:8]!=2'd1
        && ((top_tag==0 && (tag_word[2*scale_slot +: 2]==0 ||
            (EXPERIMENTAL_FPATAN_ZERO_Y && tag_word[2*scale_slot +: 2]==1))) ||
            (EXPERIMENTAL_FPATAN_RAW_SPECIAL && EXPERIMENTAL_FPATAN_SIGNED &&
             (top_tag==0 || top_tag==2) &&
             (tag_word[2*scale_slot +: 2]==0 || tag_word[2*scale_slot +: 2]==2)));
    wire fpatan_tiny_begin=numeric_accepted && fpatan_tiny_supported;
    wire numeric_begin=load_begin || arithmetic_begin || store_begin || sqrt_begin || transfer_begin || round_integer_begin || compare_begin || memory_begin || scale_begin || remainder_begin || tangent_stack_begin || tangent_numeric_begin || f2xm1_begin || logarithm_begin || fpatan_tiny_begin;
    wire outside_subset=numeric_accepted && !load_supported && !arithmetic_supported && !store_supported && !sqrt_supported && !transfer_supported && !round_integer_supported && !compare_supported && !memory_supported && !scale_supported && !remainder_supported && !tangent_stack_supported && !tangent_numeric_supported && !f2xm1_supported && !logarithm_supported && !fpatan_tiny_supported;
    wire cancel_load=control_commit && control_operation==1;
    wire transfer_empty=(!transfer_no_read && transfer_source_tag==3) ||
                        (transfer_operation==4 && indexed_tag==3) || (transfer_push && overflow);
    wire [2:0] indexed_slot=stack_top+arithmetic_index;
    wire empty_operand=tag_word[2*stack_top +: 2]==3 || tag_word[2*indexed_slot +: 2]==3;

    wire arithmetic_ready,arithmetic_valid,arithmetic_unsupported,arithmetic_working;
    wire [79:0] arithmetic_data;
    wire [1:0] arithmetic_tag;
    wire [5:0] arithmetic_exceptions;
    wire arithmetic_even_underflow_midpoint,arithmetic_underflow_precarry;
    wire [2:0] arithmetic_grs;
    wire [2:0] arithmetic_divide_tail;
    wire [15:0] fpatan_exponent_gap={1'b0,operand_a[78:64]}-{1'b0,operand_b[78:64]};
    wire fpatan_fraction_at_least_one=operand_b[63:0]>=operand_a[63:0];
    // Sign for canonical normal magnitudes 0<|Y|<=|X|, as measured on an
    // Intel D8087-2: below raw gap 64 the sign of Y, then the XOR of both.
    // Early rotation/Padé clears both signs; the short path restores XOR
    // after selecting the corresponding positive-magnitude rounding mode.
    wire fpatan_reserved_a=operand_a[78:64]==0 || operand_a[78:64]==15'h7fff;
    wire fpatan_reserved_b=operand_b[78:64]==0 || operand_b[78:64]==15'h7fff;
    wire fpatan_magnitude_ordered=!fpatan_exponent_gap[15] &&
        (fpatan_exponent_gap!=0 || operand_b[63:0]<=operand_a[63:0]);
    wire fpatan_normal_domain=saved_tag_a==2'd0 && saved_tag_b==2'd0 && operand_a[63] && operand_b[63] &&
        !fpatan_reserved_a && !fpatan_reserved_b && fpatan_magnitude_ordered;
    // Out-of-spec E8087 observation: with an explicit J bit, exponents
    // 0/7fff participate on their raw scale, not as IEEE zero/NaN/Inf.
    // Require corresponding tags, never reinterpret an empty or a ZERO tag.
    wire fpatan_raw_profile=EXPERIMENTAL_FPATAN_RAW_SPECIAL && EXPERIMENTAL_FPATAN_SIGNED && fpatan_tiny_kind;
    wire fpatan_raw_normalized=fpatan_raw_profile && (fpatan_reserved_a || fpatan_reserved_b) &&
        saved_tag_a==(fpatan_reserved_a ? 2'd2 : 2'd0) && saved_tag_b==(fpatan_reserved_b ? 2'd2 : 2'd0) &&
        operand_a[63] && operand_b[63] && fpatan_magnitude_ordered;
    wire fpatan_raw_equal_unnormal=fpatan_raw_profile && !operand_a[63] && |operand_a[62:0] &&
        operand_a[78:0]==operand_b[78:0] && saved_tag_a==saved_tag_b &&
        (saved_tag_a==2'd2 || (!fpatan_reserved_a && saved_tag_a==2'd0));
    wire fpatan_signed_normal=EXPERIMENTAL_FPATAN_SIGNED && fpatan_tiny_kind &&
        (fpatan_normal_domain || fpatan_raw_normalized);
    wire fpatan_late_negative=fpatan_signed_normal && fpatan_exponent_gap>=16'd64 && (operand_a[79]^operand_b[79]);
    wire [1:0] fpatan_effective_rounding=fpatan_late_negative && (saved_rounding==2'd1 || saved_rounding==2'd2) ?
        ~saved_rounding : saved_rounding;
    wire [79:0] arithmetic_operand_a={operand_a[79] && !fpatan_signed_normal,operand_a[78:0]};
    wire [79:0] arithmetic_operand_b={operand_b[79] && !fpatan_signed_normal,operand_b[78:0]};
    // For equal normal significands, Y/X is exactly 2^-gap. At
    // gaps 26..33 are independently bounded by the alternating atan
    // series and E8087 1.3, including the physical P87NEXT witness.
    // Measured on an Intel D8087-2: below raw gap 64 the arctangent is
    // always produced with 64 bits and nearest, whatever the control word
    // says. From gap 64 on it is the plain quotient Y/X under PC and RC.
    wire fpatan_wide=fpatan_tiny_kind && fpatan_exponent_gap<16'd64;
    wire fpatan_dyadic=fpatan_tiny_kind &&
        fpatan_exponent_gap>=16'd26 && fpatan_exponent_gap<=16'd33 &&
        operand_a[63:0]==operand_b[63:0];
    // Nearest predecessor count for gap26..31:
    // floor(2^(64-2*gap)/3), expressed as the low twelve significand bits.
    reg [11:0] fpatan_dyadic_tail;
    always_comb begin
        case(fpatan_exponent_gap)
            16'd26: fpatan_dyadic_tail=12'haab;
            16'd27: fpatan_dyadic_tail=12'heaB;
            16'd28: fpatan_dyadic_tail=12'hfab;
            16'd29: fpatan_dyadic_tail=12'hfeb;
            16'd30: fpatan_dyadic_tail=12'hffb;
            default: fpatan_dyadic_tail=12'hfff;
        endcase
    end
    wire [14:0] fpatan_dyadic_exponent=15'd16382-fpatan_exponent_gap[14:0];
    wire fpatan_dyadic_correction=fpatan_dyadic && fpatan_exponent_gap<=16'd31;
    // The remaining PC64 raw-gap-33 branch uses a chopped quotient and
    // its original GRS. The residual-square path changes the rounding
    // threshold from 1/2 to 3/4 of the full temporary ULP.
    wire fpatan_pc64_gap33=fpatan_tiny_kind &&
        ((EXPERIMENTAL_FPATAN_PC64_GAP33 && fpatan_exponent_gap==16'd33 && fpatan_fraction_at_least_one) ||
         (EXPERIMENTAL_FPATAN_SUB33 && fpatan_exponent_gap==16'd32 && !fpatan_fraction_at_least_one));
    // The measured PC64 residue boundaries at normalized gap 32 differ
    // by raw exponent gap and unjammed quotient tail. A separate enabled
    // edge captures the comparison before adjusting the full significand.
    wire fpatan_pc64_table=EXPERIMENTAL_FPATAN_PC64_TABLE && fpatan_tiny_kind &&
        ((fpatan_exponent_gap==16'd32 && fpatan_fraction_at_least_one) ||
         (fpatan_exponent_gap==16'd31 && !fpatan_fraction_at_least_one));
    // d31 with B>A has four or five cuts per raw quotient octant.
    // The dyadic endpoint stays on its already qualified special path.
    wire fpatan_pc64_gap31=EXPERIMENTAL_FPATAN_PC64_GAP31 && fpatan_tiny_kind &&
        fpatan_exponent_gap==16'd31 &&
        fpatan_fraction_at_least_one && !fpatan_dyadic;
    wire fpatan_pc64_gap31_dyadic=EXPERIMENTAL_FPATAN_PC64_GAP31 &&
        fpatan_dyadic && fpatan_exponent_gap==16'd31;
    // Sequential ROM read: one comparator for every cut, including the
    // earlier single-cut profile. No parallel bank of 36 comparators.
    (* romstyle = "M10K" *) reg [63:0] fpatan_pc64_scan_rom [0:63];
    integer fpatan_pc64_rom_i;
    initial begin
        for(fpatan_pc64_rom_i=0;fpatan_pc64_rom_i<64;fpatan_pc64_rom_i=fpatan_pc64_rom_i+1)
            fpatan_pc64_scan_rom[fpatan_pc64_rom_i]=64'd0;
        fpatan_pc64_scan_rom[6'd0]=64'ha953fd4eaf8e9b79;
        fpatan_pc64_scan_rom[6'd1]=64'hca1af286bca1af2b;
        fpatan_pc64_scan_rom[6'd2]=64'he000000000000004;
        fpatan_pc64_scan_rom[6'd3]=64'hf3b469cd00000000;
        fpatan_pc64_scan_rom[6'd8]=64'hadb6db6db6db6db9;
        fpatan_pc64_scan_rom[6'd9]=64'hca62c1d6e5b52921;
        fpatan_pc64_scan_rom[6'd10]=64'he246300100000000;
        fpatan_pc64_scan_rom[6'd11]=64'hf3b469cd00000000;
        fpatan_pc64_scan_rom[6'd16]=64'h87c3b66700000000;
        fpatan_pc64_scan_rom[6'd17]=64'hb333333333333335;
        fpatan_pc64_scan_rom[6'd18]=64'hcf623a5140000000;
        fpatan_pc64_scan_rom[6'd19]=64'he66666666666666a;
        fpatan_pc64_scan_rom[6'd20]=64'hf7def58a80000000;
        fpatan_pc64_scan_rom[6'd24]=64'h8e38e38e38e38e3a;
        fpatan_pc64_scan_rom[6'd25]=64'hb504f33400000000;
        fpatan_pc64_scan_rom[6'd26]=64'hcf623a5140000000;
        fpatan_pc64_scan_rom[6'd27]=64'he6c15a23159f3610;
        fpatan_pc64_scan_rom[6'd28]=64'hf7def58a80000000;
        fpatan_pc64_scan_rom[6'd32]=64'h9617e2cac0000000;
        fpatan_pc64_scan_rom[6'd33]=64'hba97286dba3a1b1b;
        fpatan_pc64_scan_rom[6'd34]=64'hd44394a000000000;
        fpatan_pc64_scan_rom[6'd35]=64'heb26a8f080000000;
        fpatan_pc64_scan_rom[6'd36]=64'hfbf7df5c80000000;
        fpatan_pc64_scan_rom[6'd40]=64'h9745d1745d1745d2;
        fpatan_pc64_scan_rom[6'd41]=64'hbc3c3c3c3c3c3c3e;
        fpatan_pc64_scan_rom[6'd42]=64'hd745d1745d1745d4;
        fpatan_pc64_scan_rom[6'd43]=64'heb26a8f080000000;
        fpatan_pc64_scan_rom[6'd44]=64'hfbf7df5c80000000;
        fpatan_pc64_scan_rom[6'd48]=64'ha000000000000001;
        fpatan_pc64_scan_rom[6'd49]=64'hc000000000000002;
        fpatan_pc64_scan_rom[6'd50]=64'hd90b21642c8590b5;
        fpatan_pc64_scan_rom[6'd51]=64'hef77508b43f49205;
        fpatan_pc64_scan_rom[6'd56]=64'ha32b2af8a2ff6618;
        fpatan_pc64_scan_rom[6'd57]=64'hc542e127c0000000;
        fpatan_pc64_scan_rom[6'd58]=64'hddb3d742c4caa73b;
        fpatan_pc64_scan_rom[6'd59]=64'hef77508b43f49205;
    end
    reg [63:0] fpatan_pc64_scan_cut;
    always @(posedge clk) begin
        if(step_enable && state==ARITH_WAIT && arithmetic_valid &&
           fpatan_pc64_gap31 && fpatan_pc64_scan_index<3'd5)
            fpatan_pc64_scan_cut<=fpatan_pc64_scan_rom[{arithmetic_divide_tail,fpatan_pc64_scan_index}];
    end
    reg [63:0] fpatan_pc64_single_cut;
    reg fpatan_pc64_single_valid;
    always_comb begin
        fpatan_pc64_single_valid=1'b1;
        if(fpatan_fraction_at_least_one)begin
            case(arithmetic_divide_tail)
                3'd0: fpatan_pc64_single_cut=64'hc000000000000001;
                3'd1: fpatan_pc64_single_cut=64'hca62c1d6e5b52921;
                3'd2,3'd3: fpatan_pc64_single_cut=64'hddb3d742c4caa73b;
                3'd4,3'd5: fpatan_pc64_single_cut=64'hef77508b43f49205;
                3'd6: fpatan_pc64_single_cut=64'h9cc470a05212e7d0;
                default: fpatan_pc64_single_cut=64'haaaaaaaaaaaaaaab;
            endcase
        end else begin
            case(arithmetic_divide_tail[2:1])
                2'd0: fpatan_pc64_single_cut=64'hc000000000000001;
                2'd1: fpatan_pc64_single_cut=64'hccccccccccccccce;
                2'd2: fpatan_pc64_single_cut=64'hef77508b80000000;
                default: begin fpatan_pc64_single_cut=64'd0;fpatan_pc64_single_valid=1'b0;end
            endcase
        end
    end
    wire fpatan_pc64_scan_cut_valid=fpatan_pc64_scan_index!=0 &&
        (fpatan_pc64_scan_index<3'd5 || (fpatan_pc64_scan_index==3'd5 &&
         arithmetic_divide_tail>=3'd2 && arithmetic_divide_tail<=3'd5));
    wire fpatan_pc64_cut_reached=(fpatan_pc64_gap31 ? fpatan_pc64_scan_cut_valid : fpatan_pc64_single_valid) &&
        arithmetic_data[63:0]>=(fpatan_pc64_gap31 ? fpatan_pc64_scan_cut : fpatan_pc64_single_cut);
    wire fpatan_pc64_table_borrow=fpatan_pc64_cut_reached;
    wire fpatan_pc64_table_base_increment=fpatan_fraction_at_least_one && (&arithmetic_divide_tail[2:1]);
    wire fpatan_pc64_table_decrement=fpatan_residue_borrow && !fpatan_pc64_table_base_increment;
    wire fpatan_pc64_table_increment=!fpatan_residue_borrow && fpatan_pc64_table_base_increment;
    // Common Padé residue, positive normal PC64 normalized d16..32.
    // Raw d15 B<A is inside; raw d15 B>=A still requires rotation.
    wire fpatan_pc64_general_domain=EXPERIMENTAL_FPATAN_PC64_GENERAL &&
        fpatan_tiny_kind &&
        ((fpatan_exponent_gap>=16'd16 && fpatan_exponent_gap<=16'd31) ||
         (fpatan_exponent_gap==16'd15 && !fpatan_fraction_at_least_one) ||
         (fpatan_exponent_gap==16'd32 && fpatan_fraction_at_least_one));
    // Keep previously qualified faster profiles if explicitly enabled.
    // With those options off the same producer also covers d31/d32.
    wire fpatan_pc64_first_rotation=EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION &&
        fpatan_tiny_kind && fpatan_exponent_gap==16'd15 &&
        fpatan_fraction_at_least_one;
    wire fpatan_pc64_d14=EXPERIMENTAL_FPATAN_PC64_D14 && fpatan_tiny_kind &&
        fpatan_exponent_gap==16'd14;
    wire fpatan_pc64_vector_full=fpatan_tiny_kind &&
        EXPERIMENTAL_FPATAN_PC64_VECTORING &&
        fpatan_exponent_gap<=16'd15 &&
        (fpatan_exponent_gap!=0 || !fpatan_fraction_at_least_one) &&
        (fpatan_exponent_gap!=16'd15 || fpatan_fraction_at_least_one) &&
        !fpatan_pc64_first_rotation && !fpatan_pc64_d14;
    wire fpatan_pc64_vectoring=fpatan_pc64_first_rotation || fpatan_pc64_d14 || fpatan_pc64_vector_full;
    wire fpatan_equal=EXPERIMENTAL_FPATAN_NO_ROTATION && fpatan_tiny_kind &&
        (operand_a==operand_b || (fpatan_signed_normal && operand_a[78:0]==operand_b[78:0]));
    wire fpatan_direct=fpatan_pc64_vectoring || fpatan_equal;
    wire fpatan_pc64_general=fpatan_pc64_general_domain &&
        !fpatan_pc64_table && !fpatan_pc64_gap31 && !fpatan_dyadic;
    wire fpatan_pc64_general_dyadic=fpatan_pc64_general_domain && fpatan_dyadic;
    wire fpatan_common_ready,fpatan_common_valid,unused_fpatan_common_working;
    wire [79:0] fpatan_common_data;
    wire fpatan_pc64_gap33_square=arithmetic_data[63:32]>=32'hb504f334;
    wire fpatan_pc64_gap33_increment=fpatan_pc64_gap33_square ? (&arithmetic_grs[2:1]) :
        (arithmetic_grs[2] && ((|arithmetic_grs[1:0]) || arithmetic_data[0]));
    // The ratio is below 2 by at least one full ULP for 64-bit normal
    // significands, so this addition cannot carry into the exponent.
    wire [63:0] fpatan_pc64_adjustment=fpatan_pc64_gap31 ? -{61'd0,fpatan_pc64_scan_count} : fpatan_pc64_table ?
        (fpatan_pc64_table_decrement ? 64'hffffffffffffffff : {63'd0,fpatan_pc64_table_increment}) :
        {63'd0,fpatan_pc64_gap33_increment};
    wire [63:0] fpatan_pc64_gap33_rounded=arithmetic_data[63:0]+fpatan_pc64_adjustment;
    // Measured on an Intel D8087-2 for |Y/X| below the normal range.
    // Masked: the quotient rounds on the denormal grid at the PC width,
    // midpoints go up, and U is raised only under RC nearest or chop and
    // only while the rounded exponent stays zero (a zero result included).
    // Unmasked: a quotient that rounds up to the least normal is stored
    // unwrapped and without U.
    wire fpatan_short=fpatan_tiny_kind && !fpatan_wide;
    wire fpatan_half_up=fpatan_short && saved_masks[4] && arithmetic_exceptions[4] &&
        arithmetic_even_underflow_midpoint;
    wire [63:0] fpatan_half_bit=saved_precision==2'd0 ? 64'h0000010000000000 :
        saved_precision==2'd2 ? 64'h0000000000000800 : 64'd1;
    wire fpatan_masked_tiny=fpatan_short && saved_masks[4] && arithmetic_data[78:64]==15'd0;
    wire fpatan_least_normal=fpatan_short && !saved_masks[4] && arithmetic_exceptions[4] &&
        arithmetic_data[78:64]==15'h6001;
    wire [79:0] arithmetic_result=fpatan_dyadic_correction ?
        {1'b0,fpatan_dyadic_exponent,52'hfffffffffffff,fpatan_dyadic_tail} :
        fpatan_half_up ? {arithmetic_data[79:64],arithmetic_data[63:0] | fpatan_half_bit} :
        fpatan_least_normal ? {arithmetic_data[79],15'd1,arithmetic_data[63:0]} :
        arithmetic_data;
    wire [5:0] arithmetic_completed_exceptions=
        (arithmetic_exceptions & (fpatan_short && (saved_masks[4] || fpatan_least_normal) ? 6'b101111 : 6'b111111)) |
        ((fpatan_masked_tiny && saved_rounding[1]==saved_rounding[0]) ? 6'd16 : 6'd0) |
        ((memory_kind && operand_denormal && !arithmetic_unsupported) ? 6'd2 : 6'd0) |
        ((fpatan_tiny_kind && !arithmetic_unsupported) ? 6'd32 : 6'd0);
    // E8087 keeps the caller's RC from raw gap 64. Below that it
    // uses the nearest quotient while the normalized exponent is at
    // most -34. The narrower angles are determined by both fractions.
    // E8087 zero-Y endpoint is an unnormal zero significand for eX<16382,
    // not an IEEE atan2 result. Its early-rotation exponent and sign differ.
    // Require canonical operands and their captured tags; never extend to a
    // malformed FRSTOR word, X<=0, denormal, infinity, or empty stack.
    wire fpatan_zero_y=EXPERIMENTAL_FPATAN_ZERO_Y && fpatan_tiny_kind &&
        saved_tag_a==2'd0 && saved_tag_b==2'd1 && (!operand_a[79] || EXPERIMENTAL_FPATAN_SIGNED) && operand_a[63] &&
        operand_a[78:64]!=15'd0 && operand_a[78:64]!=15'h7fff && operand_b[78:0]==79'd0;
    wire fpatan_zero_early=operand_a[78:64]<15'd64;
    wire [14:0] fpatan_zero_exponent=operand_a[78:64]>=15'd16382 ? 15'd0 :
        operand_a[78:64]<15'd16 ? 15'h3fee :
        (fpatan_zero_early ? 15'd16381 : 15'd16382)-operand_a[78:64];
    wire [79:0] fpatan_zero_word={(operand_b[79] ^ (EXPERIMENTAL_FPATAN_SIGNED && operand_a[79])) && !fpatan_zero_early,fpatan_zero_exponent,64'd0};
    wire fpatan_tiny_admitted=(fpatan_normal_domain || fpatan_raw_normalized) &&
        ((!operand_a[79] && !operand_b[79]) || fpatan_signed_normal)
        && (fpatan_dyadic || fpatan_pc64_gap33 || fpatan_pc64_table || fpatan_pc64_gap31 || fpatan_pc64_general || fpatan_direct ||
            fpatan_exponent_gap>=16'd34 ||
            (fpatan_exponent_gap==16'd33 && !fpatan_fraction_at_least_one));
    wire arithmetic_increased;
    wire [8:0] unused_arithmetic_cycles;
    wire special_handled;
    wire [79:0] special_value;
    wire [1:0] special_tag;
    wire [5:0] special_exceptions;
    // S-69: a converted memory denormal still raises masked D when its
    // unnormal value completes via an exact infinity/zero special response.
    // Existing I pre-exception responses retain their selected policy;
    // converted-D dividend / zero remains excluded until D/Z is qualified.
    wire [5:0] special_completed_exceptions=special_exceptions |
        ((memory_kind && operand_denormal && special_exceptions==0) ? 6'd2 : 6'd0);
    wire store_ready,store_valid,store_unsupported,store_working,store_increased;
    wire [79:0] store_data;
    wire [5:0] store_exceptions;
    wire [6:0] unused_store_cycles;
    wire store_before_exception=|(store_exceptions & ~saved_masks & 6'b011001);
    wire sqrt_ready,sqrt_valid,sqrt_unsupported,sqrt_working,unused_sqrt_increased;
    wire [79:0] sqrt_data;
    wire [1:0] sqrt_tag;
    wire [5:0] sqrt_exceptions;
    wire [6:0] unused_sqrt_cycles;
    wire sqrt_before_exception=|(sqrt_exceptions & ~saved_masks & 6'b000111);
    wire scale_round_ready,scale_round_valid,scale_round_write,scale_round_c1,scale_round_unsupported;
    wire [79:0] scale_round_data;
    wire [1:0] scale_round_tag;
    wire [5:0] scale_round_exceptions;
    wire compare_ready,compare_valid,compare_unsupported,unused_compare_working;
    wire [3:0] compare_condition,compare_condition_mask;
    wire [5:0] compare_exceptions;
    wire [6:0] unused_compare_cycles;
    wire source_denormal_trap=memory_kind && operand_denormal && !saved_masks[1];

    wire converter_request_ready,converter_valid,converter_unsupported,unused_converter_working;
    wire [79:0] converter_data;
    wire [1:0] converter_tag;
    wire [5:0] converter_exceptions;
    wire [6:0] unused_converter_cycles;
    wire converter_failure=converter_unsupported || (|(converter_exceptions & ~control_word[5:0]));
    wire metadata_accept=state==METADATA && neu_ready;
    wire converter_release=(state==MEMORY_CONVERT && converter_valid && step_enable && !control_commit) ||
         (!arithmetic_kind && ((state==CONVERT && converter_valid && converter_failure && step_enable && !control_commit) || metadata_accept));
    wire [15:0] indefinite_word=limb==4 ? 16'hffff : limb==3 ? 16'hc000 : 16'd0;
    wire writing=state==WRITE_REQUEST;
    wire reading=state==READ_REQUEST;
    wire inspection=state==IDLE && !control_commit && !numeric_begin && !context_begin;
    wire [79:0] remainder_data;
    wire [1:0] remainder_tag;
    wire [3:0] remainder_condition,remainder_condition_mask;
    wire [5:0] remainder_exceptions;
    wire remainder_ready,remainder_valid,remainder_unsupported,remainder_working;
    wire [7:0] unused_remainder_cycles;
    wire condition_kind=compare_kind || remainder_kind || f2xm1_kind;
    wire c1_a_normal=operand_a[63] && operand_a[78:64]!=0 && operand_a[78:64]!=15'h7fff;
    wire c1_b_normal=operand_b[63] && operand_b[78:64]!=0 && operand_b[78:64]!=15'h7fff;
    // Only the observed ordinary destinations, plus the PC64 RNE/chop
    // nonzero masked-underflow profile. Directed/reduced-PC U, O,
    // special/malformed operands and transcendental controls stay out.
    wire c1_arithmetic_out_normal=(arithmetic_tag==0 && arithmetic_data[78:64]!=15'h7ffe) || arithmetic_tag==1;
    wire c1_arithmetic_out_tiny=arithmetic_tag==2 && arithmetic_data[78:63]==0 &&
        |arithmetic_data[62:0] && saved_precision==3 && saved_masks[4] &&
        (saved_rounding==0 || saved_rounding==3);
    wire c1_arithmetic_qualified=EXPERIMENTAL_ROUND_C1 && !memory_kind && !fpatan_tiny_kind &&
        saved_tag_a==0 && saved_tag_b==0 && c1_a_normal && c1_b_normal &&
        arithmetic_exceptions[3:0]==0 &&
        (arithmetic_exceptions[4] ? c1_arithmetic_out_tiny : c1_arithmetic_out_normal);
    wire c1_store_qualified=EXPERIMENTAL_ROUND_C1 && saved_source_tag==0 &&
        c1_a_normal && saved_store_format<3 && store_exceptions[4:0]==0;
    wire [79:0] result_raw=remainder_kind ? remainder_data : scale_kind || round_integer_kind ? scale_round_data : transfer_kind ? transfer_data : sqrt_kind ? sqrt_data : arithmetic_kind ? (special_result ? special_data : arithmetic_result) : converter_data;
    wire [79:0] result_data=fpatan_signed_normal ? {fpatan_wide ? operand_b[79] : fpatan_late_negative,result_raw[78:0]} : result_raw;
    wire tangent_ready,tangent_valid,tangent_unsupported;
    wire [79:0] tangent_x,tangent_y;
    wire tangent_canonical=(saved_tag_a==1 && operand_a[78:0]==0) ||
        (saved_tag_a==0 && operand_a[63] && operand_a[78:64]!=0 && operand_a[78:64]!=15'h7fff);
    wire fyl2x_ready,fyl2x_valid,fyl2x_unsupported;
    wire fyl2x_c1_valid,fyl2x_c1;
    wire [79:0] fyl2x_data;
    wire [1:0] fyl2x_tag;
    wire [5:0] fyl2x_exceptions;
    wire f2xm1_canonical=(saved_tag_a==1)==(operand_a[78:0]==0);
    wire logarithm_inputs_canonical=((saved_tag_a==1)==(operand_a[78:0]==0)) &&
                                     ((saved_tag_b==1)==(operand_b[78:0]==0));
    // F2XM1, FPTAN, the logarithms and the serial FPATAN share one unit.
    localparam bit FPATAN_ROTATION_PROFILE=EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION || EXPERIMENTAL_FPATAN_PC64_D14;
    localparam bit FPATAN_SERIAL=!FPATAN_ROTATION_PROFILE && (EXPERIMENTAL_FPATAN_PC64_GENERAL ||
        EXPERIMENTAL_FPATAN_PC64_VECTORING || EXPERIMENTAL_FPATAN_NO_ROTATION);
    wire [5:0] fpatan_pc64_general_gap=fpatan_exponent_gap[5:0]+{5'd0,!fpatan_fraction_at_least_one};
    wire fpatan_common_request=!control_commit && ((state==ARITH_START && fpatan_direct &&
        fpatan_tiny_admitted && !source_denormal_trap && (!special_handled || fpatan_raw_normalized)) ||
        (state==ARITH_WAIT && fpatan_pc64_general && arithmetic_valid &&
        !arithmetic_unsupported && !fpatan_residue_pending));
    wire fpatan_common_accept=state==ARITH_WAIT && !control_commit && (fpatan_direct ||
        (fpatan_pc64_general && fpatan_residue_pending && arithmetic_valid));
    wire unused_fpatan_common=&{1'b0,fpatan_pc64_general_gap,fpatan_common_request,fpatan_common_accept};
    generate if(EXPERIMENTAL_LOGARITHM || EXPERIMENTAL_F2XM1 || EXPERIMENTAL_FPTAN || FPATAN_SERIAL)begin:experimental_logarithm
        reg logarithm_one_plus;
        always @(posedge clk)begin
            if(initialize || cancel_load)logarithm_one_plus<=0;
            else if(numeric_begin)logarithm_one_plus<=logarithm_one_plus_supported;
        end
        assign fyl2x_c1_valid=EXPERIMENTAL_ROUND_C1;
        wire serial_fpatan_ready,serial_fpatan_valid,serial_fpatan_working;
        wire [79:0] serial_fpatan_data;
        if(FPATAN_SERIAL)begin:serial_fpatan
            assign fpatan_common_ready=serial_fpatan_ready;
            assign fpatan_common_valid=serial_fpatan_valid;
            assign fpatan_common_data=serial_fpatan_data;
            assign unused_fpatan_common_working=serial_fpatan_working;
        end else begin:no_serial_fpatan
            wire unused_serial_fpatan=&{1'b0,serial_fpatan_ready,serial_fpatan_valid,serial_fpatan_data,serial_fpatan_working};
        end
        palim8087_logarithm #(.ENABLE_ARCTANGENT(FPATAN_SERIAL),.ENABLE_VECTORING(EXPERIMENTAL_FPATAN_PC64_VECTORING),
            .ENABLE_EQUAL(EXPERIMENTAL_FPATAN_NO_ROTATION)) unit(
            .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
            .request_valid(!control_commit && (state==F2XM1_START ? (logarithm_kind ? logarithm_inputs_canonical : f2xm1_canonical) :
                state==TANGENT_START && tangent_canonical)),
            .request_ready(fyl2x_ready),.request_x(operand_a),.request_y(operand_b),.request_one_plus(logarithm_one_plus),
            .request_exponential(!logarithm_kind && !tangent_kind),.request_tangent(tangent_kind),
            .request_precision(saved_precision),.request_rounding(saved_rounding),
            .request_overflow_mask(saved_masks[3]),.request_underflow_mask(saved_masks[4]),
            .response_valid(fyl2x_valid),.response_ready((state==F2XM1_WAIT || state==TANGENT_WAIT) && step_enable && !control_commit),
            .response_data(fyl2x_data),.response_second(tangent_x),.response_tag(fyl2x_tag),.response_exceptions(fyl2x_exceptions),
            .response_magnitude_increased(fyl2x_c1),.response_unsupported(fyl2x_unsupported),
            .arctangent_valid(fpatan_common_request),.arctangent_ready(serial_fpatan_ready),
            .arctangent_q67({arithmetic_data[63:0],arithmetic_divide_tail}),
            .arctangent_gap(fpatan_pc64_general_gap),.arctangent_shift(!fpatan_fraction_at_least_one),
            .arctangent_vectoring(fpatan_pc64_vector_full),.arctangent_equal(fpatan_equal),
            .arctangent_raw_gap(fpatan_exponent_gap[3:0]),
            .arctangent_response_valid(serial_fpatan_valid),.arctangent_response_ready(fpatan_common_accept),
            .arctangent_data(serial_fpatan_data),.arctangent_working(serial_fpatan_working));
        assign tangent_ready=fyl2x_ready;assign tangent_valid=fyl2x_valid;
        assign tangent_unsupported=fyl2x_unsupported;assign tangent_y=fyl2x_data;
    end else begin:no_experimental_logarithm
        assign tangent_ready=0;assign tangent_valid=0;assign tangent_unsupported=0;
        assign tangent_x=0;assign tangent_y=0;
        assign fyl2x_c1_valid=0;assign fyl2x_c1=0;
        assign fyl2x_ready=0;assign fyl2x_valid=0;assign fyl2x_unsupported=0;
        assign fyl2x_data=0;assign fyl2x_tag=0;assign fyl2x_exceptions=0;
    end endgenerate
    // One rounder for the five units that round. Only a computing unit drives
    // its request, and no two compute at once (checked in simulation).
    wire [71:0] arithmetic_round_request,remainder_round_request,scale_round_round_request,
        store_round_request,sqrt_round_request;
    wire [67:0] shared_round_response;
    wire scale_round_working;
    wire [71:0] shared_round_request=({72{arithmetic_working}} & arithmetic_round_request) |
        ({72{remainder_working}} & remainder_round_request) | ({72{scale_round_working}} & scale_round_round_request) |
        ({72{store_working}} & store_round_request) | ({72{sqrt_working}} & sqrt_round_request);
    palim8087_round shared_rounder(.sign(shared_round_request[71]),.significand_grs(shared_round_request[70:4]),
        .precision_control(shared_round_request[3:2]),.rounding_control(shared_round_request[1:0]),
        .significand(shared_round_response[67:4]),.carry(shared_round_response[3]),.inexact(shared_round_response[2]),
        .magnitude_increased(shared_round_response[1]),.unsupported(shared_round_response[0]));
`ifndef SYNTHESIS
    always @(posedge clk)
        if(!initialize && step_enable && {3'd0,arithmetic_working}+{3'd0,remainder_working}+{3'd0,scale_round_working}+
            {3'd0,store_working}+{3'd0,sqrt_working}>4'd1)begin
            $display("FAIL shared rounder: two units compute at once (arith %0d rem %0d scale %0d store %0d sqrt %0d)",
                arithmetic_working,remainder_working,scale_round_working,store_working,sqrt_working);
            $fatal(1);
        end
`endif
    palim8087_remainder #(.SHARED_ROUND(1)) remainder_unit(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==REMAINDER_START && !control_commit),.request_ready(remainder_ready),
        .request_a(operand_a),.request_b(operand_b),.request_tag_a(pair_tag_a),.request_tag_b(pair_tag_b),
        .request_condition(previous_condition),.request_condition_mask(previous_condition_mask),.request_underflow_mask(saved_masks[4]),.request_denormal_mask(saved_masks[1]),
        .request_precision(saved_precision),.request_rounding(saved_rounding),
        .response_valid(remainder_valid),.response_ready(remainder_kind && metadata_accept),
        .response_data(remainder_data),.response_tag(remainder_tag),.response_exceptions(remainder_exceptions),
        .response_condition(remainder_condition),.response_condition_mask(remainder_condition_mask),
        .response_unsupported(remainder_unsupported),.response_cycles(unused_remainder_cycles),.round_request(remainder_round_request),.round_response(shared_round_response),
        .working(remainder_working));
    palim8087_scale_round #(.SHARED_ROUND(1)) scale_round_unit(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==ROUND_INTEGER_START && !control_commit),.request_ready(scale_round_ready),
        .request_scale(scale_kind),.request_a(operand_a),.request_b(operand_b),
        .request_tag_a(pair_tag_a),.request_tag_b(pair_tag_b),.request_masks(saved_masks),
        .request_precision(saved_precision),.request_rounding(saved_rounding),
        .response_valid(scale_round_valid),.response_ready((scale_kind || round_integer_kind) && metadata_accept),
        .response_data(scale_round_data),.response_tag(scale_round_tag),.response_exceptions(scale_round_exceptions),
        .response_write(scale_round_write),.response_c1(scale_round_c1),.response_unsupported(scale_round_unsupported),
        .round_request(scale_round_round_request),.round_response(shared_round_response),.working(scale_round_working));
    wire needs_pop=(arithmetic_kind || store_kind || transfer_kind || compare_kind) && pop_after && commit_payload;
    wire final_metadata=(state==METADATA && !needs_pop && !exchange_more) || (state==POP_METADATA && !(compare_kind && pop_twice));
    // No C1 publication while a store packet or serial payload is held.
    // A pop form publishes on POP_METADATA, not the preceding tag edge.
    wire rounding_c1_commit=EXPERIMENTAL_ROUND_C1 && rounding_c1_valid &&
        final_metadata && (commit_payload || scale_kind || round_integer_kind) && completion_code!=3;
    wire [2:0] first_read_slot=transfer_kind && saved_transfer==1 ? source_slot : original_top;
    wire a_nan=operand_a[78:64]==15'h7fff && operand_a[63:0]!=64'h8000000000000000;
    wire b_nan=operand_b[78:64]==15'h7fff && operand_b[63:0]!=64'h8000000000000000;
    wire [79:0] extract_significand,extract_exponent;
    wire [1:0] extract_significand_tag,extract_exponent_tag;
    wire extract_unsupported;
    palim8087_extract extract_unit(.operand(operand_a),
        .significand_data(extract_significand),.exponent_data(extract_exponent),
        .significand_tag(extract_significand_tag),.exponent_tag(extract_exponent_tag),.unsupported(extract_unsupported));
    wire [2:0] popped_top=original_top+3'd1;
    assign inspect_ready=inspection && ram_request_ready;
    assign inspect_response_valid=state==IDLE && ram_response_valid;
    assign inspect_response_data=ram_response_data;
    assign inspect_response_error=ram_response_error;
    assign response_valid=pending_response && !initialize;

    palim8087_control_decode command_decode(
        .opcode(request_opcode),.modrm(request_modrm),.operation(control_operation),
        .supported(control_supported),.memory_read(control_memory_read),
        .memory_write(control_memory_write),.stack_index(unused_stack_index));
    palim8087_load_decode load_decode(
        .opcode(request_opcode),.modrm_header(request_modrm[7:3]),.supported(load_supported),
        .format(load_format),.operand_bytes(unused_operand_bytes));
    palim8087_arithmetic_decode arithmetic_decode(
        .opcode(request_opcode),.modrm(request_modrm),.supported(arithmetic_supported),
        .operation(arithmetic_operation),.reverse_operands(arithmetic_reverse),
        .destination_indexed(arithmetic_indexed),.pop_stack(arithmetic_pop),.stack_index(arithmetic_index));
    palim8087_store_decode store_decode(
        .opcode(request_opcode),.modrm_header(request_modrm[7:3]),.supported(store_supported),
        .format(store_format),.operand_bytes(store_bytes),.pop_stack(store_pop));
    palim8087_transfer_decode transfer_decode(
        .opcode(request_opcode),.modrm(request_modrm),.supported(transfer_supported),
        .operation(transfer_operation),.stack_index(transfer_index),.push_stack(transfer_push),.pop_stack(transfer_pop),.constant_data(transfer_constant_data));
    palim8087_compare_decode compare_decode(
        .opcode(request_opcode),.modrm(request_modrm),.supported(compare_supported),
        .examine(compare_examine),.test_zero(compare_test),.pop_count(compare_pops),.stack_index(compare_index));
    palim8087_memory_decode memory_decode(
        .opcode(request_opcode),.modrm_header(request_modrm[7:3]),.supported(memory_supported),.compare_operation(memory_compare),
        .pop_stack(memory_pop),.reverse_operands(memory_reverse),.operation(memory_operation),
        .format(memory_format),.operand_bytes(unused_memory_bytes));
    palim8087_compare #(.ENABLE_F2XM1_PROMOTION(EXPERIMENTAL_F2XM1)) compare_unit(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==COMPARE_START && !control_commit && !source_denormal_trap),.request_ready(compare_ready),
        .request_a(operand_a),.request_b(operand_b),.request_tag_a(compare_tag_a),.request_tag_b(compare_tag_b),
        .request_examine(saved_examine),.request_affine(saved_affine),.request_invalid_mask(saved_masks[0]),
        .request_denormal_mask(saved_masks[1]),.response_valid(compare_valid),.response_ready(compare_kind && metadata_accept),
        .response_condition(compare_condition),.response_condition_mask(compare_condition_mask),
        .response_exceptions(compare_exceptions),.response_unsupported(compare_unsupported),
        .response_cycles(unused_compare_cycles),.working(unused_compare_working));
    palim8087_store_convert #(.EXPERIMENTAL_FBSTP_FRACTIONAL(EXPERIMENTAL_FBSTP_FRACTIONAL),.SHARED_ROUND(1)) store_convert(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==STORE_START && !control_commit),.request_ready(store_ready),
        .request_format(saved_store_format),.request_data(operand_a),.request_tag(saved_source_tag),
        .request_rounding(saved_rounding),.response_valid(store_valid),
        .request_overflow_mask(saved_masks[3]),
        .request_underflow_mask(saved_masks[4]),
        .request_invalid_mask(saved_masks[0]),
        .response_ready(store_kind && metadata_accept),.response_data(store_data),
        .response_exceptions(store_exceptions),.response_unsupported(store_unsupported),
        .response_magnitude_increased(store_increased),.response_cycles(unused_store_cycles),
        .round_request(store_round_request),.round_response(shared_round_response),
        .working(store_working));
    palim8087_sqrt #(.SHARED_ROUND(1)) sqrt_unit(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==SQRT_START && !control_commit),.request_ready(sqrt_ready),
        .request_data(operand_a),.request_precision(saved_precision),.request_rounding(saved_rounding),
        .request_affine(saved_affine),.request_denormal_mask(saved_masks[1]),.response_valid(sqrt_valid),
        .response_ready(sqrt_kind && metadata_accept),.response_data(sqrt_data),.response_tag(sqrt_tag),
        .response_exceptions(sqrt_exceptions),.response_unsupported(sqrt_unsupported),
        .response_magnitude_increased(unused_sqrt_increased),.response_cycles(unused_sqrt_cycles),
        .round_request(sqrt_round_request),.round_response(shared_round_response),.working(sqrt_working));
    palim8087_arithmetic #(.EXPERIMENTAL_DIVIDE_U_C1(EXPERIMENTAL_FPATAN_SIGNED),.SHARED_ROUND(1)) arithmetic(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid(state==ARITH_START && !control_commit && (!special_handled || fpatan_raw_normalized) && !source_denormal_trap && !fpatan_direct
                       && (!fpatan_tiny_kind || fpatan_tiny_admitted)),.request_ready(arithmetic_ready),
        .request_operation(saved_operation),.request_fpatan_raw_divide(fpatan_raw_normalized),
        .request_a(reverse_after ? arithmetic_operand_b : arithmetic_operand_a),
        .request_b(reverse_after ? arithmetic_operand_a : arithmetic_operand_b),
        .request_precision(fpatan_wide ? 2'd3 : saved_precision),
        .request_range_masks(saved_masks[4:3]),.request_keep_precision(fpatan_tiny_kind),
        .request_rounding(fpatan_pc64_gap33 || fpatan_pc64_table || fpatan_pc64_gap31 || fpatan_pc64_general ? 2'd3 :
            fpatan_wide ? 2'd0 : fpatan_effective_rounding),
        .response_valid(arithmetic_valid),
        .response_ready(arithmetic_kind && metadata_accept),.response_data(arithmetic_data),
        .response_tag(arithmetic_tag),.response_exceptions(arithmetic_exceptions),
        .response_even_underflow_midpoint(arithmetic_even_underflow_midpoint),
        .response_underflow_precarry(arithmetic_underflow_precarry),
        .response_unsupported(arithmetic_unsupported),.response_magnitude_increased(arithmetic_increased),
        .response_grs(arithmetic_grs),.response_divide_tail(arithmetic_divide_tail),
        .response_cycles(unused_arithmetic_cycles),
        .round_request(arithmetic_round_request),.round_response(shared_round_response),.working(arithmetic_working));
    generate if(FPATAN_ROTATION_PROFILE)begin:pc64_general
        palim8087_fpatan_pc64_general #(.ENABLE_ROTATION(EXPERIMENTAL_FPATAN_PC64_FIRST_ROTATION || EXPERIMENTAL_FPATAN_PC64_D14),
            .ENABLE_D14(EXPERIMENTAL_FPATAN_PC64_D14),.ENABLE_VECTORING(EXPERIMENTAL_FPATAN_PC64_VECTORING),
            .ENABLE_EQUAL(EXPERIMENTAL_FPATAN_NO_ROTATION)) producer(
            .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
            .request_valid(fpatan_common_request),
            .request_ready(fpatan_common_ready),
            .request_q67({arithmetic_data[63:0],arithmetic_divide_tail}),
            .request_gap(fpatan_pc64_general_gap),.request_shift(!fpatan_fraction_at_least_one),
            .request_rotation(fpatan_pc64_vectoring),.request_gap14(fpatan_pc64_d14),
            .request_vectoring(fpatan_pc64_vector_full),.request_equal(fpatan_equal),
            .request_raw_gap(fpatan_exponent_gap[3:0]),.request_a(operand_a[63:0]),.request_b(operand_b[63:0]),
            .response_valid(fpatan_common_valid),
            .response_ready(fpatan_common_accept),
            .response_data(fpatan_common_data),.working(unused_fpatan_common_working));
    end else if(!FPATAN_SERIAL)begin:pc64_general_disabled
        assign fpatan_common_ready=0;
        assign fpatan_common_valid=0;
        assign fpatan_common_data=80'd0;
        assign unused_fpatan_common_working=0;
    end endgenerate
    palim8087_arithmetic_special special_policy(
        .operand_a(reverse_after ? arithmetic_operand_b : arithmetic_operand_a),.operand_b(reverse_after ? arithmetic_operand_a : arithmetic_operand_b),
        .operation(saved_operation),.affine_infinity(saved_affine),.denormal_mask(saved_masks[1]),
        .handled(special_handled),.result_data(special_value),.result_tag(special_tag),.exceptions(special_exceptions));
    palim8087_load_convert convert(
        .clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),
        .request_valid((load_begin && !overflow) || (memory_begin && top_tag!=3)),.request_ready(converter_request_ready),
        .request_format(memory_begin ? memory_format : load_format),.request_data(request_data),
        .response_valid(converter_valid),.response_ready(converter_release),
        .response_data(converter_data),.response_tag(converter_tag),
        .response_exceptions(converter_exceptions),.response_unsupported(converter_unsupported),
        .response_cycles(unused_converter_cycles),.working(unused_converter_working));
    palim8087_context_decode context_decode(
        .opcode(request_opcode),.modrm_header(request_modrm[7:3]),.supported(context_supported),
        .load_context(context_load),.full_context(context_decode_full),.operand_bytes(unused_context_bytes));
    palim8087_pointer_state pointers(
        .clk(clk),.power_initialize(pointer_power_initialize),.step_enable(step_enable),
        .restore_valid(restored_pointer_valid),.restore_instruction_address(restored_instruction_address),
        .restore_operand_address(restored_operand_address),.restore_opcode(restored_instruction_opcode),
        // S-97 NEU-only policy. Stack-control 8..11 are classified from the
        // S-96 stack-NEU description; per-instruction silicon probes pending.
        .track_valid(numeric_begin || (control_commit && control_operation>=8)),
        .track_metadata_valid(request_pointer_valid),.track_memory(request_modrm[7:6]!=2'b11),
        .track_instruction_address(request_instruction_address),.track_operand_address(request_operand_address),
        .track_opcode({request_opcode[2:0],request_modrm}),.instruction_address(instruction_address),
        .operand_address(operand_address),.instruction_opcode(instruction_opcode),.defined_mask(pointer_defined_mask));
    palim8087_context_slice #(.CONTEXT_BYTE_MEMORY(CONTEXT_BYTE_MEMORY),.PREPARE_WRITES(PREPARE_WRITES)) control(
        .context_next_write_valid(context_next_write_valid),.context_next_write_data(context_next_write_data),
        .context_after_next_write_valid(context_after_next_write_valid),.context_after_next_write_data(context_after_next_write_data),
        .command_ready(control_command_ready),
        .context_request_valid(request_valid && front_enabled && context_supported && context_idle),
        .context_request_ready(context_request_ready),.context_request_load(context_load),.context_request_full(context_decode_full),
        .context_instruction_address(instruction_address),.context_operand_address(operand_address),.context_instruction_opcode(instruction_opcode),
        .context_memory_base(request_operand_address),
        .context_byte_valid(context_byte_valid),.context_byte_ready(context_byte_ready),.context_byte_write(context_byte_write),
        .context_byte_address(context_byte_address),.context_byte_write_data(context_byte_write_data),
        .context_byte_read_data(context_byte_read_data),.context_byte_error(context_byte_error),
        .context_condition_mask(4'hf),.context_memory_write_valid(context_memory_write_valid),
        .context_memory_write_ready(context_memory_write_ready),.context_memory_write_data(context_memory_write_data),
        .context_memory_word_index(context_memory_word_index),.context_memory_read_valid(context_memory_read_valid),
        .context_memory_read_ready(context_memory_read_ready),.context_memory_read_data(context_memory_read_data),
        .context_response_valid(context_response_valid),.context_response_ready(state==CONTEXT_WAIT && step_enable && !control_commit),
        .context_response_error(context_response_error),.context_response_rejected(context_response_rejected),
        .context_working(unused_context_working),.context_save_committed(unused_context_save_committed),
        .context_full(unused_context_full),.context_faulted(context_faulted),
        .restored_pointer_valid(restored_pointer_valid),.restored_instruction_address(restored_instruction_address),
        .restored_operand_address(restored_operand_address),.restored_instruction_opcode(restored_instruction_opcode),
        .clk(clk),.initialize(initialize),.step_enable(step_enable),
        .command_commit(control_commit || post_command),
        .opcode(post_command ? (saved_context_full ? 8'hdb : 8'hd9) : request_opcode),
        .modrm(post_command ? (saved_context_full ? 8'he3 : 8'h28) : request_modrm),
        .operand_word(post_command ? (control_word | 16'h003f) : request_data[15:0]),.cpu_waiting(cpu_waiting),
        .command_supported(unused_control_supported),.memory_read(unused_control_memory_read),
        .memory_write(unused_control_memory_write),
        .store_word(store_word),.store_defined_mask(store_defined_mask),
        .payload_valid(writing || reading || (inspection && inspect_valid)),.payload_ready(ram_request_ready),
        .payload_write(writing),.payload_slot(writing ? destination : reading ? (read_second ? source_slot : first_read_slot) : inspect_slot),
        .payload_limb(writing || reading ? limb : inspect_limb),
        .payload_data(indefinite_result ? indefinite_word : result_data[16*limb +: 16]),
        .payload_response_valid(ram_response_valid),
        .payload_response_ready(((state==WRITE_RESPONSE || state==READ_RESPONSE) && step_enable && !control_commit) ||
                                (state==IDLE && inspect_response_ready)),
        .payload_response_data(ram_response_data),.payload_response_error(ram_response_error),
        .neu_valid(numeric_begin || state==METADATA || state==POP_METADATA),.neu_ready(neu_ready),
        .neu_tag_write((state==METADATA && commit_payload && !store_kind && !compare_kind) || state==POP_METADATA),
        .neu_top_write((state==METADATA && commit_payload &&
                       (transfer_kind ? push_after : (!arithmetic_kind && !store_kind && !sqrt_kind && !round_integer_kind && !compare_kind && !scale_kind && !remainder_kind))) || state==POP_METADATA),
        .neu_tag_index(state==POP_METADATA ? original_top : destination),
        .neu_top_next(state==POP_METADATA ? popped_top : destination),
        .neu_tag_data(state==POP_METADATA ? 2'b11 : completion_tag),
        .neu_exception_set(logarithm_kind || fpatan_tiny_kind
            ? (state==POP_METADATA ? completion_exceptions : 6'd0)
            : (state==METADATA && !(tangent_kind && exchange_more) ? completion_exceptions : 6'd0)),
        .neu_busy_set(numeric_begin),.neu_busy_clear(final_metadata),
        .neu_condition_write_mask(rounding_c1_commit ? 4'b0010 : state==METADATA && condition_kind ?
            (remainder_kind && completion_condition_mask!=0 && !completion_exceptions[0] && !remainder_trap ? 4'hf : completion_condition_mask) : 4'd0),
        .neu_condition_invalidate_mask(state==METADATA ?
            (compare_kind ? (saved_examine && completion_condition_mask!=0 ? ~completion_condition_mask : 4'd0) :
             remainder_kind ? (remainder_trap || completion_condition_mask==0 ? 4'd0 : ~completion_condition_mask) : 4'hf) : 4'd0),
        .neu_condition_unknown_mask(rounding_c1_commit ? 4'b0010 :
            state==METADATA && remainder_kind && !remainder_trap && completion_condition_mask!=0 ? ~completion_condition_mask : 4'd0),
        .neu_condition_data(rounding_c1_commit ? {2'd0,rounding_c1,1'b0} : completion_condition),.stack_top(stack_top),.tag_word(tag_word),
        .control_word(control_word),.status_word(status_word),.status_defined_mask(status_defined_mask),
        .busy(busy),.interrupt_pin(interrupt_pin),.interrupt_pending(interrupt_pending),.execution_active(unused_execution_active));

    always @(posedge clk) begin
        if(initialize) begin
            state<=IDLE;pending_response<=0;elapsed<=0;elapsed_saturated<=0;
            commit_payload<=0;indefinite_result<=0;
            arithmetic_kind<=0;pop_after<=0;
            store_kind<=0;store_acknowledged<=0;completion_reported<=0;
            sqrt_kind<=0;
            transfer_kind<=0;exchange_more<=0;push_after<=0;
            round_integer_kind<=0;
            scale_kind<=0;
            remainder_kind<=0;
            tangent_kind<=0;
            f2xm1_kind<=0;logarithm_kind<=0;fpatan_tiny_kind<=0;fpatan_residue_pending<=0;fpatan_pc64_scan_index<=0;fpatan_pc64_scan_count<=0;
            context_kind<=0;saved_context_full<=0;saved_context_load<=0;
            compare_kind<=0;pop_twice<=0;
            memory_kind<=0;operand_denormal<=0;rounding_c1_valid<=0;rounding_c1<=0;
        end else begin
            if(numeric_begin)context_kind<=0;
            if(numeric_begin)round_integer_kind<=round_integer_begin;
            if(numeric_begin)scale_kind<=scale_begin;
            if(numeric_begin)remainder_kind<=remainder_begin;
            if(numeric_begin)tangent_kind<=tangent_numeric_begin;
            if(numeric_begin)begin
                f2xm1_kind<=f2xm1_begin;logarithm_kind<=logarithm_begin;
                fpatan_tiny_kind<=fpatan_tiny_begin;fpatan_residue_pending<=0;fpatan_pc64_scan_index<=0;fpatan_pc64_scan_count<=0;
            end
            if(remainder_begin)begin
                previous_condition<={status_word[14],status_word[10:8]};
                previous_condition_mask<={status_defined_mask[14],status_defined_mask[10:8]};
            end
            if(numeric_begin)begin
                compare_kind<=compare_begin || (memory_begin && memory_compare);
                memory_kind<=memory_begin;operand_denormal<=0;completion_condition<=0;completion_condition_mask<=0;
                rounding_c1_valid<=0;rounding_c1<=0;
                if(!compare_begin)pop_twice<=0;
            end
            if(pending_response && response_ready)begin
                pending_response<=0;
                if(response_memory_write)store_acknowledged<=1;
            end
            if(control_commit || outside_subset) begin
                pending_response<=1;
                response_numeric<=0;
                response_code<=outside_subset ? 2'd1 : 2'd0;
                response_word<=control_commit && (control_memory_read || control_memory_write) ? store_word : 16'd0;
                response_defined_mask<=control_commit && control_memory_write ? store_defined_mask : 16'd0;
                response_exceptions<=0;response_cycles<=0;response_cycles_saturated<=0;
                response_memory_write<=0;response_memory_data<=0;response_memory_bytes<=0;
            end else if(state==STORE_REPORT && step_enable && slot_available)begin
                pending_response<=1;state<=STORE_DRAIN;completion_reported<=!STORE_COMMIT_RESPONSE;
                response_numeric<=1;response_code<=completion_code;response_exceptions<=completion_exceptions;
                response_word<=0;response_defined_mask<=0;response_cycles<=elapsed;response_cycles_saturated<=elapsed_saturated;
                response_memory_write<=1;response_memory_data<=store_data;response_memory_bytes<=saved_store_bytes;
            end else if(state==REPORT && step_enable && slot_available) begin
                pending_response<=1;state<=IDLE;
                response_numeric<=!context_kind;
                response_code<=completion_code;response_exceptions<=completion_exceptions;
                response_word<=0;response_defined_mask<=0;
                response_cycles<=completion_cycles;response_cycles_saturated<=completion_saturated;
                response_memory_write<=0;response_memory_data<=0;response_memory_bytes<=0;
            end
            if(cancel_load) begin
                state<=IDLE;elapsed<=0;elapsed_saturated<=0;commit_payload<=0;tangent_kind<=0;f2xm1_kind<=0;logarithm_kind<=0;fpatan_tiny_kind<=0;fpatan_residue_pending<=0;fpatan_pc64_scan_index<=0;fpatan_pc64_scan_count<=0;
                rounding_c1_valid<=0;
            end else if(step_enable) begin
                if(state!=IDLE && state!=REPORT && state!=STORE_REPORT && state!=STORE_DRAIN) begin elapsed<=elapsed_next;elapsed_saturated<=saturated_next;end
                if(!control_commit) begin
                    case(state)
                        IDLE: if(context_begin) begin
                            context_kind<=1;saved_context_full<=context_decode_full;saved_context_load<=context_load;
                            elapsed<=0;elapsed_saturated<=0;completion_exceptions<=0;completion_code<=0;
                            state<=CONTEXT_WAIT;
                        end else if(load_begin) begin
                            arithmetic_kind<=0;pop_after<=0;store_kind<=0;completion_reported<=0;sqrt_kind<=0;transfer_kind<=0;exchange_more<=0;
                            elapsed<=0;elapsed_saturated<=0;destination<=proposed_top;limb<=0;
                            completion_code<=0;completion_exceptions<=0;completion_tag<=0;
                            indefinite_result<=overflow;commit_payload<=1;
                            if(overflow) begin
                                completion_exceptions<=1;completion_tag<=2;
                                if(control_word[0]) state<=WRITE_REQUEST;
                                else begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            end else if(converter_request_ready) state<=CONVERT;
                            else begin completion_code<=3;commit_payload<=0;state<=METADATA;end
                        end else if(arithmetic_begin || fpatan_tiny_begin) begin
                            store_kind<=0;completion_reported<=0;sqrt_kind<=0;transfer_kind<=0;exchange_more<=0;
                            arithmetic_kind<=1;special_result<=0;pop_after<=arithmetic_pop || fpatan_tiny_begin;original_top<=stack_top;
                            source_slot<=fpatan_tiny_begin ? scale_slot : indexed_slot;
                            saved_tag_a<=top_tag;saved_tag_b<=tag_word[2*(fpatan_tiny_begin ? scale_slot : indexed_slot)+:2];
                            destination<=fpatan_tiny_begin ? scale_slot : arithmetic_indexed ? indexed_slot : stack_top;
                            saved_operation<=fpatan_tiny_begin ? 2'd3 : arithmetic_operation;
                            reverse_after<=fpatan_tiny_begin || arithmetic_reverse;
                            saved_precision<=control_word[9:8];saved_rounding<=control_word[11:10];saved_masks<=control_word[5:0];
                            saved_affine<=control_word[12];
                            elapsed<=0;elapsed_saturated<=0;limb<=0;read_second<=0;
                            completion_code<=0;completion_exceptions<=0;completion_tag<=0;commit_payload<=1;
                            indefinite_result<=arithmetic_begin && empty_operand;
                            if(arithmetic_begin && empty_operand) begin
                                completion_exceptions<=1;completion_tag<=2;
                                if(control_word[0])state<=WRITE_REQUEST;
                                else begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            end else state<=READ_REQUEST;
                        end else if(store_begin)begin
                            sqrt_kind<=0;transfer_kind<=0;exchange_more<=0;
                            store_kind<=1;arithmetic_kind<=0;pop_after<=store_pop;completion_reported<=0;store_acknowledged<=0;
                            saved_store_format<=store_format;saved_store_bytes<=store_bytes;
                            saved_source_tag<=tag_word[2*stack_top +: 2];saved_rounding<=control_word[11:10];saved_masks<=control_word[5:0];
                            original_top<=stack_top;destination<=stack_top;
                            elapsed<=0;elapsed_saturated<=0;limb<=0;read_second<=0;
                            completion_code<=0;completion_exceptions<=0;commit_payload<=1;indefinite_result<=0;
                            if(tag_word[2*stack_top +: 2]==3)begin operand_a<=0;state<=STORE_START;end
                            else state<=READ_REQUEST;
                        end else if(scale_begin || remainder_begin)begin
                            saved_precision<=control_word[9:8];saved_rounding<=control_word[11:10];
                            transfer_kind<=0;exchange_more<=0;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;pop_after<=0;
                            original_top<=stack_top;destination<=stack_top;source_slot<=scale_slot;limb<=0;read_second<=0;
                            saved_masks<=control_word[5:0];elapsed<=0;elapsed_saturated<=0;completion_reported<=0;
                            pair_tag_a<=top_tag;pair_tag_b<=tag_word[2*scale_slot +: 2];
                            completion_code<=0;completion_exceptions<=0;commit_payload<=1;indefinite_result<=0;
                            // FSCALE reads both registers whatever their tags: the unit applies the chip's order.
                            if(!scale_begin && (top_tag==3 || tag_word[2*scale_slot +: 2]==3))begin
                                // A special ST(0) is read when D is unmasked: a denormal
                                // traps before the empty ST(1) on the chip.
                                if(top_tag==2 && !control_word[1])state<=READ_REQUEST;
                                else begin operand_a<=0;operand_b<=0;state<=REMAINDER_START;end
                            end else state<=READ_REQUEST;
                        end else if(sqrt_begin || round_integer_begin)begin
                            transfer_kind<=0;exchange_more<=0;
                            sqrt_kind<=sqrt_begin;store_kind<=0;arithmetic_kind<=0;pop_after<=0;completion_reported<=0;
                            saved_tag_a<=top_tag;pair_tag_a<=top_tag;
                            saved_precision<=control_word[9:8];saved_rounding<=control_word[11:10];saved_masks<=control_word[5:0];saved_affine<=control_word[12];
                            original_top<=stack_top;destination<=stack_top;limb<=0;read_second<=0;
                            elapsed<=0;elapsed_saturated<=0;completion_code<=0;completion_exceptions<=0;completion_tag<=0;commit_payload<=1;
                            indefinite_result<=tag_word[2*stack_top +: 2]==3;
                            if(tag_word[2*stack_top +: 2]==3)begin
                                completion_exceptions<=1;completion_tag<=2;
                                if(control_word[0])state<=WRITE_REQUEST;
                                else begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            end else state<=READ_REQUEST;
                        end else if(f2xm1_begin || logarithm_begin)begin
                            transfer_kind<=1;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;
                            original_top<=stack_top;
                            source_slot<=logarithm_begin ? scale_slot : stack_top;
                            destination<=logarithm_begin ? scale_slot : stack_top;
                            push_after<=0;pop_after<=logarithm_begin;exchange_more<=0;saved_transfer<=0;
                            saved_tag_a<=top_tag;saved_tag_b<=logarithm_y_tag;saved_masks<=control_word[5:0];limb<=0;read_second<=0;
                            saved_precision<=control_word[9:8];saved_rounding<=control_word[11:10];
                            completion_reported<=0;completion_exceptions<=0;completion_code<=0;
                            commit_payload<=1;indefinite_result<=0;elapsed<=0;elapsed_saturated<=0;
                            state<=READ_REQUEST;
                        end else if(tangent_numeric_begin)begin
                            transfer_kind<=1;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;
                            original_top<=stack_top;source_slot<=stack_top;destination<=stack_top;
                            push_after<=0;pop_after<=0;exchange_more<=0;saved_transfer<=0;
                            saved_tag_a<=top_tag;saved_masks<=control_word[5:0];limb<=0;read_second<=0;
                            completion_reported<=0;completion_exceptions<=0;completion_code<=0;
                            commit_payload<=1;indefinite_result<=0;elapsed<=0;elapsed_saturated<=0;
                            state<=READ_REQUEST;
                        end else if(tangent_stack_begin)begin
                            transfer_kind<=1;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;
                            original_top<=stack_top;source_slot<=stack_top;destination<=proposed_top;
                            push_after<=1;pop_after<=0;exchange_more<=0;saved_transfer<=0;
                            saved_masks<=control_word[5:0];limb<=0;read_second<=0;
                            completion_reported<=0;completion_tag<=2;completion_exceptions<=1;
                            completion_code<=control_word[0] ? 2'd0 : 2'd2;
                            commit_payload<=control_word[0];indefinite_result<=1;
                            elapsed<=0;elapsed_saturated<=0;
                            state<=control_word[0] ? WRITE_REQUEST : METADATA;
                        end else if(transfer_begin)begin
                            transfer_kind<=1;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;
                            push_after<=transfer_push;pop_after<=transfer_pop;saved_transfer<=transfer_operation;
                            original_top<=stack_top;source_slot<=transfer_slot;
                            destination<=transfer_push ? proposed_top :
                                (transfer_operation==2 || transfer_operation==3 || transfer_operation==4 || transfer_operation==9) ? transfer_slot : stack_top;
                            saved_masks<=control_word[5:0];limb<=0;read_second<=0;
                            completion_reported<=0;completion_code<=0;completion_exceptions<=0;commit_payload<=1;
                            elapsed<=0;elapsed_saturated<=0;exchange_more<=transfer_operation==4;
                            source_b_empty<=indexed_tag==3;
                            source_a_empty<=transfer_source_tag==3;
                            saved_tag_a<=transfer_source_tag==3 ? 2'd2 : transfer_source_tag;
                            saved_tag_b<=indexed_tag==3 ? 2'd2 : indexed_tag;
                            completion_tag<=transfer_source_tag;
                            operand_a<=80'hffffc000000000000000;operand_b<=80'hffffc000000000000000;
                            indefinite_result<=0;
                            if(transfer_empty)begin
                                completion_exceptions<=1;
                                if(!control_word[0])begin
                                    completion_code<=2;commit_payload<=0;exchange_more<=0;state<=METADATA;
                                end else if(transfer_operation==10)begin
                                    // FXTRACT and FPTAN share the original masked
                                    // overflow exit: one pushed indefinite, old
                                    // ST(0) retained. No second result is written.
                                    if(overflow)begin indefinite_result<=1;completion_tag<=2;state<=WRITE_REQUEST;end
                                    else begin completion_code<=1;completion_exceptions<=0;commit_payload<=0;state<=METADATA;end
                                end else if(transfer_operation!=4)begin
                                    indefinite_result<=1;completion_tag<=2;state<=WRITE_REQUEST;
                                end else if(top_tag!=3)state<=READ_REQUEST;
                                else if(indexed_tag!=3)begin read_second<=1;state<=READ_REQUEST;end
                                else state<=TRANSFER_EXECUTE;
                            end else if(transfer_operation==9)begin
                                completion_tag<=3;state<=METADATA;
                            end else if(transfer_constant)begin
                                transfer_data<=transfer_constant_data;
                                completion_tag<=transfer_operation==7 ? 2'd1 : 2'd0;state<=WRITE_REQUEST;
                            end else state<=READ_REQUEST;
                        end else if(compare_begin)begin
                            transfer_kind<=0;exchange_more<=0;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=0;
                            saved_examine<=compare_examine;saved_test<=compare_test;pop_after<=compare_pops!=0;pop_twice<=compare_pops==2;
                            saved_masks<=control_word[5:0];saved_affine<=control_word[12];
                            original_top<=stack_top;source_slot<=compare_slot;destination<=stack_top;limb<=0;read_second<=0;
                            compare_tag_a<=top_tag;compare_tag_b<=compare_examine || compare_test ? 2'd1 : tag_word[2*compare_slot +: 2];
                            operand_a<=0;operand_b<=0;indefinite_result<=0;commit_payload<=1;completion_reported<=0;
                            completion_code<=0;completion_exceptions<=0;elapsed<=0;elapsed_saturated<=0;
                            if(top_tag==3 || (!compare_examine && !compare_test && tag_word[2*compare_slot +: 2]==3))state<=COMPARE_START;
                            else state<=READ_REQUEST;
                        end else if(memory_begin)begin
                            special_result<=0;
                            transfer_kind<=0;exchange_more<=0;sqrt_kind<=0;store_kind<=0;arithmetic_kind<=!memory_compare;
                            saved_examine<=0;saved_test<=0;pop_after<=memory_compare && memory_pop;
                            saved_operation<=memory_operation;reverse_after<=memory_reverse;
                            saved_precision<=control_word[9:8];saved_rounding<=control_word[11:10];saved_masks<=control_word[5:0];saved_affine<=control_word[12];
                            original_top<=stack_top;destination<=stack_top;limb<=0;read_second<=0;
                            compare_tag_a<=top_tag;compare_tag_b<=1;operand_a<=0;operand_b<=0;
                            indefinite_result<=0;commit_payload<=1;completion_reported<=0;
                            completion_code<=0;completion_exceptions<=0;elapsed<=0;elapsed_saturated<=0;
                            if(top_tag==3)begin
                                if(memory_compare)state<=COMPARE_START;
                                else begin
                                    completion_exceptions<=1;completion_tag<=2;indefinite_result<=1;
                                    if(control_word[0])state<=WRITE_REQUEST;
                                    else begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                                end
                            end else if(converter_request_ready)state<=MEMORY_CONVERT;
                            else begin completion_code<=3;commit_payload<=0;state<=METADATA;end
                        end
                        CONVERT:begin
                            if(converter_valid) begin
                                completion_exceptions<=converter_exceptions;completion_tag<=converter_tag;
                                if(converter_unsupported) begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                                else if(converter_failure) begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                                else state<=WRITE_REQUEST;
                            end
                        end
                        MEMORY_CONVERT: if(converter_valid)begin
                            if(converter_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else begin
                                operand_b<=converter_data;operand_denormal<=converter_exceptions[1];compare_tag_b<=converter_tag;state<=READ_REQUEST;
                            end
                        end
                        READ_REQUEST: if(ram_request_ready)state<=READ_RESPONSE;
                        READ_RESPONSE: if(ram_response_valid)begin
                            if(ram_response_error)begin completion_code<=3;commit_payload<=0;state<=METADATA;end
                            else begin
                                if(read_second)operand_b[16*limb +: 16]<=ram_response_data;
                                else operand_a[16*limb +: 16]<=ram_response_data;
                                if(limb==4)begin
                                    limb<=0;
                                    if(logarithm_kind && !read_second)begin read_second<=1;state<=READ_REQUEST;end
                                    else if(f2xm1_kind || logarithm_kind)state<=F2XM1_START;
                                    else if(tangent_kind)state<=TANGENT_START;
                                    else if(store_kind)state<=STORE_START;
                                    else if(sqrt_kind)state<=SQRT_START;
                                    else if(round_integer_kind)state<=ROUND_INTEGER_START;
                                    else if(scale_kind || remainder_kind)begin
                                        if(!read_second)begin read_second<=1;state<=READ_REQUEST;end
                                        else begin state<=remainder_kind ? REMAINDER_START : ROUND_INTEGER_START;end
                                    end
                                    else if(memory_kind)state<=compare_kind ? COMPARE_START : ARITH_START;
                                    else if(compare_kind)begin
                                        if(!read_second && !saved_examine && !saved_test)begin read_second<=1;state<=READ_REQUEST;end
                                        else state<=COMPARE_START;
                                    end
                                    else if(transfer_kind)begin
                                        if(saved_transfer==4 && !read_second && !source_b_empty)begin read_second<=1;state<=READ_REQUEST;end
                                        else state<=TRANSFER_EXECUTE;
                                    end
                                    else if(read_second)state<=ARITH_START;
                                    else begin read_second<=1;state<=READ_REQUEST;end
                                end else begin limb<=limb+3'd1;state<=READ_REQUEST;end
                            end
                        end
                        ARITH_START: if(fpatan_raw_equal_unnormal)begin
                            // Equal nonzero raw fractions are the measured
                            // pi/4 endpoint even without a normalized J bit.
                            special_result<=1;special_data<=80'h3ffec90fdaa22168c235;
                            completion_tag<=0;completion_exceptions<=6'd32;
                            completion_code<=saved_masks[5] ? 2'd0 : 2'd2;
                            if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                            state<=WRITE_REQUEST;
                        end else if(fpatan_zero_y)begin
                            // Pure endpoint producer, no divider request. Use the
                            // normal five writes, then commit flags/C1/tag and POP.
                            special_result<=1;special_data<=fpatan_zero_word;
                            completion_tag<=fpatan_zero_exponent==15'd0 ? 2'd1 : 2'd0;
                            completion_exceptions<=6'd32;
                            completion_code<=saved_masks[5] ? 2'd0 : 2'd2;
                            if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                            state<=WRITE_REQUEST;
                        end else if(fpatan_tiny_kind && !fpatan_tiny_admitted)begin
                            completion_code<=1;commit_payload<=0;state<=METADATA;
                        end else if(source_denormal_trap)begin
                            completion_code<=2;completion_exceptions<=2;commit_payload<=0;state<=METADATA;
                        end else if(memory_kind && operand_denormal && special_handled && special_exceptions==6'd4)begin
                            // This newly reachable D/Z combination has no selected
                            // original flag-accumulation rule. Preserve the previous
                            // out-of-coverage response rather than invent flags.
                            completion_code<=1;completion_exceptions<=0;commit_payload<=0;state<=METADATA;
                        end else if(special_handled && !fpatan_raw_normalized)begin
                            special_result<=1;special_data<=special_value;completion_tag<=special_tag;completion_exceptions<=special_completed_exceptions;
                            if(|(special_completed_exceptions & ~saved_masks))begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            else state<=WRITE_REQUEST;
                        end else if(fpatan_direct)begin
                            if(fpatan_common_ready)state<=ARITH_WAIT;
                        end else if(arithmetic_ready)state<=ARITH_WAIT;
                        STORE_START: if(store_ready)state<=STORE_WAIT;
                        REMAINDER_START: if(remainder_ready)state<=REMAINDER_WAIT;
                        REMAINDER_WAIT: if(remainder_valid)begin
                            completion_tag<=remainder_tag;completion_exceptions<=remainder_exceptions;
                            completion_condition<=remainder_condition;completion_condition_mask<=remainder_condition_mask;
                            // Measured on an Intel D8087-2: a masked I clears C0-C3; an
                            // unmasked I or D clears C1 and C2 and keeps C0 and C3.
                            if(remainder_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else if(|(remainder_exceptions[1:0] & ~saved_masks[1:0]))begin
                                completion_code<=2;commit_payload<=0;completion_condition<=0;completion_condition_mask<=4'b0110;state<=METADATA;
                            end else begin
                                if(remainder_exceptions[0])begin completion_condition<=0;completion_condition_mask<=4'b1111;end completion_code<=|(remainder_exceptions & ~saved_masks) ? 2'd2 : 2'd0;state<=WRITE_REQUEST;end
                        end
                        TRANSFER_EXECUTE:begin
                            completion_tag<=saved_tag_a;transfer_data<=operand_a;
                            if(saved_transfer==10)begin
                                if(extract_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                                else begin
                                    transfer_data<=extract_significand;completion_tag<=extract_significand_tag;
                                    operand_b<=extract_exponent;saved_tag_b<=extract_exponent_tag;exchange_more<=1;state<=WRITE_REQUEST;
                                end
                            end else if((saved_transfer==4 && ((a_nan && !source_a_empty) || (b_nan && !source_b_empty))) ||
                               ((saved_transfer==5 || saved_transfer==6) && a_nan))begin
                                // Sign/exchange NAN side effects need original
                                // evidence; do not certify a later-x87 rule.
                                completion_code<=1;completion_exceptions<=0;commit_payload<=0;exchange_more<=0;state<=METADATA;
                            end else if(saved_transfer==1 && a_nan && !saved_masks[0])begin
                                completion_code<=2;completion_exceptions<=1;commit_payload<=0;state<=METADATA;
                            end else begin
                                if(saved_transfer==1 && a_nan)completion_exceptions<=1;
                                if(saved_transfer==5)transfer_data<={~operand_a[79],operand_a[78:0]};
                                if(saved_transfer==6)transfer_data<={1'b0,operand_a[78:0]};
                                state<=WRITE_REQUEST;
                            end
                        end
                        F2XM1_START:if(!(logarithm_kind ? logarithm_inputs_canonical : f2xm1_canonical))begin
                            completion_code<=1;commit_payload<=0;state<=METADATA;
                        end else if(fyl2x_ready)state<=F2XM1_WAIT;
                        F2XM1_WAIT:if(fyl2x_valid)begin
                            if(fyl2x_unsupported)begin
                                completion_code<=1;commit_payload<=0;state<=METADATA;
                            end else begin
                                // F2XM1 always writes C1; the logarithms follow the rounding C1 option.
                                if(!logarithm_kind)begin
                                    completion_condition_mask<=4'b0010;completion_condition<={2'd0,fyl2x_c1,1'b0};
                                end else if(fyl2x_c1_valid)begin rounding_c1_valid<=1;rounding_c1<=fyl2x_c1;end
                                transfer_data<=fyl2x_data;completion_tag<=fyl2x_tag;
                                completion_exceptions<=fyl2x_exceptions;
                                completion_code<=|(fyl2x_exceptions & ~saved_masks) ? 2'd2 : 2'd0;
                                state<=WRITE_REQUEST;
                            end
                        end
                        TANGENT_START:if(!tangent_canonical)begin
                            completion_code<=1;commit_payload<=0;state<=METADATA;
                        end else if(tangent_ready)state<=TANGENT_WAIT;
                        TANGENT_WAIT:if(tangent_valid)begin
                            if(tangent_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else begin
                                // Write old ST(0)=Y first, then push X. P is published
                                // only after BOTH payloads, tags and final TOP commit.
                                transfer_data<=tangent_y;completion_tag<=operand_a[78:0]==0 ? 2'd1 : 2'd0;
                                operand_b<=tangent_x;saved_tag_b<=0;exchange_more<=1;
                                completion_exceptions<=operand_a[78:0]==0 ? 6'd0 : 6'd32;
                                completion_code<=operand_a[78:0]!=0 && !saved_masks[5] ? 2'd2 : 2'd0;
                                state<=WRITE_REQUEST;
                            end
                        end
                        SQRT_START: if(sqrt_ready)state<=SQRT_WAIT;
                        COMPARE_START: if(source_denormal_trap)begin
                            completion_code<=2;completion_exceptions<=2;commit_payload<=0;state<=METADATA;
                        end else if(compare_ready)state<=COMPARE_WAIT;
                        COMPARE_WAIT: if(compare_valid)begin
                            completion_exceptions<=compare_exceptions;
                            completion_condition<=compare_condition;completion_condition_mask<=compare_condition_mask;
                            if(compare_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else if(|(compare_exceptions & ~saved_masks))begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            else state<=METADATA;
                        end
                        ROUND_INTEGER_START: if(scale_round_ready)state<=ROUND_INTEGER_WAIT;
                        ROUND_INTEGER_WAIT: if(scale_round_valid)begin
                            completion_tag<=scale_round_tag;completion_exceptions<=scale_round_exceptions;
                            if(scale_round_unsupported)begin completion_code<=1;completion_exceptions<=0;commit_payload<=0;state<=METADATA;end
                            else begin
                                // The chip writes C1 on every FSCALE reply, with or without a result.
                                rounding_c1_valid<=1;rounding_c1<=scale_round_c1;
                                completion_code<=|(scale_round_exceptions & ~saved_masks) ? 2'd2 : 2'd0;
                                if(scale_round_write)state<=WRITE_REQUEST;
                                else begin commit_payload<=0;state<=METADATA;end
                            end
                        end
                        SQRT_WAIT: if(sqrt_valid)begin
                            completion_tag<=sqrt_tag;completion_exceptions<=sqrt_exceptions;
                            if(sqrt_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else if(sqrt_before_exception)begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            else begin
                                completion_code<=|(sqrt_exceptions & ~saved_masks) ? 2'd2 : 2'd0;state<=WRITE_REQUEST;
                            end
                        end
                        STORE_WAIT: if(store_valid)begin
                            completion_exceptions<=store_exceptions;
                            if(store_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else if(store_before_exception)begin completion_code<=2;commit_payload<=0;state<=METADATA;end
                            else begin
                                if(c1_store_qualified)begin rounding_c1_valid<=1;rounding_c1<=store_increased;end
                                completion_code<=|(store_exceptions & ~saved_masks) ? 2'd2 : 2'd0;
                                state<=STORE_REPORT;
                            end
                        end
                        CONTEXT_WAIT: if(context_response_valid) begin
                            completion_exceptions<=0;
                            if(context_response_error) begin
                                completion_code<=context_response_rejected ? 2'd1 : 2'd3;
                                completion_cycles<=elapsed_next;completion_saturated<=saturated_next;state<=REPORT;
                            end else if(!saved_context_load) state<=CONTEXT_POST;
                            else begin
                                completion_code<=0;completion_cycles<=elapsed_next;completion_saturated<=saturated_next;state<=REPORT;
                            end
                        end
                        CONTEXT_POST: if(post_commit) begin
                            completion_code<=0;completion_cycles<=elapsed_next;completion_saturated<=saturated_next;state<=REPORT;
                        end
                        STORE_DRAIN: if(store_acknowledged)state<=METADATA;
                        ARITH_WAIT: if(fpatan_direct)begin
                            // The rotation producer is the only active arithmetic request.
                            // The five writes and atomic metadata/pop remain shared.
                            if(fpatan_common_valid)begin
                                special_result<=1;special_data<=fpatan_common_data;
                                completion_tag<=2'd0;completion_exceptions<=6'd32;
                                if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                                completion_code<=saved_masks[5] ? 2'd0 : 2'd2;
                                state<=WRITE_REQUEST;
                            end
                        end else if(arithmetic_valid)begin
                            completion_tag<=fpatan_half_up ? 2'd2 : arithmetic_tag;
                            completion_exceptions<=arithmetic_completed_exceptions;
                            if(arithmetic_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end
                            else if(fpatan_pc64_general && (!fpatan_residue_pending || !fpatan_common_valid))begin
                                // The divider stays pending until the corrected result
                                // is captured; an internal response cannot retire ST(1).
                                if(!fpatan_residue_pending && fpatan_common_ready)
                                    fpatan_residue_pending<=1;
                            end else if(fpatan_pc64_gap31 && fpatan_pc64_scan_index<3'd6)begin
                                // First edge fetches cut 0; the following five enabled
                                // edges compare the held quotient with the registered
                                // cut. Missing fifth cells are explicitly invalid.
                                fpatan_residue_pending<=1;
                                fpatan_pc64_scan_index<=fpatan_pc64_scan_index+3'd1;
                                if(fpatan_pc64_scan_index==0)
                                    fpatan_pc64_scan_count<={2'd0,arithmetic_divide_tail<3'd2};
                                else
                                    fpatan_pc64_scan_count<=fpatan_pc64_scan_count+{2'd0,fpatan_pc64_cut_reached};
                            end else if(fpatan_pc64_table && !fpatan_residue_pending)begin
                                fpatan_residue_pending<=1;
                                fpatan_residue_borrow<=fpatan_pc64_table_borrow;
                            end else begin
                                if(fpatan_pc64_gap33 || fpatan_pc64_table || fpatan_pc64_gap31)begin
                                    special_result<=1;
                                    special_data<={arithmetic_data[79:64],fpatan_pc64_gap33_rounded};
                                    // The observed raw C1 is zero even when the temporary increments.
                                    if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                                end
                                if(fpatan_pc64_general)begin
                                    special_result<=1;special_data<=fpatan_common_data;
                                    if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                                end
                                if((fpatan_pc64_gap31_dyadic || fpatan_pc64_general_dyadic) && EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end
                                if(EXPERIMENTAL_ROUND_C1 && fpatan_signed_normal &&
                                    (fpatan_exponent_gap>=16'd34 || (fpatan_exponent_gap==16'd33 && !fpatan_fraction_at_least_one)))begin
                                    rounding_c1_valid<=1;
                                    rounding_c1<=fpatan_exponent_gap>=16'd64 && (arithmetic_increased || fpatan_half_up) &&
                                        (!arithmetic_underflow_precarry || arithmetic_data[78:64]!=15'd0);
                                end
                                if(c1_arithmetic_qualified)begin rounding_c1_valid<=1;rounding_c1<=arithmetic_increased;end
                                // P is an after exception: the rounded result
                                // and pop are committed even when P is unmasked.
                                completion_code<=|(arithmetic_completed_exceptions & ~saved_masks) ? 2'd2 : 2'd0;
                                state<=WRITE_REQUEST;
                            end
                        end
                        WRITE_REQUEST: if(ram_request_ready) state<=WRITE_RESPONSE;
                        WRITE_RESPONSE: if(ram_response_valid) begin
                            if(ram_response_error) begin completion_code<=3;commit_payload<=0;state<=METADATA;end
                            else if(limb==4) state<=METADATA;
                            else begin limb<=limb+3'd1;state<=WRITE_REQUEST;end
                        end
                        METADATA: if(neu_ready) begin
                            if(exchange_more)begin
                                exchange_more<=0;destination<=tangent_kind ? original_top-3'd1 : original_top;
                                transfer_data<=operand_b;completion_tag<=saved_tag_b;limb<=0;state<=WRITE_REQUEST;
                                if(tangent_kind)push_after<=1;
                                else if(saved_transfer==10)push_after<=0;
                            end else if(needs_pop)state<=POP_METADATA;
                            else begin completion_cycles<=elapsed_next;completion_saturated<=saturated_next;state<=completion_reported ? IDLE : REPORT;end
                        end
                        POP_METADATA: if(neu_ready)begin
                            if(compare_kind && pop_twice)begin pop_twice<=0;original_top<=popped_top;end
                            else begin completion_cycles<=elapsed_next;completion_saturated<=saturated_next;state<=completion_reported ? IDLE : REPORT;end
                        end
                        default: ;
                    endcase
                end
            end
        end
    end
endmodule
