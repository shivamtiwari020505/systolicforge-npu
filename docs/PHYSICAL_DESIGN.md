# Sky130 physical design

Step 6 is complete for the 8?8 array and indexed wrapper at 20 ns.
The [December 11 evidence](evidence/sky130/2026-12-11/README.md) records
extracted worst setup slack +2.856 ns and hold slack +0.189 ns, with clean
slew, capacitance, antenna, Magic/KLayout DRC, LVS and GDS comparison.
The routed netlist functional regression passed. Physical FPGA board validation
still awaits board access. The [repair history](SKY130_CHECKPOINT.md) records
earlier failures and the final signoff continuation.

The physical-design target is the default 8×8 compute core behind
`systolic_array_pd_top`.
Scratchpad SRAMs are not flattened into standard-cell registers for this pass;
a production mini-NPU floorplan should replace them with characterized SRAM
macros and integrate those LEFs/GDS/liberty views.

The raw array has hundreds of flattened weight and result signals. Treating all
of those as die-edge pins would distort floorplanning and can make pin placement
fail. The PD wrapper uses indexed weight/activation writes and a selected result
read, while leaving the PE array and its cycle timing unchanged. Reported area
therefore includes the small staging-register and access-mux overhead.

Two entry points are supplied:

- `pd/openlane/config.json` for OpenLane 2;
- `pd/openroad/config.mk` for OpenROAD-flow-scripts on `sky130hd`.

Both use a 20 ns target clock (50 MHz), 30–35% initial core utilization, and the
same SDC. The conservative density leaves routing room for the array's local
east/south interconnect.

The wrapper and array use synchronous active-low reset. All data/control inputs,
including reset, have explicit max/min input delays; outputs have max/min
delays and a 0.05 pF load. The 2.0/0.2 ns boundary delays, 0.1 ns input slew,
and 0.25 ns clock uncertainty are declared integration assumptions, not board
measurements. OpenLane signoff uses `pd/signoff.sdc` with propagated clocks.
The SDC uses Tcl list filtering supported by OpenSTA to exclude only `clk`
from input delays. The signoff SDC sources OpenLane's resolved `PNR_SDC_FILE`
environment variable; OpenSTA's line-by-line SDC evaluation does not reliably
provide the current filename through `info script`.

Before the physical flow, run the exact top's signed/zero/INT8-boundary checks:

```sh
make pd-preflight
```

This verifies 24 selected results, valid pulses, retained readback, reset
recovery and generic synthesis structure. It is **not** mapped Sky130 PPA,
post-route timing, DRC, or LVS evidence.

## OpenLane 2

The reproducible runner pins **OpenLane 2.3.10**, commit
`b89f7866fd3d19da470220baf89d0e7804962941`, and uses its `flake.lock` to identify
the tool dependencies. Its Open_PDKs revision is
`0fe599b2afb6708d281543108caf8310912f54af`, fetched through Volare.
Select `sky130A` and `sky130_fd_sc_hd` explicitly. Do not
substitute a current development branch or disable checkers to obtain a pass.

