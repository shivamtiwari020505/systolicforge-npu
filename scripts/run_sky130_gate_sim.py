#!/usr/bin/env python3
"""Check an explicit Sky130 mapped netlist with the ASIC wrapper regression.

This is zero-delay functional simulation, not SDF timing simulation or formal
equivalence. Extracted STA from the physical flow supplies timing evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path, help="explicit OpenLane run containing resolved.json")
    parser.add_argument("--netlist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_root = args.run_root.resolve()
    netlist = args.netlist.resolve()
    if not netlist.is_relative_to(run_root):
        parser.error("netlist must belong to the specified run")
    resolved = json.loads((run_root / "resolved.json").read_text())
    if resolved["DESIGN_NAME"] != "systolic_array_pd_top":
        parser.error("this regression targets systolic_array_pd_top")
    if resolved["PDK"] != "sky130A" or resolved["STD_CELL_LIBRARY"] != "sky130_fd_sc_hd":
        parser.error("this regression requires sky130A / sky130_fd_sc_hd")
    library = Path(resolved["PDK_ROOT"]) / resolved["PDK"] / "libs.ref/sky130_fd_sc_hd/verilog"
    sources = [netlist, REPO_ROOT / "tb/tb_systolic_array_pd_top.sv",
               library / "primitives.v", library / "sky130_fd_sc_hd.v"]
    for path in sources:
        if not path.is_file() or path.stat().st_size == 0:
            parser.error(f"missing or empty input: {path}")
    for tool in ("iverilog", "vvp"):
        if not shutil.which(tool):
            parser.error(f"{tool} is not on PATH; enter the pinned tool environment")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    inputs = output / "inputs"
    inputs.mkdir()
    manifest = {
        "outcome": "ERROR", "scope": "zero-delay mapped-netlist functional regression; no SDF",
        "run_root": str(run_root), "netlist": str(netlist),
        "pdk_directory": str(library), "inputs": {}, "commands": [],
        "iverilog_executable": shutil.which("iverilog"),
        "vvp_executable": shutil.which("vvp"),
    }
    try:
        for path in [*sources, Path(__file__).resolve()]:
            destination = inputs / path.name
            shutil.copyfile(path, destination)
            manifest["inputs"][path.name] = {
                "source": str(path), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            }
        commands = [
            ("tool_version", ["iverilog", "-V"]),
            ("compile", ["iverilog", "-g2012", "-DFUNCTIONAL", "-DUNIT_DELAY=",
                         "-s", "tb_systolic_array_pd_top",
                         "-o", "gate.vvp", "inputs/primitives.v", "inputs/sky130_fd_sc_hd.v",
                         "inputs/" + netlist.name, "inputs/tb_systolic_array_pd_top.sv"]),
            ("simulate", ["vvp", "gate.vvp"]),
        ]
        for stage, command in commands:
            record = {"stage": stage, "argv": command}
            manifest["commands"].append(record)
            with (output / f"{stage}.log").open("w") as log:
                result = subprocess.run(command, cwd=output, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=180)
            record["exit_code"] = result.returncode
            if result.returncode:
                manifest["outcome"] = "FAIL"
                print(f"FAIL: {stage}; see {output / (stage + '.log')}")
                return 1
        simulation = (output / "simulate.log").read_text()
        if "PASS: ASIC wrapper checked 24 signed/zero/boundary results and reset recovery" not in simulation:
            raise RuntimeError("simulation did not report the expected completed checks")
        manifest["outcome"] = "PASS"
        print(simulation, end="")
        print(f"Saved zero-delay gate regression evidence: {output}")
        return 0
    finally:
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
