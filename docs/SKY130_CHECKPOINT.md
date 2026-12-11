# Sky130 checkpoint — repaired layout signoff, 2026-12-10

## December 11 final signoff

R4 increased the post-global-route hold repair margin from 0.2 to 0.4 ns.
The signoff continuation `array_autosave_1796975228` finished with exit code
0. At 20 ns the extracted worst setup and hold slacks are +2.856 ns and
+0.189 ns. Slew, capacitance, antenna, router DRC, Magic DRC, KLayout DRC,
LVS and GDS XOR counts are zero. The routed gate simulation passed 24
result checks and reset recovery. These results cover the 8×8 compute
array and its indexed wrapper.

The verified archive is
`build/asic_runs/20261211_hold_repair_r4_autosave_1796977141.zip`.
The signoff results are under the continuation's `final/metrics.json`.
Gate simulation evidence is in `build/asic_validation/20261211_r4_routed_gate/`.

`build/asic_runs/20261210_detailed_route_resume/` completed detailed routing,
post-route diode repair and the separate antenna check. The final repair log
reports zero router DRC violations and the antenna checker reports zero nets
and zero pins. OpenLane stopped at `Checker.TrDRC` because the repair Tcl
emitted the DRC count as a string. The parent ZIP passed CRC verification.

`build/asic_runs/20261210_repaired_signoff/` resumes from stage 04 at
`Checker.TrDRC` with the archived physical views and closure settings.
The original state retains the string count. The new initial state stores
the same count as an integer. The manifest records this conversion, and
the Tcl writer now emits integer counts for future repair runs. Check
`console.log` and the final manifest for signoff results.

## Long-wire repair

The follow-up run `build/asic_runs/20261210_wire_repair_r2/` starts at CTS
from archived placement. Its post-global-route repair uses a 180 µm wire
length threshold, a 55% slew margin and a 50% capacitance margin. The
December 10 pre-pilot extracted slow-corner report maps 1,484 failing pins
to 32 nets. This run retains the 20 ns timing constraints and signoff checks.
Its console and final manifest record progress and outcome.

R2 signoff continued from the XOR checkpoint under
`array_autosave_1796929319`. Magic and KLayout DRC, LVS and antenna checks
passed. Extracted hold passed with 0.043 ns worst slack, and slew and
capacitance violation counts were zero. Setup failed in the three slow
100 °C, 1.60 V corners, with worst slack of −2.431 ns. The verified archive
is `build/asic_runs/20261210_wire_repair_r2_autosave_1796931259.zip`.

The R3 setup experiment is `build/asic_runs/20261211_setup_repair_r3/`.
The R2 worst path starts at synchronous reset `rst_n` and ends at
`_100976_`, through multiple hold and wire repair buffers. R3 resumes
from the same placement checkpoint with a 360 µm post-global-route wire
length limit and a 1 ns post-global-route setup repair margin. The clock
target remains 20 ns. Use extracted timing and physical checks to evaluate it.

## Targeted slew experiment

The pilot uses the user's saved buffer edit from
`build/asic_runs/net32_pilot_placed.odb`. The initial detailed route stopped
at a clock guide after legalization flipped 19,681 existing cell orientations.
The targeted retry restored the original orientations and retained the new
buffer and the two receiver connections. It passed router DRC and antenna
checks with zero violations. The routed DEF comparison found exactly one
changed existing routed net, `net32`, and one additional routed net,
`slew_pilot_branch`.

The slow, hot, low-voltage corner with maximum wire parasitics reports
0.117052 ns at `_052701_/A1` and 0.117235 ns at `_052667_/A1`, down from
2.103133 ns and 2.100543 ns. The buffer input still reaches 2.095476 ns.
The same corner reports 1,482 slew and eight capacitance violations.
The experiment and its reports are in
`build/asic_runs/net32_pilot_preserved_placement/`. This pilot uses the
pre-fill layout and still requires full layout signoff.

## December 10 pause

The user authorized continuing on December 10, then requested saving and
stopping. The paused repair run is
`build/asic_runs/20261210_closure_repair_r1/`, starting at CTS from the verified
December 8 placement archive. It enables post-GRT electrical/timing repair,
0.2 ns hold margins, stronger antenna repair, a post-route diode repair step,
and explicit checks at every timing/electrical corner. The base RTL, floorplan
and SDC are unchanged. It records `INTERRUPTED`; its complete partial archive is
`build/asic_runs/20261210_closure_repair_r1.zip`. No ASIC tool process remains
active for this run.

