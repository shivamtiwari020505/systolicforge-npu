# Sky130 Implementation and Timing Closure

Shivam Tiwari

SystolicForge's academic ASIC implementation covers an 8×8 systolic array
with signed INT8 inputs, INT32 accumulation and an indexed wrapper.
The design completed RTL-to-GDS implementation using OpenLane 2.3.10,
OpenROAD and the Sky130 high-density standard-cell library at a 20 ns
clock target. The final extracted worst setup and hold slacks are
+2.856 ns and +0.189 ns.

## Initial implementation

The December 9 baseline generated GDS and passed Magic DRC, KLayout DRC,
Netgen LVS and the Magic/KLayout GDS comparison. Extracted timing still
failed hold, slew and capacitance checks, and antenna violations remained.
This established that layout connectivity and geometry checks could pass
while the implementation still required timing and electrical repair.

The wrapper uses synchronous reset and explicit input/output timing budgets.
Reset paths therefore participate in timing analysis. The closure work retained
the 20 ns clock target and all final corner checks.

## Routed antenna repair

The first closure repair resumed from saved placement with stronger hold,
electrical and antenna repair settings. The run was paused and resumed
from a saved post-global-route checkpoint. Detailed routing and the subsequent
antenna repair reached zero router DRC and antenna violations.

The flow then stopped because the repair script recorded the DRC count as a
string. The Tcl metric writer was corrected to emit integer counts. Signoff
continued from the completed antenna checkpoint, with the original state and
the conversion retained as provenance. Extracted slew and capacitance still
needed repair.

## Targeted buffer experiment

Inspection of the routed netlist traced net32 to the input32 driver and its
receivers. A local buffer was added between net32 and two selected receiver
pins, creating slew_pilot_branch. The new buffer's supply pins were connected,
and the design was legalized before rerouting.

The first routing attempt failed with disconnected routing guides. Investigation
found that legalization had flipped 19,681 existing cell orientations. The
successful retry restored those orientations and retained the new buffer and
receiver connections. Router DRC and antenna checks then passed, and a routed
DEF comparison identified one changed existing net and one new branch.

At the slow corner with maximum parasitics, the two receiver transitions fell
from approximately 2.10 ns to 0.117 ns. The buffer input still reached
2.095 ns. Across the design, 1,482 slew and eight capacitance violations
remained. The experiment demonstrated local improvement and showed that
the broader driver and wire loading required further repair.

## Electrical and setup repair

The pre-pilot report mapped 1,484 failing pins to 32 nets. R2 applied
post-global-route wire repair with a 180 µm length limit, a 55% slew margin
and a 50% capacitance margin. Extracted slew and capacitance violations
reached zero, and hold passed. Worst setup slack was −2.431 ns.

Inspection of the worst setup path found synchronous rst_n feeding a register
through multiple hold and wire repair buffers. R3 increased the wire length
limit to 360 µm and the post-global-route setup repair margin to 1 ns.
Its extracted worst setup slack improved to +4.133 ns. Three endpoints in
the fast corner with maximum parasitics still failed hold, with worst slack
−0.042 ns. This required another repair even though setup and electrical
checks passed.

## Final hold repair and signoff

R4 retained the 360 µm wire limit and increased the post-global-route hold
repair margin from 0.2 ns to 0.4 ns. Extracted analysis then passed with
worst setup slack +2.856 ns and worst hold slack +0.189 ns. This iteration
traded some setup slack for additional hold margin.

The signoff continuation resumed from the saved GDS comparison checkpoint
and completed with exit code 0. The final results are recorded below.

| Check | Final result |
|---|---|
| Clock target | 20 ns, equivalent to 50 MHz |
| Extracted setup | +2.855673 ns worst slack |
| Extracted hold | +0.188648 ns worst slack |
| Slew and capacitance | Zero violations |
| Antenna | Zero violating nets and pins |
| Router, Magic and KLayout DRC | Zero final violations |
| Netgen LVS | Zero errors |
| Magic/KLayout GDS comparison | Zero differences |
| Routed netlist functional simulation | 24 result checks and reset recovery passed |

The functional simulation used zero delays. Timing results come from
extracted static timing analysis across the configured nine corners.
These implementation results cover the array and indexed wrapper.
Full-NPU control, DMA and SRAM integration remain outside this ASIC result.

## Reproducibility and evidence

Four named repair iterations, checkpoint continuations and the targeted
buffer experiment contributed to closure. Source snapshots, pinned tool and
PDK revisions, constraints, logs and physical views were retained in run archives.
The original interrupted R4 manifest and the successful signoff continuation
manifest are both retained, so their execution outcomes can be distinguished.

The final archive is
`build/asic_runs/20261211_hold_repair_r4_autosave_1796977141.zip`.
Its SHA-256 and compact report hashes are recorded in the evidence directory.
Older extracted run directories were removed only after their files matched
their retained ZIP archives by size and CRC.

The compact reports and manifests are available in the
[December 11 evidence](evidence/sky130/2026-12-11/README.md).
Detailed checkpoint paths and the earlier experimental results are retained
in the [checkpoint record](SKY130_CHECKPOINT.md).
