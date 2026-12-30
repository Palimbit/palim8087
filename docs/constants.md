# Original 8087 constant-load profile

All seven constant loads are decoded by the normalized numeric sequencer:
D9 E8 FLD1, E9 FLDL2T, EA FLDL2E, EB FLDPI, EC FLDLG2, ED FLDLN2 and EE
FLDZ. They push one full temporary-real value, preserving every other payload.

## Selected historical evidence and conflicting prose

Intel August 1981 S-38 specifies full 64-bit temporary-real constants and stack
pushes; S-50/S-51 lists I as their exception. It does not provide exact hex bits.
Intel's 80387 Programmer's Reference Manual, 1987, appendix C page C-5 explicitly
compares the 8087/80287 with the 80387: the older chips ignore RC; their constants
match the newer chip's chop/down results. Nearest differs by one bit except
FLDL2T; zero and one always agree. This specific compatibility table is the
selected original-chip profile here. It implies the following fixed positive
encodings, mathematically chopped to 64 significant bits:

| Instruction | Temporary-real hex |
| --- | --- |
| FLD1 | 3fff8000000000000000 |
| FLDL2T | 4000d49a784bcd1b8afe |
| FLDL2E | 3fffb8aa3b295c17f0bb |
| FLDPI | 4000c90fdaa22168c234 |
| FLDLG2 | 3ffd9a209a84fbcff798 |
| FLDLN2 | 3ffeb17217f7d1cf79ab |
| FLDZ | 00000000000000000000 |

This is a documented-profile implementation, **not observed silicon output**.
The same 1987 manual section 4.7 contains conflicting generic nearest-equivalence
prose; Intel's 1995 Pentium manual and later instruction references also state
nearest compatibility. That conflict is retained, not silently reconciled by
copying a host x87 result. Physical P87ALL captures must settle the exact original
chip values/steppings. The C-5 text and its column alignment were available through
PDF extraction and two independently hosted indexed copies; the screenshot request
failed (cache miss), so visual scan verification is not claimed.

Sources are link-only in sources.json. The 1987 PDF successfully opened at
https://www.arithmazium.org/library/lib/Intel_80387_Programmers_Reference_Manual_1987.pdf
(C-5, zero-based PDF page 189; 4.7 at page 96). No original PDF, ROM dump,
third-party code, microcode or numerical test vectors were acquired or imported.
Ken Shirriff's 2020 article was reconsulted and exposes the 64-bit width of the
first twelve non-CORDIC constants, but its abbreviated decimal table is not used
to select any implementation bits. Linked extraction/sample code was not opened.

## Implementation and verification

The decoder provides a fixed 80-bit value. Selectors 11..15 add the five new
loads to existing selectors 7/8 for zero/one, bringing transfer decoding to 90
encodings including the existing aliases and FXTRACT. The sequencer captures the
value at acceptance, takes no source-register read, writes five acknowledged
limbs and publishes TOP/tag after them. No rounding/P exception is introduced.
PC/RC do not change the selected payload, including arithmetic's reserved PC=01
encoding: these operations copy a predefined full-width value. The existing
original-load stack-overflow policy applies: masked I pushes indefinite;
unmasked I preserves all payloads/TOP/tags and reports the pending exception.
Existing CC qualification/history rules are retained; no later-x87 C1 rule is
imported. Supplied numerical instruction pointers use the existing NEU tracker.

`verification/constant_reference.py` independently derives all five values using
exact Fraction bounds. Natural logs use a positive atanh series with an explicit
geometric tail bound; pi uses alternating arctan bounds and Machin's identity.
Ratios use positive interval division. Both interval endpoints must yield the
same chopped significand, and the independently computed nearest significands
must differ exactly in the four places identified by C-5. Zero/one are exact.
There are no host floats, decimal approximations or RTL constant tables in this
oracle. The runner writes the full rational certificates as constants.json.

The extended suite exhausts 65,536 opcode pairs and compares every physical
payload/tag after 15,472 transfer sequences. Constants span all eight TOP values,
all PC/RC combinations, retained source payloads, occupied/empty destinations and
both invalid-operation masks. Front-end fields change after acceptance. Directed
checks pause each new constant at every outstanding limb reply and cancel via
FNINIT before metadata publication, checking no stale completion afterward.
These are project architectural/mathematical tests, not original-chip vectors.

P87ALL already has all seven loads crossed with PC=24/53/64 and all four RC modes
(84 observations). The current 6CC104975E8CA37C delivery already contains them;
no extra machine preparation or new packet is needed for this phase. Reserved
PC=01 remains simulation-only rather than an added physical assumption.

No instruction schedule, fmax, area or board qualification is added. The
historical published latency ranges remain documentation, not calibrated waits.
Missing ISA, unnormal/special corners and CPU adapters still prevent a complete
8087 candidate.
