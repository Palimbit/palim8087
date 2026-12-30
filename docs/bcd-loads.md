# Exact packed-decimal loads, 2026-10-28

FBLD (DF /4) adds 24 memory byte pairs and request format 6 to the existing
load converter. The input is an 80-bit packed BCD operand: 18 decimal digits
in the low 72 bits and a sign in bit 79. Bits 78:72 are ignored. All valid
18-digit magnitudes fit exactly in 60 binary bits, so no precision rounding or
PC/RC restriction is needed. Negative zero retains its sign and zero tag.

The unit accumulates one most-significant-first digit per enabled edge using
multiply-by-ten plus digit, then uses the existing exact normalization path.
Zero completes after 18 work edges; nonzero latency is 83 minus the magnitude's
binary bit length (up to 82 work edges for one). These are service counts, not
the original FBLD clocks. Initialize/FNINIT cancels digit accumulation and any
held result. The existing five-limb write/metadata protocol publishes the load.

Intel S-31 defines input digits A-F as undefined. The project explicitly
reports them outside value coverage with no invented numeric exception or
stack publication. This is a normalized-interface diagnostic policy, not a
claim that the physical 8087 checks or rejects invalid digits.

The exact Fraction/integer oracle covers powers of ten and neighbors, all
digit positions, maximum magnitude, unused sign-byte bits, deterministic random
values and invalid-digit boundaries. The complete conversion suite now has
95623 vectors. Slice cases verify negative zero, all 18 digits set to nine,
unsupported digit preservation and FNINIT during decimal accumulation.

FBSTP now supports [exact integers up to 18 digits](bcd-stores.md); fractional
conversion remains pending; masked indefinite and invalid denormal sources now
follow the visually verified July 1980 S-76/S-80 specification. Manufacturer errata in Intel iRMX 273472-001 section 6.5
explicitly contradicts an exact +0.5 rounding implementation, citing 11.5 -> 11.
The exact internal adjustment is not specified by that excerpt. The project
has not filled this gap with a modern FPU rule or an assumed tie convention.
`diagnostic-bcd.md` describes an original DOS probe for a physical PCS86. Its
compiled binary and synthetic parser tests are not silicon observations.

References remain link-only in sources.json; the errata PDF direct fetch failed
and only the manufacturer's indexed section was consulted. Full-table visual
review, physical results and instruction timing remain pending.