- CTS, post-CTS hold repair, global routing, electrical repair, antenna repair,
  post-GRT timing repair and the following estimated timing report completed.
- Last completed state:
  `inputs/pd/openlane/runs/array/11-openroad-stamidpnr-3/state_out.json`.
- Detailed routing started in `12-openroad-detailedrouting/` but has no
  `state_out.json`; it must be rerun from the completed stage-11 state.
- The repair loop reached zero internally, but the subsequent global-route
  antenna check reports **13 violating nets / 14 pins**, with 617 diodes.
  This is not a post-detailed-routing antenna result.
- Detailed routing, the custom post-route antenna repair, extracted timing,
  final GDS, DRC and LVS for this new implementation remain unfinished.
- Save bundle: `build/asic_checkpoints/20261210_pause/`, with archive integrity
  checks, source snapshot, working-tree patch and exact retained settings.

The continuation uses the same `ClassicWithRoutedAntennaRepair` flow and
`closure_overrides.json` as the paused run.

The first December 10 launcher attempt (`20261210_closure_repair.zip`) failed
before CTS because the CLI flow choices were imported too early. The import
order is corrected; standalone CLI and installed-tool configuration preflight
pass. The retry uses a fresh output directory.

The December 9 signoff continuation completed all remaining stages. **Magic
DRC, KLayout DRC, LVS and GDS XOR pass with zero errors/differences**, but
hold, electrical and antenna checks fail. Its final archive passed CRC and
SHA-256 verification. See [the complete evidence review](evidence/sky130/2026-12-09/README.md).
No ASIC closure or complete step-6 milestone is claimed.

## December 9 completed continuation

The user authorized resuming the ASIC flow again on December 9. That
continuation is `build/asic_runs/20261209_signoff_resume/`, starting at
`OpenROAD.CheckAntennas-1` from the archived stage-11 routed state below.
The parent archive passed SHA-256 and CRC verification against the pause
record. The updated runner/collector suite passes 24 tests. The continuation
preserves the parent archive and its embedded December 8 evidence.
The post-route antenna check has completed and reports **52 violating nets**
(61 pins). Router DRC and critical disconnected-pin checks report zero.
Nominal/minimum/maximum parasitics and nine-corner timing are complete.
Worst setup slack is +5.625015 ns, with zero setup violations. Worst hold slack
is -0.063143 ns (`max_ff_n40C_1v95`, 53 violating endpoints; nominal-fast has
20). The worst electrical corner reports 1,833 slew and 10 capacitance
violations (`max_ss_100C_1v60`). These results are retained in the final
snapshot. GDS generation and the independent physical checks completed.
The post-fill mapped netlist, identical to the final netlist,
passes all 24 signed/zero/boundary results and reset recovery in zero-delay
simulation (`build/asic_validation/20261209_routed_gate/`). This run is not
clean signoff evidence while the antenna violations remain.

Antenna-only and combined `--closure-repair` continuations were prepared.
The combined repair starts from the December 8
placement archive, because hold and electrical repairs modify placement and
routing. Its runner/collector tests pass (28 tests); installed-tool preflight
confirms all 78 original Classic stages, the unchanged 20 ns target, and the
enabled physical checkers. The source and overlay settings are snapshotted by
the runner. Do not claim that these repairs work until the new flow is reviewed.

## Previous pause

The user requested saving and stopping on December 9. The continuation is
`build/asic_runs/20261209_cts_resume/`, started at `OpenROAD.CTS` from the
archived stage-33 state. Its `parent_evidence.zip` retains the complete
December 8 archive, and its manifest records the parent hash, original state
hash, extracted checkpoint artifact hashes and exact continuation command.
All six physical input files match the parent snapshot. The runner/collector
suite passed 20 tests during resume preparation.

## Earlier routed checkpoint

- Clock-tree synthesis, post-CTS timing repair, global routing, antenna repair
  and detailed routing completed.
- Detailed routing finished with **0 `route__drc_errors`**. The iteration
  counts were 16562, 5973, 5086, 214, then 0. This is router DRC evidence;
  Magic/KLayout DRC and LVS have not run yet.
