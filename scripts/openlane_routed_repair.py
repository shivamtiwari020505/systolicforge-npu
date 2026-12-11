#!/usr/bin/env python3
"""Pinned Classic flow with an additional antenna repair before post-route checks.

Invoked by run_openlane.py, which snapshots this file and the companion Tcl.
All original Classic checks and signoff stages remain enabled.
"""

from pathlib import Path

from openlane.flows import Flow
from openlane.flows.classic import Classic
from openlane.steps import Step
from openlane.steps.openroad import DetailedRouting, GlobalRouting


@Step.factory.register()
class RepairRoutedAntennas(DetailedRouting):
    id = "SystolicForge.RepairRoutedAntennas"
    name = "Repair Antennas After Detailed Routing"
    config_vars = list({variable.name: variable for variable in
                        [*GlobalRouting.config_vars, *DetailedRouting.config_vars]}.values())

    def get_script_path(self):
        return str(Path(__file__).resolve().parents[1] / "pd/openlane/routed_antenna_repair.tcl")


@Flow.factory.register()
class ClassicWithRoutedAntennaRepair(Classic):
    Steps = Classic.Steps.copy()
    # Keep both original antenna checks (and therefore their original IDs).
    Steps.insert(next(index for index, step in enumerate(Steps)
                      if step.id == "OpenROAD.CheckAntennas-1"),
                 RepairRoutedAntennas)


if __name__ == "__main__":
    # CLI choices are captured at import time, after custom flow registration.
    from openlane.__main__ import cli
    cli()
