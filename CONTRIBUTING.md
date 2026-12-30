# Contributing to palim8087

palim8087 is a project of its own. Machine cores use it, but nothing in it
should depend on one of them.

## Sources and licences

Before you bring in code or tests from elsewhere, record their origin, revision
and licence. No 80286 core has been used, neither its code nor its tools or
tests. The original code of the project is GPL-3.0-or-later, and new files
start with `SPDX-License-Identifier: GPL-3.0-or-later`; see
[NOTICE.md](NOTICE.md). Citing a reference or some outside material does not
put it under that licence. ROMs, disks, private manuals and bitstreams stay out
of the repository.

## What counts as evidence

Say what each statement rests on: a proposed requirement, Intel's
documentation, something observed in a model, RTL simulation, synthesis,
timing, or a result on a board. A working subset of the arithmetic is not a
complete 8087, and the behaviour of a later FPU is not enough to establish
what the 8087 did.

Limitations and coverage are kept for each instruction, format and exception,
so a change that alters them updates that list too. The service clock and the
visible cadence are separate things: do not claim exact timing for a divider or
a wait state without evidence for that operation.
