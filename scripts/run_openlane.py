#!/usr/bin/env python3
"""Run the array-only Sky130 flow in a prepared OpenLane environment and retain evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from scripts.collect_openlane_metrics import collect_report  # noqa: E402

OPENLANE_VERSION = "2.3.10"
OPENLANE_COMMIT = "b89f7866fd3d19da470220baf89d0e7804962941"
OPEN_PDKS_COMMIT = "0fe599b2afb6708d281543108caf8310912f54af"
INPUTS = (
    "rtl/systolic_pe.sv", "rtl/systolic_array.sv", "pd/systolic_array_pd_top.sv",
    "pd/constraints.sdc", "pd/signoff.sdc", "pd/openlane/config.json",
    "scripts/run_openlane.py", "scripts/collect_openlane_metrics.py",
    "scripts/openlane_routed_repair.py", "pd/openlane/routed_antenna_repair.tcl",
    "pd/openlane/closure_overrides.json",
)


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def command_info(command: list[str], cwd: Path) -> dict:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=30)
        return {"command": command, "exit_code": result.returncode,
                "output": result.stdout + result.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": command, "error": str(exc)}


def prepare_resume(parent: Path, output: Path, source_hashes: dict) -> dict:
    """Restore a completed placement/routing checkpoint from immutable evidence."""
    archive = Path(str(parent) + ".zip")
    if not archive.is_file():
        raise FileNotFoundError(f"missing parent evidence archive: {archive}")
    with zipfile.ZipFile(archive) as saved:
        prefix = parent.name + "/"
        parent_manifest = json.loads(saved.read(prefix + "run_manifest.json"))
        parent_command = parent_manifest.get("command", [])
        custom_flow = ("--flow" in parent_command and
                       parent_command[parent_command.index("--flow") + 1] == "ClassicWithRoutedAntennaRepair")
        inherited_overlay = parent_manifest.get("closure_overrides")
        if inherited_overlay is not None and not custom_flow:
            raise RuntimeError("closure checkpoint is missing its custom flow")
        required_inputs = list(INPUTS[:6])
        if custom_flow:
            required_inputs.extend(("scripts/openlane_routed_repair.py", "pd/openlane/routed_antenna_repair.tcl"))
        if inherited_overlay is not None:
            overlay_name = "pd/openlane/closure_overrides.json"
            required_inputs.append(overlay_name)
            if inherited_overlay != json.loads(saved.read(prefix + "inputs/" + overlay_name)):
                raise RuntimeError("archived closure settings differ from the parent manifest")
        for name in required_inputs:
            if source_hashes[name] != parent_manifest["source_sha256"].get(name):
                if name == "pd/openlane/routed_antenna_repair.tcl":
                    # Older repair runs emitted the two counts as strings.
                    archived_script = saved.read(prefix + "inputs/" + name)
                    typed_script = archived_script.replace(b"utl::metric route__", b"utl::metric_int route__")
                    if hashlib.sha256(typed_script).hexdigest() == source_hashes[name]:
                        continue
                raise RuntimeError(f"cannot reuse checkpoint after input changed: {name}")
        for name, expected in (("expected_openlane_commit", OPENLANE_COMMIT),
                               ("expected_open_pdks_commit", OPEN_PDKS_COMMIT)):
            if parent_manifest.get(name) != expected:
                raise RuntimeError(f"checkpoint has incompatible {name}")
        # A continuation renumbers its stage directories. Search only this run's
        # completed states, excluding nested parent/checkpoint evidence. Prefer
        # the routed state so a resume cannot accidentally repeat CTS/routing.
        run_relative = Path("inputs/pd/openlane/runs/array")
        states = [Path(name[len(prefix):]) for name in saved.namelist()
                  if name.startswith(prefix) and name.endswith("/state_out.json")]
        for suffix, from_step in (
            ("-openroad-checkantennas-1", "Checker.TrDRC"),
            ("-odb-removeroutingobstructions", "OpenROAD.CheckAntennas-1"),
            ("-openroad-stamidpnr-3", "OpenROAD.DetailedRouting"),
            ("-openroad-detailedplacement", "OpenROAD.CTS"),
        ):
            if from_step == "Checker.TrDRC" and not custom_flow:
                continue
            candidates = [path for path in states
                          if path.parent.parent == run_relative
                          and path.parent.name.endswith(suffix)
                          and path.parent.name.split("-", 1)[0].isdigit()]
            if candidates:
                state_relative = max(candidates, key=lambda path: int(path.parent.name.split("-", 1)[0]))
                break
        else:
            raise RuntimeError("archive has no completed supported placement/routing checkpoint")
        state_bytes = saved.read(prefix + state_relative.as_posix())
        state = json.loads(state_bytes)
        converted_metrics = {}
        if from_step == "Checker.TrDRC":
            count = state["metrics"]["route__drc_errors"]
            if isinstance(count, str):
                if not count.isascii() or not count.isdecimal():
                    raise ValueError(f"invalid archived route DRC count: {count!r}")
                state["metrics"]["route__drc_errors"] = int(count)
                converted_metrics["route__drc_errors"] = {"archived": count, "restored": int(count)}
        artifact_hashes = {}

        def materialize(value):
            if isinstance(value, dict):
                return {key: materialize(item) for key, item in value.items()}
            if isinstance(value, list):
                return [materialize(item) for item in value]
            if value is None:
                return None
            relative = Path(value).relative_to(parent)
            if ".." in relative.parts:
                raise ValueError(f"checkpoint artifact escapes parent directory: {value}")
            destination = output / "checkpoint" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with saved.open(prefix + relative.as_posix()) as src, destination.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            artifact_hashes[relative.as_posix()] = hashlib.sha256(destination.read_bytes()).hexdigest()
            return str(destination)

        resumed = {key: value if key == "metrics" else materialize(value)
                   for key, value in state.items()}
    (output / "original_state.json").write_bytes(state_bytes)
    initial_state = output / "initial_state.json"
    write_json(initial_state, resumed)
    # Include the complete earlier-stage provenance in the continuation archive.
    parent_copy = output / "parent_evidence.zip"
    shutil.copyfile(archive, parent_copy)
    with parent_copy.open("rb") as src:
        parent_sha256 = hashlib.file_digest(src, "sha256").hexdigest()
    return {
        "parent_directory": str(parent), "parent_archive_sha256": parent_sha256,
        "parent_archive": str(parent_copy),
        "last_completed_stage": int(state_relative.parent.name.split("-", 1)[0]),
        "checkpoint_state": state_relative.as_posix(),
        "from_step": from_step, "initial_state": str(initial_state),
        "custom_flow": custom_flow, "inherited_closure_overrides": inherited_overlay,
        "original_state_sha256": hashlib.sha256(state_bytes).hexdigest(),
        "converted_metrics": converted_metrics,
        "checkpoint_artifact_sha256": artifact_hashes,
    }


def run_flow(output: Path, pdk_root: Path, toolchain: Path, jobs: int = 2,
             resume_from: Path | None = None, repair_routed_antennas: bool = False,
             closure_repair: bool = False) -> int:
    if jobs < 1:
        raise ValueError("jobs must be positive")
    if repair_routed_antennas and resume_from is None:
        raise ValueError("routed antenna repair requires --resume-from a routed checkpoint")
    if closure_repair and (resume_from is None or repair_routed_antennas):
        raise ValueError("closure repair requires a placement parent and cannot combine with routed-only repair")
    if not shutil.which("openlane"):
        raise RuntimeError("openlane is not on PATH; enter the pinned Nix shell first")
    if Path(str(output) + ".zip").exists():
        raise FileExistsError(f"evidence archive already exists for {output}")
    # Never modify or overwrite an earlier evidence directory.
    output.mkdir(parents=True, exist_ok=False)
    manifest: dict = {
        "outcome": "ERROR", "started_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "8x8 INT8/INT32 array plus indexed wrapper; no NPU/DMA/SRAM",
        "clock_target_ns": 20.0, "pdk": "sky130A", "scl": "sky130_fd_sc_hd",
        "power_activity": "default tool assumptions; not silicon-measured",
        "expected_openlane_version": OPENLANE_VERSION,
        "expected_openlane_commit": OPENLANE_COMMIT,
        "expected_open_pdks_commit": OPEN_PDKS_COMMIT,
        "git": command_info(["git", "rev-parse", "HEAD"], REPO_ROOT),
        "git_status": command_info(["git", "status", "--short"], REPO_ROOT),
        "source_sha256": {}, "tool_versions": {},
    }
    try:
        snapshot = output / "inputs"
        for name in INPUTS:
            destination = snapshot / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
            manifest["source_sha256"][name] = hashlib.sha256(destination.read_bytes()).hexdigest()
        revision = command_info(["git", "rev-parse", "HEAD"], toolchain)
        manifest["toolchain_git"] = revision
        if revision.get("exit_code") != 0 or revision["output"].strip() != OPENLANE_COMMIT:
            raise RuntimeError("toolchain checkout is not the pinned OpenLane 2.3.10 commit")
        tool_status = command_info(["git", "status", "--porcelain"], toolchain)
        if tool_status.get("exit_code") != 0 or tool_status["output"].strip():
            raise RuntimeError("toolchain checkout has local changes; restore a clean pinned checkout")
        shutil.copyfile(toolchain / "flake.lock", output / "toolchain_flake.lock")
        pdk_pin = toolchain / "openlane/open_pdks_rev"
        if pdk_pin.read_text(encoding="utf-8").strip() != OPEN_PDKS_COMMIT:
            raise RuntimeError("toolchain does not select the pinned Sky130 PDK revision")
        shutil.copyfile(pdk_pin, output / "open_pdks_rev")
        for command in (["openlane", "--bare-version"], ["openroad", "-version"],
                        ["sta", "-version"], ["verilator", "--version"],
                        ["yosys", "-V"], ["klayout", "-v"], ["magic", "--version"],
                        ["netgen", "-batch", "exit"]):
            manifest["tool_versions"][command[0]] = command_info(command, REPO_ROOT)
            manifest["tool_versions"][command[0]]["executable"] = shutil.which(command[0])
        version = manifest["tool_versions"]["openlane"]
        if version.get("exit_code") != 0 or version["output"].strip() != OPENLANE_VERSION:
            raise RuntimeError("active openlane executable is not version 2.3.10")
        pdk_root.mkdir(parents=True, exist_ok=True)
        run_root = snapshot / "pd/openlane/runs/array"
        command = [
            "openlane", "--flow", "Classic", "--pdk-root", str(pdk_root),
            "--pdk", "sky130A", "--scl", "sky130_fd_sc_hd", "--jobs", str(jobs),
            "--run-tag", "array", str(snapshot / "pd/openlane/config.json"),
        ]
        if resume_from is not None:
            manifest["continuation"] = prepare_resume(resume_from, output, manifest["source_sha256"])
            inherited_overlay = manifest["continuation"].get("inherited_closure_overrides")
            if repair_routed_antennas or closure_repair or manifest["continuation"].get("custom_flow"):
                next_step = manifest["continuation"]["from_step"]
                if repair_routed_antennas and next_step != "OpenROAD.CheckAntennas-1":
                    raise ValueError("routed antenna repair requires a completed routing checkpoint")
                if closure_repair and next_step != "OpenROAD.CTS":
                    raise ValueError("closure repair requires a completed placement checkpoint before CTS")
                if next_step == "OpenROAD.CheckAntennas-1":
                    manifest["continuation"]["from_step"] = "SystolicForge.RepairRoutedAntennas"
                if closure_repair or inherited_overlay is not None:
                    # Only post-placement optimization settings differ. The
                    # archived RTL, SDC and base configuration must still match.
                    overlay = snapshot / "pd/openlane/closure_overrides.json"
                    manifest["closure_overrides"] = json.loads(overlay.read_text())
                    command.append(str(overlay))
                command[command.index("--flow") + 1] = "ClassicWithRoutedAntennaRepair"
                command[:1] = [sys.executable, str(snapshot / "scripts/openlane_routed_repair.py")]
            # Append options: the custom flow uses a Python executable + script.
            command.extend(["--from", manifest["continuation"]["from_step"], "--with-initial-state",
                            manifest["continuation"]["initial_state"]])
        manifest["command"] = command
        manifest["run_root"] = str(run_root)
        write_json(output / "run_manifest.json", manifest)
        print(f"Running Sky130 array flow; live log: {output / 'console.log'}", flush=True)
        with (output / "console.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(command, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT)
        manifest["flow_exit_code"] = result.returncode
        # OpenLane fetches a version directly; it need not create an enabled-PDK
        # symlink in the cache root. Record the path actually used by the flow.
        resolved_path = run_root / "resolved.json"
        if resolved_path.is_file():
            resolved = json.loads(resolved_path.read_text(encoding="utf-8"))
            actual_pdk = (Path(resolved["PDK_ROOT"]) / resolved["PDK"]).resolve()
            manifest["pdk_resolved_directory"] = str(actual_pdk)
            if OPEN_PDKS_COMMIT not in actual_pdk.parts:
                raise RuntimeError("resolved flow configuration uses an unexpected PDK revision")
        if (run_root / "final/metrics.json").is_file():
            report = collect_report(run_root, output / "metrics.md")
            manifest["evidence_checks"] = report["assessment"]
        if result.returncode != 0:
            manifest["outcome"] = "FLOW_FAILED"
            return 1
        if (not manifest.get("pdk_resolved_directory")
                or manifest.get("evidence_checks", {}).get("status") != "REVIEW_READY"):
            manifest["outcome"] = "EVIDENCE_INCOMPLETE"
            return 1
        manifest["outcome"] = "REVIEW_READY"
        return 0
    except KeyboardInterrupt:
        manifest["outcome"] = "INTERRUPTED"
        manifest["error"] = "Interrupted before flow completion"
        return 130
    except Exception as exc:
        manifest["error"] = str(exc)
        raise
    finally:
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(output / "run_manifest.json", manifest)
        archive = shutil.make_archive(str(output), "zip", root_dir=output.parent, base_dir=output.name)
        print(f"Return this evidence archive (including failures): {archive}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resume-from", type=Path,
                        help="archived evidence directory; resume after placement, post-GRT timing or routing")
    parser.add_argument("--repair-routed-antennas", action="store_true",
                        help="repair antennas on the routed checkpoint, then run all remaining Classic checks")
    parser.add_argument("--closure-repair", action="store_true",
                        help="resume placement with recorded hold/electrical/antenna repair settings")
    # Keep tools and the many small PDK files on WSL's native Linux filesystem.
    # DrvFS can change executable bits and therefore invalidate Nix cache hashes.
    parser.add_argument("--pdk-root", type=Path,
                        default=Path.home() / ".cache/systolicforge/pdks")
    parser.add_argument("--toolchain", type=Path,
                        default=Path.home() / ".local/share/systolicforge/openlane2-2.3.10")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    output = (args.output or REPO_ROOT / "build/asic_runs" / stamp).resolve()
    try:
        return run_flow(output, args.pdk_root.resolve(), args.toolchain.resolve(), args.jobs,
                        args.resume_from.resolve() if args.resume_from else None,
                        args.repair_routed_antennas, args.closure_repair)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
