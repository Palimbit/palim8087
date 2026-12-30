# Control/storage validation, 2026-10-27

The delivered stage contains control and register storage, not an arithmetic
coprocessor. Results below do not qualify the 8087 ISA or a machine core.

## Simulation

| Testbench | Checks | Coverage |
| --- | ---: | --- |
| register_file_tb | 2702 | Parallel 80-bit storage and metadata |
| control_decode_tb | 131072 | Every two-byte input; 87 encodings in the initial subset |
| control_state_tb | 40984 | Exception/mask/IEM/WAIT matrix and directed state tests |
| control_slice_tb | 87 | Parallel control/store composition |
| serial_register_file_tb | 7282 | Exact limb data, backpressure, invalid addresses and reset |
| serial_control_slice_tb | 268 | Compact composition, tag publication and FNINIT flushing |

Total: 182395 checks. Icarus executes these project-authored specification and
storage tests. They are not physical 8087 vectors. Strict Verilator lint also
passes. One local UNUSEDPARAM waiver covers the RAM_STYLE synthesis attribute;
other warnings are not disabled globally.

## Area and internal timing

| Isolated composition | E22 synthesis LE | E55 synthesis LE | Inferred M9K |
| --- | ---: | ---: | ---: |
| Parallel control + 80-bit store | 1676 | 1676 | 0 |
| Compact control + 16-bit limb store | 239 | 239 | 1 |

The compact composition fits at 222 LE on E22 and 224 LE on E55, with 70
registers and one M9K on each device.
The serial store by itself synthesizes at 84 LE. Interfaces differ: serial
access takes five word transfers for an entire payload. No arithmetic unit is
included, and no estimate here can establish fit of the complete PC1640 + 8087.

Quartus 21.1 Lite, devices EP4CE22F17C8 and EP4CE55F23C8. Explicit virtual data
ports; clk placement is automatic, not a board pin assignment. Requested clock
period 20.833333 ns is truncated by the tool to 20.833 ns (approximately 48 MHz).
Only service-clock-to-service-clock paths are tested in default Slow 1200mV
85C and Fast 1200mV 0C models. No I/O delay or physical-board claim is made.

| Device | Slow setup slack ns | Slow hold ns | Fast setup ns | Fast hold ns |
| --- | ---: | ---: | ---: | ---: |
| E22 | +13.938 | +0.454 | +17.779 | +0.187 |
| E55 | +13.813 | +0.449 | +17.885 | +0.185 |

This demonstrates internal-path timing for this fitted foundation only.
No 8/10 MHz 8087 instruction schedule, PCS86 clock ratio, board pins, PLL,
machine bus contention or complete coprocessor throughput has been qualified.
E55 is a resource comparison, not qualification of a physical E55 board.

Warnings retained: synthesis 276027 about inferred RAM read-during-write;
13024 for intentional constant outputs; fitter 292013 for unavailable LogicLock,
15714 for incomplete I/O assignments and critical 169085 for unassigned clk;
114001 for period truncation. The fitted RAM summary identifies Single Clock.
Write replies use explicit forwarding, so unobserved RAM read-during-write
values are not used. Functional post-map simulation remains pending.

## Reproduction and provenance

Use fresh output directories inside build/. On this Windows workspace:

```text
python tools/check_register_file.py --iverilog-bin <iverilog-bin> --output build/register-run
python tools/check_control.py --iverilog-bin <iverilog-bin> --output build/control-run
python tools/check_lint.py --verilator-bin <verilator-bin> --runtime-bin <runtime-bin> --output build/lint-run
python tools/measure_foundation.py --quartus-bin <quartus-bin> --top serial_control_slice --fit --output build/compact-fit-run
```

Tools are external local installations, not repository dependencies or bundled
binaries. Small summaries in evidence/ retain source/tool/report hashes and
warnings. Full reports and source snapshots remain in ignored build/ output.
GitHub workflow definition is extended, but repository Actions is disabled;
no remote CI success is claimed.
