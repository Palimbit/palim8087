# palim8087

**License: GPL-3.0-or-later** (see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md)).
Copyright (c) 2026 rtzor (Palimbit).

palim8087 is an FPGA implementation of the Intel 8087 numeric coprocessor,
written in SystemVerilog for PC cores. It attaches to an 8086/8088 core in
maximum mode through the same pins as the real chip (AD bus, S2-S0, QS1-QS0,
RQ/GT, BUSY, INT, READY). It is used by the Palimbit MiSTer cores of the
Amstrad PC1512, PC1640 and PC2086.

This project is not affiliated with, endorsed by or sponsored by Intel
Corporation. "Intel" and "8087" are used only to name the chip this core
models.

## Version

0.1.0

The tag `v0.1.0` of this repository marks the commit of this version. Its RTL is
the one of commit `09ee935` of `palim8087-dev`, the development repository.

## Status

This is experimental software. It is not production-ready and is provided
without any warranty and without liability of any kind, as set out in the
GPL-3.0. It is not a complete 8087:

- Results are compared with captures from a physical Intel D8087-2 in an
  Olivetti PCS 86 and with on-board runs on MiSTer. Known differences and
  open questions are tracked as GitHub issues labelled `fidelity`,
  `unknown` and `needs-hardware`.
- Timing per instruction is not cycle-exact with the original chip.
- Area and timing figures refer to the MiSTer target (Cyclone V
  5CSEBA6U23I7) with a 48 MHz service clock. Simulation, synthesis, timing
  and board results are reported separately and should not be read as one
  another.

## Using it in a core

The top level for a machine core is `palim8087_pin_slice`
(`rtl/palim8087_pin_slice.sv`). Take every `rtl/*.sv` file plus
`rtl/experimental/palim8087_fbstp_fractional.sv`. The parameter profile, clock
requirements and known limits are in
[docs/mister-integration-20261218.md](docs/mister-integration-20261218.md).

## Layout

| Path | Contents |
| --- | --- |
| `rtl/` | Synthesizable RTL. `rtl/experimental/` holds optional units; only `palim8087_fbstp_fractional.sv` is used by the MiSTer profile. |
| `sim/` | Simulation benches (Icarus Verilog and Verilator). |
| `tools/` | Python checks that build and run the benches, lint and resource probes. |
| `verification/` | Reference models used by the checks. |
| `diagnostics/` | DOS test programs (source) run on real machines to capture 8087 results. |
| `docs/` | Design notes and research records, mostly in Spanish. [docs/research-log-es.md](docs/research-log-es.md) is the former project log. |
| `evidence/` | Machine-readable receipts of checks and of captures taken from a physical 8087. |

Some historical checks compare against archives kept outside the repository
(build outputs or a capture delivery). They read their location from the
`PALIM8087_BUILDS` and `PALIM8087_PCS86_DELIVERY` environment variables and
cannot be re-run without those archives.

## How it was made

This component was made with generative AI through agentic development: AI coding agents did the work under the author's direction.
