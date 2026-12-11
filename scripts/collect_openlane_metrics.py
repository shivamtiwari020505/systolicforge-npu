#!/usr/bin/env python3
"""Summarize one explicit OpenLane 2 run without treating partial results as signoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any


METRICS = {
    "Standard-cell area (um^2)": ("design__instance__area__stdcell", "design__instance__area"),
    "Core area (um^2)": ("design__core__area",),
    "Core utilization (raw)": ("design__instance__utilization",),
    "Setup worst slack (ns)": ("timing__setup__ws",),
    "Setup worst negative slack (ns)": ("timing__setup__wns",),
    "Setup TNS (ns)": ("timing__setup__tns",),
    "Setup failing endpoints": ("timing__setup_vio__count",),
    "Hold worst slack (ns)": ("timing__hold__ws",),
    "Hold TNS (ns)": ("timing__hold__tns",),
    "Hold failing endpoints": ("timing__hold_vio__count",),
    "Raw power scalar (W; corner not encoded)": ("power__total",),
    "Routing DRC errors": ("route__drc_errors",),
    "Magic DRC errors": ("magic__drc_error__count",),
    "KLayout DRC errors": ("klayout__drc_error__count",),
    "LVS errors": ("design__lvs_error__count",),
    "Disconnected critical pins": ("design__critical_disconnected_pin__count",),
    "Antenna violations": ("route__antenna_violation__count",),
    "Maximum capacitance violations": ("design__max_cap_violation__count",),
    "Maximum slew violations": ("design__max_slew_violation__count",),
    "Maximum fanout violations": ("design__max_fanout_violation__count",),
}


def select_metrics(run_root: Path, allow_intermediate: bool = False) -> Path:
    # A single run is required: never pick a different run by modification time.
    final = run_root / "final/metrics.json"
    if final.is_file():
        return final
    if not allow_intermediate:
        raise FileNotFoundError(
            f"no final/metrics.json in {run_root}; select one completed run, "
            "or use --allow-intermediate for explicitly unqualified diagnostics"
        )
    candidates = list(run_root.rglob("metrics.json"))
    if not candidates:
        raise FileNotFoundError(f"no metrics.json below {run_root}")
    return max(candidates, key=lambda path: path.stat().st_mtime)


def first_present(metrics: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in metrics:
            return metrics[key]
    return "not reported"


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def assess_metrics(metrics: dict[str, Any], run_root: Path, final: bool) -> dict[str, Any]:
    """Fail closed on missing metrics; REVIEW_READY is not a signoff certificate."""
    missing: list[str] = []
    failures: list[str] = []
    if not final:
        missing.append("final snapshot (intermediate diagnostics only)")
    for base in (
        "timing__setup__ws", "timing__setup__tns", "timing__setup_vio__count",
        "timing__hold__ws", "timing__hold__tns", "timing__hold_vio__count",
        "route__drc_errors", "magic__drc_error__count", "klayout__drc_error__count",
        "design__lvs_error__count", "design__critical_disconnected_pin__count",
        "route__antenna_violation__count", "design__max_cap_violation__count",
        "design__max_slew_violation__count", "design__max_fanout_violation__count",
    ):
        values = {key: value for key, value in metrics.items()
                  if key == base or key.startswith(base + "__corner:")}
        if not values:
            missing.append(base)
        # Check ALL reported corners, even if an aggregate contradicts them.
        for key, value in values.items():
            number = _number(value)
            if number is None:
                missing.append(f"{key} is not finite numeric data")
            elif base.endswith("__ws"):
                if number < 0:
                    failures.append(f"{key}={value}")
            elif number != 0:
                failures.append(f"{key}={value}")
        if (base in ("timing__setup__ws", "timing__hold__ws")
                or base.startswith("design__max_")) and not any(
            key.startswith(base + "__corner:") for key in values
        ):
            missing.append(f"{base} corner identity")
    for kind, extension in (("gds", ".gds"), ("spef", ".spef")):
        artifacts = list((run_root / "final" / kind).rglob("*"))
        if not any(path.is_file() and extension in path.suffixes and path.stat().st_size > 0
                   for path in artifacts):
            missing.append(f"non-empty final {kind} artifact")
    for key in ("design__instance__area", "power__total"):
        value = _number(metrics.get(key))
        if value is None or value < 0:
            missing.append(key)
    return {
        "status": "FAIL" if failures else "INCOMPLETE" if missing else "REVIEW_READY",
        "failures": failures,
        "missing": missing,
    }


def collect_report(run_root: Path, output: Path, allow_intermediate: bool = False) -> dict[str, Any]:
    metrics_path = select_metrics(run_root, allow_intermediate)
    metrics_bytes = metrics_path.read_bytes()
    metrics = json.loads(metrics_bytes, parse_constant=str)
    if not isinstance(metrics, dict):
        raise ValueError("metrics.json must contain an object")
    is_final = metrics_path == run_root / "final/metrics.json"
    assessment = assess_metrics(metrics, run_root, is_final)
    report = {
        "scope": "systolic_array_pd_top: 8x8 compute array plus indexed wrapper, not full NPU",
        "source": str(metrics_path),
        "source_sha256": hashlib.sha256(metrics_bytes).hexdigest(),
        "snapshot": "final" if is_final else "INTERMEDIATE",
        "assessment": assessment,
        "metrics": metrics,
    }
    lines = [
        "# Sky130 array implementation metrics", "",
        f"Scope: {report['scope']}", "",
        f"Source: `{metrics_path}` ({report['snapshot']} snapshot)", "",
        f"Evidence checks: **{assessment['status']}**", "",
        "REVIEW_READY only means the numeric/artifact checks below passed. It does not",
        "prove a full flow completed, provenance is correct, all paths are constrained,",
        "or all signoff checks passed. Review the flow exit status, tool/PDK revisions,",
        "post-route STA, DRC/LVS reports and activity assumptions before publishing.", "",
        "Power is a tool estimate, not measured silicon power. Pinned OpenLane 2.3.10",
        "merges unqualified power metric keys from its corner runs. The raw scalar",
        "does not identify a worst corner; use the per-corner power.rpt reports.", "",
        "| Metric | Value |", "|---|---:|",
    ]
    for label, keys in METRICS.items():
        lines.append(f"| {label} | {first_present(metrics, keys)} |")
    lines.extend(["", "## Per-corner timing and electrical checks", "",
                  "| Metric key | Value |", "|---|---:|"])
    for key, value in sorted(metrics.items()):
        if key.startswith(("timing__", "design__max_")) and "__corner:" in key:
            lines.append(f"| `{key}` | {value} |")
    for title, key in (("Failing checks", "failures"), ("Missing evidence", "missing")):
        if assessment[key]:
            lines.extend(["", f"## {title}", ""])
            lines.extend(f"- {item}" for item in assessment[key])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path, help="one explicit OpenLane run directory")
    parser.add_argument("-o", "--output", type=Path, default=Path("build/asic_metrics.md"))
    parser.add_argument("--allow-intermediate", action="store_true", help="diagnostics only, never qualified")
    parser.add_argument("--require-clean", action="store_true", help="exit nonzero for failed/missing evidence")
    args = parser.parse_args()
    try:
        report = collect_report(args.run_root, args.output, args.allow_intermediate)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}")
        return 2
    status = report["assessment"]["status"]
    print(f"{status}: wrote {args.output} and {args.output.with_suffix('.json')}")
    return 1 if args.require_clean and status != "REVIEW_READY" else 0


if __name__ == "__main__":
    raise SystemExit(main())