On Windows use WSL2 Ubuntu, not the Vivado CMD shell. Install Nix following the
[official OpenLane Windows instructions](https://openlane2.readthedocs.io/en/stable/getting_started/common/nix_installation/installation_win.html)
and enable the documented OpenLane binary cache. This is a separate ASIC
toolchain; Vivado cannot perform this Sky130 flow.

In **WSL Ubuntu**, prepare the pinned checkout once on the Linux filesystem:

```sh
mkdir -p "$HOME/.local/share/systolicforge"
git -c core.autocrlf=false clone --depth 1 --branch 2.3.10 \
  https://github.com/chipfoundry/openlane2.git \
  "$HOME/.local/share/systolicforge/openlane2-2.3.10"
```

If this checkout already exists, inspect its revision instead of cloning over it.
The checkout must be clean and at the pinned commit. Keep it outside `/mnt/c`:
the Windows mount can present ordinary files as executable, changing Nix hashes
and forcing large local tool builds. A Linux checkout preserves both LF endings
and Git file modes. Nix and this checkout are already prepared on the current
computer.

Enter the tool environment, run its smoke test once, and launch the project:

```sh
cd "$HOME/.local/share/systolicforge/openlane2-2.3.10"
nix-shell --max-jobs 1 --cores 2
openlane --smoke-test --pdk-root "$HOME/.cache/systolicforge/pdks" --jobs 2
cd /mnt/c/systolicforge-npu
python3 scripts/run_openlane.py
```

Use your actual repository path if different. Keep at least several GB free
for cached tools, PDKs and run data. The first launch downloads dependencies;
there is no guaranteed runtime. The runner limits worker processes and STA
threads to two as a conservative starting point for this computer.
The PDK cache defaults to `~/.cache/systolicforge/pdks` on Linux for faster
extraction and file access. `--toolchain` and `--pdk-root` override these paths;
project run outputs and evidence ZIPs still go into the repository's `build/`.

The runner snapshots and hashes the exact RTL, constraints and configuration,
checks the OpenLane version/revision, captures available tool versions and the
PDK revision path from the flow's resolved configuration, and runs the complete `Classic` flow from the
snapshot. It saves a timestamped directory and matching ZIP under
`build/asic_runs/`, including sources, resolved configuration, stage logs,
reports, final layout/parasitics, and the flow exit status. It retains failed
runs too. A new run never overwrites an existing directory/archive.

To continue an interrupted run after completed placement or routing, use
`python3 scripts/run_openlane.py --resume-from <evidence-directory>`. A saved
`Odb.RemoveRoutingObstructions` output resumes at the post-route
`OpenROAD.CheckAntennas-1` check; otherwise a completed detailed-placement
output resumes at `OpenROAD.CTS`. Stage directory numbers may differ in a
continuation. Only completed states directly in the selected run are eligible;
partial stages and nested ancestor checkpoints are excluded. The continuation
always uses a new directory. The parent ZIP supplies both the
checkpoint artifacts and earlier-stage evidence; its hash and the exact
continuation command are recorded. The runner rejects changes to RTL,
constraints or configuration and mismatched tool/PDK pins before reusing
the checkpoint. It does not treat partially written stages as checkpoints.

When a completed post-route antenna check reports violations, the optional
`--repair-routed-antennas` continuation inserts a repair step immediately before
that check. It requires a routed, pre-filler checkpoint. The pinned OpenROAD
engine inserts protective diodes and reroutes, with up to three attempts; the
step fails if antenna or routing DRC violations remain. The complete original
Classic stage sequence is retained, including fresh parasitic extraction,
multi-corner timing, GDS comparison, Magic/KLayout DRC and LVS. Both custom
flow sources are hashed in the evidence snapshot. This option is not a waiver
of any signoff check, and its results must be reviewed separately from the
unmodified routing run.

For the hold/slew/capacitance failures observed in the December 9 extracted
results, `--closure-repair` instead resumes the original **placement** archive
at CTS. It applies the snapshotted `pd/openlane/closure_overrides.json` as a
second configuration file: 0.2 ns hold repair margins, enabled post-GRT design
and timing repair, 30% electrical repair margins, and stronger antenna repair.
It also explicitly checks every timing and electrical corner, rather than
relying on the PDK's narrower default checker selection.
The additional post-route antenna step also runs. These are optimizer settings;
the 20 ns target, SDC boundary budgets, RTL, and original floorplan remain
unchanged. The runner rejects this profile on an already-routed checkpoint.
Passing preflight checks does not establish that the repair achieves closure.

Progress is in the printed `console.log` path. `REVIEW_READY` means the
runner's required numeric/artifact checks passed, **not** that manual report
review or the academic milestone is complete. Do not infer ASIC frequency from
the target clock. No full-chip padframe, SRAM macros or manufactured silicon
are included in this array-only macro flow.

For an already-produced run, summarize only that explicit run's final snapshot:

```sh
python3 scripts/collect_openlane_metrics.py <run-directory> -o build/asic_metrics.md --require-clean
```

Review synthesis warnings, setup/hold timing, congestion, antenna repair, DRC,
LVS, total standard-cell area, utilization, and power. Do not publish a
frequency based only on the target clock; publish the achieved post-route slack
and corner.

Power uses vectorless activity propagation, with no workload VCD/SAIF. The
pinned OpenSTA revision (`b5f3a02b33b8ae1739ace8a329fde94434711dd6`) defaults
non-clock input activity to 0.1 transitions per clock period and duty to 0.5;
see its [power implementation](https://github.com/The-OpenROAD-Project/OpenSTA/blob/b5f3a02b33b8ae1739ace8a329fde94434711dd6/power/Power.cc).
These defaults include control/reset inputs and are not a measured workload.
Publish values from the individual post-route `power.rpt` files with the
corner identified. OpenLane 2.3.10 merges their unqualified power metric keys,
so the final JSON's `power__total` alone is not a worst-corner power result.

The collector does not select a newest intermediate file by default. It
separates worst slack from worst negative slack, includes hold and LVS data,
checks all reported timing/electrical corners and antenna violations, and
treats missing/non-finite data as incomplete. `--allow-intermediate` is only for explicitly unqualified
diagnostics. A final snapshot can also come from a shortened flow, so retain
the full command, exit status, per-stage reports and constraints review.

Run the wrapper regression on an explicit mapped netlist in the same pinned
tool environment (substitute the selected run and actual netlist paths):

```sh
python3 scripts/run_sky130_gate_sim.py <run-directory> \
  --netlist <run-directory>/final/nl/systolic_array_pd_top.nl.v \
  --output build/asic_validation/<unique-validation-name>
```

The script uses the selected run's resolved PDK and preserves the netlist,
testbench, cell models, hashes, simulator version, commands and logs. It checks
24 signed/zero/INT8-boundary outputs, valid pulses, retained results and reset
recovery. This is zero-delay gate simulation, not formal equivalence or an
SDF timing simulation; timing evidence comes from extracted multi-corner STA.
The output directory must be new so previous evidence cannot be overwritten.

## OpenROAD-flow-scripts

```sh
make -C "$ORFS_ROOT/flow" \
  DESIGN_CONFIG="$PWD/pd/openroad/config.mk"
```

The exact results depend on tool commit, PDK revision, liberty corner, activity
assumptions, and routing settings. Preserve those versions with any reported
number.

## Portfolio evidence checklist

After a successful run, retain:

- synthesis cell count and mapped arithmetic cells;
- post-route die/core area and utilization;
- clock period, worst setup slack, total negative slack, and failing endpoints;
- total power with the activity assumption stated;
- congestion and DRC/LVS summaries;
- a floorplan/routed-layout screenshot;
- the exact OpenLane/OpenROAD and PDK revisions.

This repository does not contain invented PPA numbers. `pd/metrics.md` should be
generated from a real run and committed only together with its provenance.

After reviewing the complete run, archive its ZIP, checksums, raw reports and
assessment under `docs/evidence/asic/<date>/` and link that record from the
roadmap. Require non-negative extracted setup/hold slack, no failing endpoints,
no unconstrained functional paths, clean routing/Magic/KLayout DRC and LVS,
reviewed antenna/connectivity results, and a non-empty GDS/SPEF. Record every
tool/PDK revision and power-activity/corner assumption. Step 6 remains in
progress until this evidence is actually obtained and reviewed; step 5 board
validation remains independently pending.
