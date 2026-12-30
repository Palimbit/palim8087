# Numeric-load stage validation, 2026-10-27

This is the current numeric-load prototype. It contains no FADD/FMUL/FDIV,
transcendental execution, CPU bus adapter or original instruction-timing model.
Scope and exception/state limits: [numeric-loads.md](numeric-loads.md).

## Executed tests

- 93235 conversion vectors checked against exact integer/Fraction arithmetic.
  All 65536 signed 16-bit encodings are covered; larger inputs use boundaries
  and deterministic samples. Real tests cover all exponent fields and both signs
  with selected fractions, not every 32/64-bit encoding.
- 65536 two-byte inputs checked against the separate load encoding inventory:
  120 memory-load encodings recognized in the implemented five format groups.
- End-to-end sequencing checks payload/tag/TOP ordering, masked overflow,
  unmasked abort policy, denormal handling, unsupported classes, CU queries,
  held responses, step stalls, cancellation during normalization and RAM writes,
  and explicit cycle-counter saturation.
- Total numeric suite: 1182948 assertions; original control/storage regression
  remains 182395 assertions. Strict Verilator lint passes for all five tops.
  Assertion counts include protocol/cycle checks; they are not independent
  physical-hardware observations.

Measured converter work edges after acceptance: signed 16-bit 0..20, 32-bit
0..36, 64-bit 0..68; finite real and unsupported-format classifications register
a response at acceptance. Zero needs no normalization. Integers use a narrow
initial alignment; negative magnitude uses four 16-bit steps. End-to-end loads
also include classification, five RAM writes/acknowledgements and publication.
No historical instruction duration is inferred from these implementation counts.

## Synthesis and internal timing

Quartus 21.1 Lite, virtual data ports, automatic clk placement. The requested
20.833333 ns service period is implemented as 20.833 ns by the tool. Only
service-clock-to-service-clock routes are checked; input/output budgets and
physical machine clocks are not qualified. Devices are resource probes, not
board configurations. No assembler or programmer was run.

| Block | E22 synthesis LE | E55 synthesis LE | M9K |
| --- | ---: | ---: | ---: |
| Converter alone | 490 | 490 | 0 |
| Control + compact stack + converter + load sequencing | 901 | 901 | 1 |

The composed numeric slice fits at 895 LE, 219 registers and one M9K on each
device. This cost exceeds the currently recorded 560-LE PC1640 SiDi headroom;
actual combined-machine fit remains untested. No features were removed from
any sibling machine core. Baseline whole-operand magnitude logic used 548 LE
for conversion; the 16-bit rotating magnitude implementation uses 490, adding
four work edges on negative inputs. Its exact results are checked by the same
rational oracle.

| Device | Slow setup ns | Slow hold ns | Fast setup ns | Fast hold ns |
| --- | ---: | ---: | ---: | ---: |
| EP4CE22F17C8 | +6.215 | +0.454 | +14.400 | +0.186 |
| EP4CE55F23C8 | +7.273 | +0.450 | +14.805 | +0.185 |

Models: Slow 1200mV 85C and Fast 1200mV 0C. Retained warnings include RAM
read-during-write inference, constant output bits, incomplete I/O, critical
unassigned clk pin, unavailable LogicLock and service-period truncation.
The fitted RAM is Single Clock; functional post-map simulation remains pending.
Thus internal timing success is not physical-board or complete-8087 timing
qualification. Source/tool/report hashes and warning details are in evidence/.

## Reproduction

Use fresh directories for each run:

```text
python tools/check_numeric.py --iverilog-bin <Icarus-bin> --output build/numeric-run
python tools/check_control.py --iverilog-bin <Icarus-bin> --output build/control-run
python tools/check_register_file.py --iverilog-bin <Icarus-bin> --output build/register-run
python tools/check_lint.py --verilator-bin <Verilator-bin> --output build/lint-run
python tools/measure_foundation.py --quartus-bin <Quartus-bin> --top numeric_slice --fit --output build/numeric-fit-run
```

Windows Verilator may additionally need --runtime-bin for UCRT64, as documented
in the previous validation stage. CI definition includes numeric tests; Actions
remains disabled, so all claimed results here were executed locally.
