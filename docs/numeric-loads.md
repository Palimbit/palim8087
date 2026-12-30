# Exact load conversion and first execution sequencer

This stage adds memory-form FILD for signed 16/32/64-bit integers and FLD for
finite 32/64-bit reals to the internal command laboratory. It does not connect
to CPU pins or collect operands from a machine bus. The caller supplies the
complete little-endian operand in request_data. Displacement, effective address,
queue status, dummy reads, RQ/GT and exception pointers remain external work.

## Converter

| Internal format | Input | Conversion coverage |
| --- | --- | --- |
| 0 | signed 16-bit integer | All bit patterns; upper input bits ignored |
| 1 | signed 32-bit integer | All values representable exactly; upper bits ignored |
| 2 | signed 64-bit integer | Includes the largest negative integer |
| 3 | short real | Finite normals, signed zeros and denormals |
| 4 | long real | Finite normals, signed zeros and denormals |
| 5..7 | No implemented format | Explicit unsupported response |

Results retain all 64 significand bits, an explicit integer bit, a 15-bit biased
exponent and sign. PC/RC do not reduce exact load conversions. Negative integer
magnitude uses four rotating 16-bit complement/add-with-carry steps, followed
by one-bit normalization. No host floating point or external FPU HDL is used.

Source-denormal real loads produce the documented equivalent unnormal, tagged
valid, with D reported. Their significand is not normalized: the explicit integer
bit stays zero and the exponent is fixed at the source minimum converted to
temporary-real bias. Signed zeros retain their sign. Infinity and NaN loads
return unsupported and must not be committed as plausible numerical values.

The exact rational oracle checks numerical equality independently of the RTL
representation algorithm. It separately checks the required unnormal encoding.
Vectors include every 16-bit integer, 32/64-bit boundaries and deterministic
random inputs, all real exponent fields with both signs and several fractions,
and invalid formats. These are project-generated specification tests, not
observations from an original chip.

## Sequencer and control concurrency

palim8087_numeric_slice connects the converter to compact control and RAM.
It writes all five payload words before publishing the tag and new TOP.
The integration test monitors write handshakes to enforce this ordering.
Inspection reads are allowed only while the numeric engine is idle.

The normalized frontend accepts the existing control subset plus 120 two-byte
memory-load encodings. Seven CU command forms can run while a load is active.
FNINIT cancels converter work and partial payload publication, flushes RAM
responses and empties tags. Queries and mask changes can produce CU responses
before the numeric completion. response_numeric distinguishes those lanes;
there is at most one active numeric load. A cancelled numeric load produces
no later completion. Rotation/free/NOP commands wait for the numeric engine.

| Response code | Internal meaning |
| --- | --- |
| 0 | Completed within the implemented subset |
| 1 | Opcode or value class outside implemented coverage |
| 2 | Unmasked load exception, no payload/TOP publication |
| 3 | Internal converter/RAM protocol failure |

Code 1 is not an assertion that the original chip rejects an opcode. A machine
adapter must expose incomplete coverage rather than retire it as success.
The response channel holds its fields under backpressure. Inspection responses
remain valid across CU queries. RAM and converter acknowledgements are consumed
only when their corresponding sequencer step can advance.

Stack overflow reports I before a source D condition. Its masked response
overwrites the destination with real indefinite; an unmasked response reports
the exception without publishing the stack update. Masked denormal loads commit
an unnormal; unmasked ones report D without publication. These exception paths
follow the selected Intel descriptions, but their full original-silicon state
and timing still need physical confirmation. Mode changes during active numeric
execution, detailed CC effects, pointers and environment images are not qualified.
CC validity is invalidated on numeric completion instead of claiming unknown
hardware values as defined. No later-x87 stack-fault bit is introduced.

## Cycles and limits

Converter latency counts enabled work edges after request acceptance. Zero and
finite real results are registered at the accepting edge (zero extra work
edges). Positive integer normalization takes width+1-bit_length(magnitude)
edges; negative integers add four magnitude steps. Maximum work counts are
20/36/68 for the 16/32/64-bit formats. Step stalls stop work; a completed response
may still drain while new work is stopped.

The sequencer reports enabled service edges through metadata publication,
excluding input collection and completion-queue waiting. Its 8-bit counter
saturates at 255 with an explicit flag; it never silently wraps. One further
edge normally queues the completion. Concurrent CU commits can delay internal
sequencing. These are measured project-interface costs, not original 8087
instruction execution clocks. A historical timing scheduler and machine-level
bus/cadence validation are still absent.
