# Sky130 signoff evidence, December 11, 2026

Project author — Shivam Tiwari.

The 8?8 INT8/INT32 systolic array and indexed wrapper completed the academic
RTL-to-GDS flow at a 20 ns clock target. Extracted worst setup slack is
+2.855673 ns and hold slack is +0.188648 ns. Slew, capacitance, antenna,
router DRC, Magic DRC, KLayout DRC, LVS and GDS comparison counts are zero.
The routed netlist functional regression checked 24 results and reset recovery.

OpenLane 2.3.10 used the pinned Sky130 toolchain recorded in run_manifest.json.
The original run was interrupted during signoff. The independent continuation
recorded in signoff_manifest.json resumed from the saved XOR checkpoint and
finished with exit code 0. Its final metrics and reports are included here.
The original run manifest reflects the interrupted parent execution.
Gate simulation used zero delays. Timing evidence comes from extracted STA.

## Timing closure iterations

The December 9 baseline passed physical verification and required hold,
electrical and antenna repair. The archived repair sequence shows how
changes to buffering and timing margins affected extracted results.

| Run | Repair and observed result |
|---|---|
| R1 | Enabled stronger hold, electrical and antenna repair from placement. Subsequent routed antenna repair cleared antenna violations, while extracted electrical violations remained. |
| R2 | Used a 180 µm wire length limit and stronger electrical margins. Slew and capacitance violations reached zero, while worst setup slack was −2.431 ns. |
| R3 | Increased the wire length limit to 360 µm and the setup repair margin to 1 ns. Worst setup slack reached +4.133 ns, while three fast-corner hold endpoints failed with worst slack −0.042 ns. |
| R4 | Increased the post-global-route hold repair margin to 0.4 ns. Extracted worst setup and hold slacks reached +2.856 ns and +0.189 ns, with all final checks passing. |

The 20 ns clock target was retained throughout these repairs. The sequence
includes resumed signoff runs and a targeted buffering experiment, so four
named repair iterations describe the work more precisely than a total run count.

archive.json records the full local archive SHA-256 and the compact evidence
hashes. The full archive retains source snapshots, checkpoints, GDS, SPEF and
reports. See [repair history](../../../SKY130_CHECKPOINT.md).
