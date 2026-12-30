# Open original-hardware questions

The project targets original 8087 behavior. Passing project-generated vectors
does not resolve these items or establish silicon equivalence.

- PCS86 coprocessor model, stepping and clock frequency remain unknown. The hypotheses of CPU clock versus two-thirds clock are not measurements.
- Primary-source transcription versus scanned table images still needs visual
  reconciliation. No inaccessible or metadata-only PDF is marked fully reviewed.
- Intel 1981 manual S-27 describes a pending interrupt remaining set until an
  explicit clear, while its device-specification text at S-97 describes IR as
  set/cleared according to currently unmasked flags. Current control RTL retains
  the selected S-27 interpretation. A physical mask/remask test is needed before
  declaring this corner faithful; no silent reinterpretation was made this stage.
- FLD infinity/NAN and temporary-real classes now follow the consulted Intel
  transcription. Physical confirmation remains pending, including D treatment
  on temporary-real copy and malformed encodings.
- NAN selection with equal absolute payloads/opposite signs is outside coverage.
  Nonzero unnormal with infinity/true-zero special rows are now implemented;
  masked memory D survives successful special rows. The selected I/Z
  before-exception flag policy remains pending original-chip observation.
  Newly reachable masked memory-D dividend / zero remains out of coverage
  until D/Z accumulation is qualified. Raw canonical temporary denormals
  now have a bounded normal-dominant addition/subtraction path (see
  [P87NEXT](mister-p87next-fixes.md)); other denormal/pseudo-zero domains
  remain excluded.
  Unnormal arithmetic, directed saturation at reduced PC, range-flag boundary
  timing and unmasked D versus invalid divisor need original-chip observations.
- Masked denormal unnormal encoding follows S-69; precise unmasked load side
  effects and stack-overflow/denormal ordering need independent observations.
- CC changes/preservation for every instruction and undocumented aliases remain
  incomplete. The PC1512/MiSTer P87NEXT observation found 30 raw CC differences
  against E8087 1.3; all were C1 clear on the FPGA versus set in software.
  No C0/C2/C3 difference was observed in that battery. Defined-bit masks are internal evidence bookkeeping, not extra
  hardware-visible 8087 registers.
- CU/NEU concurrency and mode changes during execution, opcode/address pointer
  tracking, save/restore and instruction retirement require integration evidence.
- Context transport and atomic CW/SW/TOP/tag/pointer publication now cover
  idle and canonical pending images, recomputing unmasked exceptions. Active-only,
  IR-only, stale/remasked IR and reserved SW6 remain excluded. Pending FNSTENV
  is still unsupported until its IR-after-masking behavior is resolved. P87ALL includes no-WAIT raw SW/CW snapshots and bounded INIT
  recovery for those fields. A synthetic stub copying SW literally times out in
  four B=1,IR=0 cases; this says nothing about original-chip behavior.
  Preflight and the normalized transport/bank composition are now implemented;
  numeric sequencer pointer persistence/tracking and bounded pending-domain ISA effects
  are now implemented. Thirteen reserved
  pointer-image bits are additionally excluded until original-chip readback is
  observed; P87ALL collects them without assuming the result.
- Pointer tracking selects Intel S-97's NEU-only wording over S-11's broader
  wording. Classifying stack-control FNOP/FINCSTP/FDECSTP/FFREE as NEU is inferred
  from S-96 and still needs per-instruction chip observation. Paired pointer
  probes retain loaded signatures and report the executed code-buffer offset
  plus the existing header CS, enabling physical-address reconstruction.
- Original instruction latency depends on more than a divider and cannot be
  established from current enabled-edge counts. No original wait/latency constants
  are implemented by this numeric stage.
- Fitted internal timing with virtual data ports does not qualify physical pins,
  input/output path budgets, memory arbitration, a complete machine or a board.

A physical PCS86 can supply software measurements without opening the case.
No diagnostic had been executed there when this list was written.

- Constant bits select Intel 1987 appendix C-5 (fixed chopped 64-bit values,
  RC ignored) over conflicting nearest-equivalence prose in the same manual
  and later Intel manuals. Four constants differ by one bit from mathematical
  nearest. No original-chip readout is available; the existing 84 P87ALL constant
  observations must qualify this profile/stepping. See constants.md.

- FPREM's 1987 C-5 quotient-flag warning for 64^N+1/2 has no exact wrong-bit
  recipe. Those cases are now explicitly excluded; new DOS observations retain
  previous CC/signs. Partial reductions also need an original-specific step.
- Masked FSCALE range results now apply general Intel 1981 S-75/S-81 rounding
  and P rules; the abbreviated instruction exception list and exact flag/PC
  boundary behavior still require the already prepared physical probes.

F2XM1 sigue pendiente de contraste físico. En la ventana general de
PC53, E8087 deja palabras unnormal sin factores y cambia la escala al
reconstruir con factores. El detalle figura en el perfil reducido.
En el exponente mínimo, la cota del RTL encierra dos divisores y exige
acuerdo en la palabra. Las fronteras excluidas, el divisor definitivo
y el C1 ambiguo quedan abiertos. La campaña única FFD738B419D954D2
recoge las palabras, etiquetas, estados antes y después, y muestras PIT.
[PC53 general](f2xm1-general-pc24.md) ·
[Exponente mínimo](f2xm1-minimum-exponent.md) ·
[Campaña DOS](pcs86-transcendental-campaign.md).