- Last completed checkpoint:
  `inputs/pd/openlane/runs/array/11-odb-removeroutingobstructions/state_out.json`.
  Its routed database/netlists are in `10-openroad-detailedrouting/`.
- Interrupted step: `OpenROAD.CheckAntennas-1`, directory
  `12-openroad-checkantennas-1/`. It did not complete; resume this check.
- The inherited antenna count of 8 is from the earlier global-routing check.
  It is not a completed post-route result. Confirm the final antenna count and
  repair any remaining violations before accepting the implementation.
- Routed parasitic extraction, multi-corner signoff timing, final power review,
  GDS stream-out, Magic/KLayout DRC and LVS remain pending. No final ASIC
  closure or complete step-6 milestone is claimed.
- Router warnings about unsupported LEF58 enclosure forms and large nets are
  retained. Review them with the later independent DRC reports.
- The runner received SIGINT for the requested stop and records `INTERRUPTED`.
  Partial archive: `build/asic_runs/20261209_cts_resume.zip`.

The save bundle for that pause is `build/asic_checkpoints/20261209_pause/`; its
`checkpoint.json` records archive checksums and integrity verification.
All source changes remain saved locally and uncommitted.

The completed signoff baseline was reviewed and saved on December 10 under
`build/asic_checkpoints/20261210_baseline_review/`. Its source snapshot,
validation evidence and checksum record preserve the failed baseline while
the independent repair run proceeds.

## December 8 pause record

The user requested saving and stopping until the evening. The active process
group was interrupted during stage 34, clock-tree synthesis. The last fully
completed stage is **33: detailed placement**. Stage 34 produced partial files
but no `state_out.json`; do not treat CTS as complete.

- Current partial run: `build/asic_runs/20261208_sdcfix/`.
- Full partial archive: `build/asic_runs/20261208_sdcfix.zip`.
- Last complete state:
  `inputs/pd/openlane/runs/array/33-openroad-detailedplacement/state_out.json`
  within that run, alongside its OpenDB database and netlists.
- The manifest's `ERROR` and console's `Aborted!` represent the requested
  interruption, not a completed timing/DRC/LVS check.
- No routed layout, extracted timing closure, final power, DRC/LVS pass or
  completed ASIC milestone is claimed.

At the pause, no project ASIC run remained active. Both December 8 ZIP archives passed CRC
verification. The save bundle at `build/asic_checkpoints/20261208_pause/`
contains a source snapshot, working-tree patch/status, gate-regression logs,
17 passing runner/collector test results, and `checkpoint.json` with archive
sizes and SHA-256 hashes. The current partial archive is 122,282,562 bytes;
SHA-256: `7cb92a6a28b795e904a640cb169bb6e1cd19560d6b9799a0eb1608ca999e1b3f`.

The wrapper preflight passes (24 signed/zero/boundary results and reset
recovery), generic synthesis checks pass, and the mapped-netlist regression
passes. The evidence collector now rejects electrical and antenna violations
in addition to timing, DRC/LVS and missing-artifact failures.

The December 8 baseline completed synthesis, then stopped because the SDC used
`remove_from_collection`, which OpenSTA does not support. Its full failure
archive is `build/asic_runs/20261208_baseline.zip`. The constraints now use Tcl
list filtering; signoff also sources the resolved `PNR_SDC_FILE` rather than
relying on `info script`. Standalone OpenSTA validates 33 timed input bits,
33 output bits and one propagated 20 ns clock, with no `check_setup` warnings.
The baseline mapped Sky130 netlist passes all 24 wrapper regression results
and reset recovery in zero-delay simulation; evidence is in
`build/asic_validation/20261208_baseline_synthesis/`.

The October 14 run below was interrupted during synthesis at the user's
request before closing the computer. Its partial archive is preserved.
All source changes remain local and uncommitted.

## Environment ready

- WSL distro: `Ubuntu-24.04`, user `shiii`.
- Nix is installed, with the OpenLane binary cache configured.
- OpenLane 2.3.10, commit `b89f7866fd3d19da470220baf89d0e7804962941`.
- Clean Linux checkout: `~/.local/share/systolicforge/openlane2-2.3.10`.
- Sky130 PDK cache: `~/.cache/systolicforge/pdks`.
- Open_PDKs revision: `0fe599b2afb6708d281543108caf8310912f54af`.
- Official OpenLane smoke test passed all 78 stages. Log:
  `build/asic_tools/smoke_test.log`.
