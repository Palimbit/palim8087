# Memory arithmetic and comparison, 2026-10-28

The normalized executor accepts the original D8/DA/DC/DE memory numeric groups:
768 byte pairs spanning three memory addressing modes and eight R/M fields.
Operands are real32, integer32, real64 and integer16 respectively. Groups
0/1/4/5/6/7 select add/multiply/subtract/reverse subtract/divide/reverse divide;
groups 2/3 select compare/compare-pop. Register forms remain independently
decoded, so a memory operand must not accidentally name a stack register.

The caller supplies the complete little-endian memory operand on the 80-bit
request channel. Bits above the actual format width are ignored. This is not
CPU effective-address calculation, dummy-read collection or bus arbitration.
The request snapshots the format, operation, reverse direction and CW modes.

Conversion captures the memory value before reading the complete old ST(0)
from the serial RAM. Numerical before exceptions are evaluated with both
operands, rather than posting a fictitious standalone FLD exception first.
A source denormal retains a separate D marker because its converted value is
an equivalent unnormal. If D is unmasked, this marker suppresses arithmetic or
comparison publication under the selected original priority. Masked invalid
division by a denormal/unnormal divisor follows the I response; ordinary
reduced-significance arithmetic is still explicitly outside coverage.

NAN/infinity and signed-zero behavior uses the original pre-handler and compare
policies, including projective/affine closure and C3/C0-only comparison validity.
Control modes and operands are held through later CU commands. Arithmetic
publishes the result and any after exception; compare leaves payload untouched
and optionally pops once. Unmasked before exceptions preserve the operand and
suppress pop. Stack-empty priority versus memory D is still a hardware question;
the current selected stack-I policy is retained and disclosed.

CC data/validity is now captured with the comparison completion packet. This
prevents a memory-source trap that bypassed the compare unit from publishing
stale CC fields from an earlier instruction. Normal arithmetic invalidates its
unqualified CC fields under the existing evidence-mask contract.

`tools/check_memory.py` tests all 65536 decoder byte pairs and 12480 composed
sequences. An independent composition of the exact load/Fraction arithmetic,
special-policy and compare models supplies expected payload, tag, exception,
pop and CC validity. It exercises every format/group, normal/zero/NAN/infinity/
denormal/unnormal operands, PC/RC modes, range boundaries, masks, ignored high
operand bits, CU overtaking and FNINIT during conversion or partial writes.
Source/tool/fixture/log hashes are retained. Original-hardware vectors and
instruction schedules remain absent; passing project models is not silicon
equivalence. No new area/timing fit was performed in this stage.

This closes the basic memory numeric forms, not the remaining BCD, constants/
transcendentals, scale/remainder/extract, full unnormal arithmetic, environment
or CPU integration. The complete release candidate is still in progress.
# Exact PC64 unnormal/zero follow-up

[Unnormal with true zero](unnormal-zero.md) enables the bounded add/sub cases
at PC64, including converted short/long memory denormals against a zero ST0.
Masked source D is retained; unmasked D suppresses publication as before.
No memory handshake or bus acknowledgement changes accompany this extension.

## Unnormal infinity/zero follow-up

[Special responses](unnormal-special.md) now cover nonzero unnormal combined
with infinity/true zero. Successful special rows retain masked source D;
unmasked D remains before execution. The prior invalid-divisor I policy is
retained. Masked source-D dividend / zero stays outside coverage until D/Z
accumulation is qualified by original-chip observation.
No memory, transport or bus acknowledgement policy changes.
