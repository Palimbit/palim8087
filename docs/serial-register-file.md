# Compact storage candidate

The initial composed slice uses two parallel 80-bit reads and an 80-bit write.
Its first synthesis required 1674 logic elements, before arithmetic, on both
E22 and E55. This motivates a separate candidate with a 16-bit synchronous RAM
port. The parallel slice remains as a baseline. A separate serial control slice
composes the compact candidate; neither is integrated into a machine core.

Each payload occupies five little-endian limbs: limb 0 has bits 15..0 and limb
4 has bits 79..64. Slots 0..7 are physical. Metadata remains separate and
physical; rotating TOP does not move data. No floating-point representation or
numerical precision is reduced. Sequential access adds cycles, so area savings
cannot establish compliance with instruction timing by themselves.

Requests use ready/valid on the service clock. Accepted reads and writes
produce a response after the accepting edge. A write response returns the
written word, avoiding undefined same-address RAM read/write semantics.
Responses remain stable under backpressure; a consumed response can be replaced
by another at the same edge. step_enable gates new requests and metadata
commits; an existing response may still drain while the step is disabled.
Invalid limbs 5..7 return an error and never touch RAM. No out-of-range access
is silently redirected into another register.

initialize invalidates all tags, sets TOP to zero and flushes pending responses.
It blocks requests and metadata commits while retaining payload bits. Payloads
are undefined at power-up. Consumers must honor architectural tags. A caller
must not mark a multi-limb value valid until all its writes have completed.
Metadata and limb transfers can otherwise happen together. Operation-level
atomicity belongs to the future sequencer, not this RAM primitive.

RAM_STYLE defaults to M9K as a synthesis hint; the behavioral contract is
independent of that hint. No claims about Intel's internal register circuitry
follow from this project design. No arithmetic unit or timing scheduler has
been connected to this candidate. Its acceptance-to-response latency and
backpressure are tested; original 8087 instruction latency is not.

The serial control slice uses the same normalized command rules as the
parallel slice. Command commits temporarily block payload requests and NEU
metadata commits. FNINIT also flushes the RAM response channel. In-flight
payload transfers and command ordering must be managed by the future execution
sequencer. Its tests publish tags only after all five limbs have been written.

Quartus reports warning 276027 when inferring this RAM, including after a
common-port read/write expression was tried. Write responses are explicitly
forwarded; same-edge RAM read-during-write values are never exposed. This
warning is retained in synthesis evidence. Post-map simulation, physical RAM
behavior and fitted timing remain to be checked; RTL simulation alone does
not qualify the inferred implementation.
