# Sky130 implementation pass — December 9, 2026

**Not a clean implementation.** Extracted hold timing, electrical limits and
antenna checks fail. The physical-verification run completed on December 9.
The user deferred the repair continuation, then authorized it on December 10.
This earlier baseline is retained for comparison with the completed December 11
implementation documented in the current Sky130 timing closure report.

## Scope and provenance

This is the 8×8 INT8/INT32 array with the indexed `systolic_array_pd_top` wrapper,
including staging and readback muxes. It excludes NPU control, DMA, scratchpad
SRAMs, pads, package effects and manufactured silicon.

The completed run is `build/asic_runs/20261209_signoff_resume/`. It resumes the
post-route antenna check from `20261209_cts_resume` without repeating routing.
Its retained parent ZIP contains the prior CTS/routing evidence and the embedded
December 8 synthesis/placement archive. The parent archive passed CRC and SHA-256
verification against the previous pause record. All six physical inputs match
the parent snapshot.

The full archive is `build/asic_runs/20261209_signoff_resume.zip` (693,429,678
bytes). CRC verification passes. SHA-256:
`6ab470da77bf7ba130e99079a8cc36e23383f84e17d935f0f8b3ba145f9ae188`.
OpenLane returned zero, but the repository evidence collector correctly reports
**FAIL**; the runner records `EVIDENCE_INCOMPLETE`. The baseline PDK checker
selection warned about failures outside its qualifying corners. The repair
profile explicitly checks all timing/electrical corners.

Compact evidence retained beside this review includes the
[run manifest](run_manifest.json), [final metrics](final_metrics.json),
[nine-corner summary](sta_summary.json), [LVS report](lvs.netgen.rpt),
[Magic DRC report](drc_violations.magic.rpt),
[KLayout DRC report](drc_violations.klayout.xml),
[gate-regression manifest](gate_manifest.json), and
[simulation log](gate_simulate.log). [Archive and file checksums](archive.json)
bind these copies to the retained full run.

- OpenLane 2.3.10: `b89f7866fd3d19da470220baf89d0e7804962941`.
- OpenROAD: `edf00dff99f6c40d67a30c0e22a8191c5d2ed9d6`.
- Open_PDKs: `0fe599b2afb6708d281543108caf8310912f54af`.
- PDK/library: `sky130A` / `sky130_fd_sc_hd`.
- Target: 20 ns; input/output max/min budgets 2.0/0.2 ns, uncertainty 0.25 ns,
  input slew 0.1 ns, output load 0.05 pF. Signoff uses propagated clocks.

## Final snapshot results

| Check | Result |
|---|---|
| Post-fill zero-delay gate regression | PASS: 24 signed/zero/boundary outputs, valid pulses, retained results and reset recovery |
| Extracted setup | PASS across nine corners; worst slack +5.625015 ns |
| Extracted hold | FAIL: worst slack −0.063143 ns; 53 endpoints at maximum-RC fast corner and 20 at nominal-RC fast corner |
| Electrical limits | FAIL: worst corner reports 1,833 slew and 10 capacitance violations |
| Post-route antenna | FAIL: 52 nets / 61 pins |
| Router DRC | 0, from the retained completed detailed-routing run |
| Critical disconnected pins | 0 |
| Magic versus KLayout GDS XOR | 0 geometry differences |
| Magic DRC | PASS: 0 violations |
| KLayout DRC | PASS: 0 violations |
| Netgen LVS | PASS: circuits match uniquely; 0 device/net/property/pin differences |

Counts at different timing corners can include the same endpoints; they are not
a count of unique failing paths. All nine extracted timing corners report zero
filtered unannotated nets. Gate simulation is functional and zero-delay; it does
not replace extracted STA or establish timing correctness.

The completed extracted STA stage is
`inputs/pd/openlane/runs/array/10-openroad-stapostpnr/` within the evidence run.
Each corner directory retains `checks.rpt`, `min.rpt`, `max.rpt`, `power.rpt`,
slack reports, SDF and the tool log. The complete metrics are in that stage's
`state_out.json`; the same timing results are retained in `final/metrics.json`.
The final netlist SHA-256 matches the gate-tested post-fill netlist:
`e633e124158dcbcb1f6a2097364c29ab67672fef150d1e10e1cf3e19237c2873`.

| Corner | Setup slack (ns) | Hold slack (ns) | Slew violations | Capacitance violations | Vectorless power (mW) |
|---|---:|---:|---:|---:|---:|
| `nom_tt_025C_1v80` | 12.539596 | 0.095051 | 39 | 0 | 17.56182 |
| `nom_ss_100C_1v60` | 5.734922 | 0.502018 | 500 | 7 | 14.09020 |
| `nom_ff_n40C_1v95` | 13.860528 | −0.012264 | 0 | 0 | 20.46529 |
| `min_tt_025C_1v80` | 12.691309 | 0.132452 | 0 | 0 | 17.37079 |
| `min_ss_100C_1v60` | 5.829552 | 0.557500 | 116 | 3 | 13.93978 |
| `min_ff_n40C_1v95` | 14.067652 | 0.034029 | 0 | 0 | 20.23574 |
| `max_tt_025C_1v80` | 11.737387 | 0.042320 | 649 | 0 | 17.75371 |
| `max_ss_100C_1v60` | 5.625015 | 0.437696 | 1,833 | 10 | 14.24071 |
| `max_ff_n40C_1v95` | 12.940517 | −0.063143 | 388 | 0 | 20.69875 |

Power values come from each corner's `power.rpt`, with default vectorless
activity (no workload VCD/SAIF). They are estimates for a failing implementation,
not silicon measurements or a workload power claim. The raw merged JSON power
scalar does not identify its corner. IR-drop analysis uses default source
placement and is not package/board power-integrity evidence.

Gate-regression inputs, hashes, simulator version and logs are retained under
`build/asic_validation/20261209_routed_gate/`. A machine-readable nine-corner
summary is in `build/asic_validation/20261209_signoff_review/sta_summary.json`.

## Repair continuation

The original Classic run disabled post-global-routing design and timing repair.
The prepared `--closure-repair` profile starts from the December 8 completed
placement archive at CTS, enables both stages, uses 0.2 ns hold repair margins
and 30% electrical repair margins, and strengthens antenna repair. A custom
post-route antenna step follows detailed routing and retains all 78 original
Classic stages, including fresh extraction and independent physical checks.
RTL, the 20 ns target, SDC budgets and the base floorplan are unchanged.

The 28 runner/collector tests pass. Installed-tool preflight confirms the
combined configuration resolves and the original checkers remain enabled.
**The repair flow is not yet proven to close.** Its exact settings
are in `pd/openlane/closure_overrides.json`; its sources will be hashed in a
separate run's evidence snapshot.

The user authorized continuing on December 10. The launcher is:

```sh
bash /mnt/c/systolicforge-npu/build/asic_tools/run_closure_repair.sh
```

That command now selects `build/asic_runs/20261210_closure_repair_r1/` and refuses
to overwrite earlier evidence. The earlier `20261210_closure_repair` attempt
failed before CTS because the CLI imported its flow choices before custom
registration; that launcher issue is corrected and its archive is retained.
Do not launch a duplicate of an active run. Review new timing,
electrical, antenna, DRC and LVS results before changing the completion status.

The user subsequently requested saving and stopping the December 10 repair.
It is archived as `20261210_closure_repair_r1.zip`, with stage 11 complete and
detailed routing interrupted. The new implementation has no final signoff
result. See [the current checkpoint](../../../SKY130_CHECKPOINT.md) for the
required restart step and settings; the earlier CTS launcher must not be reused.