- The tool package tests passed (135 passed, 2 skipped). These are tool tests,
  not SystolicForge physical implementation evidence.

Keep the tool checkout on the Linux filesystem. Windows `/mnt/c` file modes
caused unnecessary Nix source builds; the native Linux checkout fixed this.

## Saved project run

- Directory: `build/asic_runs/20261014_192049_538620/`.
- Partial archive: `build/asic_runs/20261014_192049_538620.zip`.
- Stopped in stage 6, Yosys synthesis. No final routed layout or signoff result.
- The manifest says `ERROR` because the runner received KeyboardInterrupt;
  the console ends with `Aborted!`. This was the requested stop, not a reported
  project timing/DRC/LVS failure.
- The 441 lint warnings were inspected on December 8: all are `TIMESCALEMOD`
  warnings for generated Sky130 cell blackboxes without timescales, compared
  with the RTL's explicit timescale. No other warning class occurs in that
  lint log. Checkers remain enabled.
- An earlier launcher-only failure is retained as
  `build/asic_runs/20261014_192029_439508.zip`. Its unsupported `--tag` option was
  corrected to `--run-tag` in the current runner.

The runner also now records the actual PDK path from `resolved.json`, checks
the pinned PDK revision, and obtains Netgen's version from its startup banner.
The 15 runner/metrics tests passed before the final launcher-option correction;
the corrected launcher successfully started the real flow.

## Resume

The earlier repair launcher is `build/asic_tools/run_closure_repair.sh`.
It targets the saved `20261210_closure_repair_r1` directory and must not be
rerun or overwritten. The stage-11 continuation above preserves the recorded
flow and overlay settings.
The complete baseline is archived separately and must be retained.

The December 9 post-route continuation was launched with:

```sh
bash /mnt/c/systolicforge-npu/build/asic_tools/resume_routed_flow.sh
```

That launcher selects `20261209_cts_resume` as its parent and
`20261209_signoff_resume` as its new output. Do not relaunch it while the run
is active or reuse its output directory. The runner now selects completed
routing before placement, preserving the parent ZIP and embedded ancestors.

For reference, the December 9 placement-continuation command was:

```sh
cd "$HOME/.local/share/systolicforge/openlane2-2.3.10"
/nix/store/d3l73n8jwq4qb7snw9rbj5f9mh64fyml-devshell-dir/entrypoint -- \
  python3 /mnt/c/systolicforge-npu/scripts/run_openlane.py \
  --resume-from /mnt/c/systolicforge-npu/build/asic_runs/20261208_sdcfix
```

Installed tools and the PDK remain cached; another installation is not needed.
The ordinary `nix-shell --max-jobs 1 --cores 2 --run 'python3
/mnt/c/systolicforge-npu/scripts/run_openlane.py'` entry point is also supported,
but its metadata refresh stalled on December 8. The cached entrypoint above
uses the same installed binaries; the runner still verifies the pinned
OpenLane version/commit and PDK. The local `build/asic_tools/resume_flow.sh`
must use a fresh output directory; never overwrite the saved run/archive.

The runner always creates a new output directory. With `--resume-from`, it
reads the completed placement/routing state and its artifacts from the immutable
parent ZIP, verifies matching RTL/SDC/configuration and tool/PDK pins, rewrites
artifact paths into the new checkpoint directory, retains the parent ZIP,
and passes explicit `--from <next-step> --with-initial-state ...` options.
Omitting `--resume-from` starts the full flow from RTL.

Review resulting logs, fix actual flow issues, and complete the remaining flow.
Then review extracted setup/hold timing, constraints, electrical checks,
antenna, routing/Magic/KLayout DRC, LVS, GDS/SPEF, area and power assumptions
before archiving qualified results or completing roadmap step 6.

Scope remains the 8×8 array plus indexed wrapper, excluding the full NPU/DMA/
scratchpads. Step 5 board validation remains pending hardware access. Preserve
the unrelated user document `docs/SystolicForge_Vivado_Synthesis_and_Closure_Guide.docx`.
