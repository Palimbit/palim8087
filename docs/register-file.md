# Register storage primitive

This module stores eight 80-bit payloads, physical tags and a circular top
pointer. It provides two asynchronous ST-relative reads and one synchronous
physical write. Writes use the physical index explicitly, even when TOP is
updated at the same edge. `initialize` takes priority over `commit_enable`.

The controller must gate commits until instruction completion and handle
exceptions, stack occupancy checks and any multi-step updates. Tag writes do
not classify values automatically. No instruction, latency, overflow response,
bus protocol, control word or status word is implemented by this primitive.
It is not a pin-compatible 8087 and is not yet integrated into any machine.

Design basis: Intel supplement excerpts listed in sources.json, plus the
project's chosen internal interface. Initialization invalidates tags and sets
TOP to zero while retaining payload bits. Initial payload bits are unspecified.
Tag-word slots remain physical when TOP changes. Reads with an empty tag still
expose payload bits: consumers must honor tags. This is an internal interface
choice, not a claim about physical 8087 read ports or internal circuitry.

Tests cover all TOP/ST index combinations, 80 walking data bits at every
physical slot, tag-only/data-only writes, simultaneous TOP/data/tag commits,
disabled commits and initialization precedence/payload preservation. These
are storage-invariant tests written in this project, not hardware 8087 tests.
No numerical accuracy or original instruction timing is established.

No target clock constraint has been applied. The two combinational read ports
may cost more area than a later serialized implementation. Area, timing closure
and physical-board operation remain unmeasured.
