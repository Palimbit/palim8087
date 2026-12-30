# Register transfers, 2026-10-28

The original transfer stage added 84 byte encodings to the normalized command executor: FLD ST(i),
FST ST(i), FSTP ST(i), FXCH ST(i), FCHS, FABS, FLDZ, FLD1 and the original S-114
aliases for FSTP, FXCH and FFREE-plus-pop. All seven constants now use the selected Intel 1987 C-5 fixed/chopped profile;
the conflicting generic nearest-equivalence prose and pending physical
confirmation are documented in [constants](constants.md).

Internal operation IDs are 1 load, 2 store, 3 store/pop, 4 exchange, 5 change
sign, 6 absolute value, 7 zero, 8 one and 9 free indexed register/pop. These
are project selectors, not original internal micro-operations. Selector 10 now
handles the documented finite-normal/true-zero FXTRACT subset, bringing the
decoder to 85 encodings before the five additional constants (now 90); see [extraction](extract.md). Unsupported
encodings mean outside current coverage, never an invented silicon #UD.

The sequencer captures physical source/destination indices before reading.
Loads copy the full original operand before changing TOP; stores allow an
already-occupied destination. FSTP commits the destination then empties the old
top and advances TOP. FXCH captures both operands, writes/publishes one, then
writes/publishes the other while execution stays busy. Reads and further NEU
commands cannot observe an incomplete swap; CU status observations across its
internal stages are still an unqualified concurrency choice. Payload fields
are not re-rounded by PC or RC in these operations.

An empty source or nonempty push destination raises I. Masked push/store/sign
faults publish real indefinite, with the specified push/pop action. A masked
empty FXCH first substitutes indefinite only for empty operands, then exchanges
the resulting values/tags. Unmasked I preserves payload, TOP and tags.
FFREE-plus-pop explicitly empties both the indexed physical tag and the old
top, using two metadata commits; it does not erase payload. Merely incrementing
TOP would not implement this original alias.

Sign operations on finite normal, zero, infinity and unnormal payloads modify
only the sign. Register stores preserve a NAN payload. FLD-register NAN follows
the selected original load-I policy. NAN inputs to exchange/sign operations
remain explicitly outside coverage until the original exception/side-effect
rules are confirmed, rather than inheriting later-x87 assumptions. Denormal
register-copy/tag details also need physical confirmation.

The exact state model in `verification/transfer_reference.py` is independently
written from the architectural stack rules. It now checks all 90 decoded encodings
against all 65536 byte pairs and 15472 instruction sequences spanning all TOP
positions, retained empty payloads, destination occupancy and masked/unmasked I.
All eight physical 80-bit payloads and tags are compared after each operation.
Special cases check raw NAN stores, explicit unsupported NAN sign behavior and
FNINIT during a two-destination exchange. These are project simulation vectors,
not original-chip measurements. Reproduce through `tools/check_extended.py`.

No new resource or board assessment is performed. Remaining ISA, original
instruction timing, CPU integration and independent chip validation still
prevent declaring the requested complete candidate.
