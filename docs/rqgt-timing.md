# Acquisition, relay and exceptional RQ/GT returns

Scope: standalone8087 digital pin interface, not a PC/CPU implementation.
This phase corrects three extra-clock effects in the previous project profile.
It does not qualify the whole physical interface or original instruction timing.

Intel October1989 datasheet205835-007, pin descriptions3-91/92 and diagrams
3-107, was visually rechecked from the previously hashed consultation copy.
See [source review](../evidence/rqgt-source-review.json) and
[manufacturer PDF](https://www.ardent-tool.com/CPU/docs/Intel/808x/8087/datasheets/205835-007.pdf).
The source specifies single-clock pulses, next-clock local transfer/reclaim,
relay delays and a dead exchange clock. There is no newly acquired manual,
imported CPU code or original-chip capture. The selected phase realization
below is an inference tested against synthetic peers, not silicon observation.

| Boundary | Previous project path | Current observed phase contract |
| --- | --- | --- |
| End of sampled CPU grant to first local T1 | 2 clocks | 1 clock |
| Forwarded request, input launch to output launch | 1 clock | 1 clock |
| Forwarded CPU grant, input launch to output launch | 3 clocks | 2 clocks |
| Forwarded alternate release, input launch to output launch | 1 clock | 1 clock |
| Alternate release ends to reclaimed local T1 | 2 clocks | 1 clock |
| CPU observation after our return pulse ends | One extra clock suppressed | Enabled during the dead exchange clock |

Peer inputs are stable before the sampling rise. Launch/end clock indices
refer to the falling clock that launches each pulse; they do not measure
analog propagation time or setup/hold. Outgoing pulses start/end on falling
phases. The first status announcement uses the following rise, then T1 starts
at its fall. Guarded/reclaim ownership and that announcement become active
together at the rise; no driver becomes active at grant acceptance itself.
`continue_granted` means permission to announce on the next rise, including
GUARD/RECLAIM. `self_granted` remains the current ownership/driver permission.

Forwarded grant previously included both a sampling clock and two additional
states. Removing one extra state gives the specified two-clock relay from
the peer launching clock. Earlier receipts used a later internal edge as their
reference and did not establish that input-to-output latency. Historical
receipts are retained; this document supersedes that timing interpretation.

DEAD still prevents starting another exchange. It no longer suppresses the
CPU observer after our release pulse has ended. A synthetic CPU announces its
very first memory cycle at the following rise, supplies its T1 address and
data without padding, and the sampler must report both correctly. This is an
observer correction; it adds no early bus driver or CPU execution model.

## Exceptional paths and remaining distinction

Cancellation cannot withdraw an already issued request. Before or just after
a late CPU grant, cancelled work emits no transfer or response; this project
returns the grant two clocks after its acceptance. That bounded recovery
policy is tested, but is not an original FNINIT collision schedule recovered
from Intel. Cancel during a READY stall retains ownership until the physical
cycle completes. Cancel before a next-cycle announcement may abandon the
unannounced split remainder; after announcement it completes that cycle.
Those in-flight returns retain the one-clock-after-final-T4 boundary, suppress
logical publication and preserve the already committed physical prefix.
Cancellation semantics themselves still need original-chip qualification.

A pending downstream request blocks the next announcement, and the bus floats
through its grant and ownership. A later request waits for the announced cycle.
Reclaim resumes a split word without a second upstream request. Forwarding
without local work produces no local cycles. Grant pulses are not mistaken
for release pulses; the existing high-line rearm remains in use.

Unsupported full-context headers remain a separate project admission policy.
The acquisition snapshot measured all17 rejected cases per width at3 clocks
after T4 through the session fallback. A subsequent
[checked physical end marker](rejected-header-return.md) now reduces them to1,
retaining full validation and ordinary acknowledgements, including a paused
logical header. Historical receipts remain unchanged. The marker implements
the project's rejection policy; it does not qualify native malformed images.

## Reproduction and evidence

    python tools/check_rqgt_timing.py --iverilog-bin PATH --output build/NEW

The new own bench checks20 cases in each of four configurations:8086/8088 and
8/12 service edges per CPU clock. Both reads/writes, aligned/wrapped split words,
delayed grants, cancellation before/after acquisition/announcement, READY stalls,
downstream reclaim/forwarding and immediate CPU resumption are included.
6596/9660/6728/9856 checks pass; nine deliberate timing/ownership defects fail.
VCD dumps contain only public pins, CPU phases and bench case markers. Reused
public-signal delta parsing exports264/276 edge records; hashes of VCD/decoded
JSON are in the receipt. Waveforms stay in build, not Git.

The existing composed pin suite passes74 commands per width,65599/82644 checks,
33 deliberate defects and the separate8088 strict lint. Full strict lint passes
67 tops. The frozen47-command waveform comparison still measures143 distinct-word
intervals at4 clocks,39/172 split pairs at4,211/344 cycles and29 normal returns
at1 clock per width. FRSTOR header validation/acknowledgements are unchanged.
Receipts and source hashes are in `evidence/rqgt-integration.json`; CI runs the
new runner and preserves its artifacts. Results here are local Windows runs,
not a claim of remote CI/Linux execution.

Still required: independent CPU/chip captures, analog timing/CDC, other service
ratios, simultaneous local/forwarded priorities, native reset/host detection,
WAIT/CU collisions, missed-validation fallback and original numerical/ISA timing.
No new synthesis, area, supported MHz, DOS campaign or candidate completeness.
