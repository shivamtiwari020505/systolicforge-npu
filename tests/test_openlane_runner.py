"""Mocked runner tests; no real physical-design flow is invoked."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.run_openlane import INPUTS, OPENLANE_COMMIT, OPEN_PDKS_COMMIT, prepare_resume, run_flow


class OpenLaneRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "run"
        self.toolchain = self.root / "tools"
        self.toolchain.mkdir()
        (self.toolchain / "flake.lock").write_text("{}")
        (self.toolchain / "openlane").mkdir()
        (self.toolchain / "openlane/open_pdks_rev").write_text(OPEN_PDKS_COMMIT)

    def tool_info(self, command, cwd):
        output = ""
        if command[:2] == ["git", "rev-parse"]:
            output = OPENLANE_COMMIT if cwd == self.toolchain else "project revision"
        elif command[0] == "openlane":
            output = "2.3.10"
        return {"command": command, "exit_code": 0, "output": output}

    def test_missing_toolchain_does_not_create_run(self):
        with patch("scripts.run_openlane.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Nix shell"):
                run_flow(self.output, self.root / "pdk", self.toolchain)
        self.assertFalse(self.output.exists())

    def test_flow_failure_still_packages_sources_and_console(self):
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.subprocess.run", return_value=SimpleNamespace(returncode=1)) as invoke:
            self.assertEqual(run_flow(self.output, self.root / "pdk", self.toolchain), 1)
        report = json.loads((self.output / "run_manifest.json").read_text())
        self.assertEqual(report["outcome"], "FLOW_FAILED")
        self.assertEqual(report["flow_exit_code"], 1)
        self.assertEqual(len(report["source_sha256"]), 11)
        self.assertIn("--jobs", invoke.call_args.args[0])
        self.assertNotIn("--overwrite", invoke.call_args.args[0])
        with zipfile.ZipFile(self.output.with_suffix(".zip")) as archive:
            self.assertIn("run/console.log", archive.namelist())
            self.assertIn("run/inputs/pd/signoff.sdc", archive.namelist())

    def test_wrong_pin_is_error_not_a_qualified_run(self):
        def wrong_pin(command, cwd):
            info = self.tool_info(command, cwd)
            if command[:2] == ["git", "rev-parse"] and cwd == self.toolchain:
                info["output"] = "wrong revision"
            return info
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=wrong_pin):
            with self.assertRaisesRegex(RuntimeError, "pinned"):
                run_flow(self.output, self.root / "pdk", self.toolchain)
        report = json.loads((self.output / "run_manifest.json").read_text())
        self.assertEqual(report["outcome"], "ERROR")
        self.assertTrue(self.output.with_suffix(".zip").is_file())

    def test_exit_zero_without_final_evidence_is_incomplete(self):
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.subprocess.run", return_value=SimpleNamespace(returncode=0)):
            self.assertEqual(run_flow(self.output, self.root / "pdk", self.toolchain), 1)
        report = json.loads((self.output / "run_manifest.json").read_text())
        self.assertEqual(report["outcome"], "EVIDENCE_INCOMPLETE")

    def test_prior_archive_is_not_overwritten(self):
        archive = self.output.with_suffix(".zip")
        archive.write_bytes(b"keep this evidence")
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"):
            with self.assertRaises(FileExistsError):
                run_flow(self.output, self.root / "pdk", self.toolchain)
        self.assertEqual(archive.read_bytes(), b"keep this evidence")
        self.assertFalse(self.output.exists())

    def test_records_pdk_from_actual_flow_configuration(self):
        version_root = self.root / "pdk/volare/sky130/versions" / OPEN_PDKS_COMMIT

        def finish_flow(*args, **kwargs):
            run_root = self.output / "inputs/pd/openlane/runs/array"
            run_root.mkdir(parents=True)
            (run_root / "resolved.json").write_text(json.dumps({
                "PDK_ROOT": str(version_root), "PDK": "sky130A",
            }))
            return SimpleNamespace(returncode=1)

        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.subprocess.run", side_effect=finish_flow):
            self.assertEqual(run_flow(self.output, self.root / "pdk", self.toolchain), 1)
        report = json.loads((self.output / "run_manifest.json").read_text())
        self.assertEqual(report["pdk_resolved_directory"], str((version_root / "sky130A").resolve()))
        self.assertEqual((self.output / "open_pdks_rev").read_text(), OPEN_PDKS_COMMIT)

    def make_checkpoint(self):
        parent = self.root / "parent"
        hashes = {name: "saved-hash" for name in INPUTS[:6]}
        metadata = {"source_sha256": hashes, "expected_openlane_commit": OPENLANE_COMMIT,
                    "expected_open_pdks_commit": OPEN_PDKS_COMMIT}
        state = {"odb": str(parent / "placed.odb"), "nl": None,
                 "sdf": {"slow": str(parent / "slow.sdf")}, "metrics": {"count": 123}}
        with zipfile.ZipFile(parent.with_suffix(".zip"), "w") as saved:
            saved.writestr("parent/run_manifest.json", json.dumps(metadata))
            saved.writestr("parent/inputs/pd/openlane/runs/array/33-openroad-detailedplacement/state_out.json",
                           json.dumps(state))
            saved.writestr("parent/placed.odb", b"archived placement")
            saved.writestr("parent/slow.sdf", b"archived timing")
        return parent, hashes

    def test_resume_reads_archive_and_retains_parent_provenance(self):
        parent, hashes = self.make_checkpoint()
        parent.mkdir()
        (parent / "placed.odb").write_bytes(b"modified loose artifact")
        self.output.mkdir()
        report = prepare_resume(parent, self.output, hashes)
        state = json.loads(Path(report["initial_state"]).read_text())
        self.assertEqual(Path(state["odb"]).read_bytes(), b"archived placement")
        self.assertEqual(Path(state["sdf"]["slow"]).read_bytes(), b"archived timing")
        self.assertEqual(state["metrics"], {"count": 123})
        self.assertEqual(report["from_step"], "OpenROAD.CTS")
        self.assertEqual((self.output / "parent_evidence.zip").read_bytes(), parent.with_suffix(".zip").read_bytes())
        self.assertEqual((parent / "placed.odb").read_bytes(), b"modified loose artifact")

    def test_resume_rejects_changed_physical_inputs(self):
        parent, hashes = self.make_checkpoint()
        self.output.mkdir()
        for name in INPUTS[:6]:
            with self.subTest(name=name):
                with self.assertRaisesRegex(RuntimeError, "input changed"):
                    prepare_resume(parent, self.output, {**hashes, name: "changed"})

    def test_routed_checkpoint_preferred_and_nested_ancestry_retained(self):
        parent, hashes = self.make_checkpoint()
        relative = "inputs/pd/openlane/runs/array/11-odb-removeroutingobstructions/state_out.json"
        with zipfile.ZipFile(parent.with_suffix(".zip"), "a") as saved:
            saved.writestr("parent/" + relative, json.dumps({
                "odb": str(parent / "routed.odb"),
                "sdf": {"slow": str(parent / "checkpoint/slow.sdf")},
                "metrics": {"route__drc_errors": 0},
            }))
            saved.writestr("parent/routed.odb", b"archived routing")
            saved.writestr("parent/checkpoint/slow.sdf", b"inherited timing")
            saved.writestr("parent/parent_evidence.zip", b"earlier provenance")
        self.output.mkdir()
        report = prepare_resume(parent, self.output, hashes)
        self.assertEqual(report["from_step"], "OpenROAD.CheckAntennas-1")
        self.assertEqual(report["last_completed_stage"], 11)
        self.assertEqual(report["checkpoint_state"], relative)
        state = json.loads(Path(report["initial_state"]).read_text())
        self.assertEqual(Path(state["odb"]).read_bytes(), b"archived routing")
        self.assertEqual(Path(state["sdf"]["slow"]).read_bytes(), b"inherited timing")
        with zipfile.ZipFile(self.output / "parent_evidence.zip") as saved:
            self.assertEqual(saved.read("parent/parent_evidence.zip"), b"earlier provenance")

    def test_partial_routing_and_nested_checkpoints_are_not_selected(self):
        parent, hashes = self.make_checkpoint()
        with zipfile.ZipFile(parent.with_suffix(".zip"), "a") as saved:
            saved.writestr("parent/inputs/pd/openlane/runs/array/47-odb-removeroutingobstructions/state_in.json", "{}")
            saved.writestr("parent/checkpoint/inputs/pd/openlane/runs/array/47-odb-removeroutingobstructions/state_out.json", "{}")
        self.output.mkdir()
        report = prepare_resume(parent, self.output, hashes)
        self.assertEqual(report["from_step"], "OpenROAD.CTS")

    def test_checkpoint_with_artifact_outside_parent_is_rejected(self):
        parent, hashes = self.make_checkpoint()
        with zipfile.ZipFile(parent.with_suffix(".zip"), "a") as saved:
            saved.writestr("parent/inputs/pd/openlane/runs/array/47-odb-removeroutingobstructions/state_out.json",
                           json.dumps({"odb": str(parent / "../escaped.odb"), "metrics": {}}))
        self.output.mkdir()
        with self.assertRaisesRegex(ValueError, "escapes parent"):
            prepare_resume(parent, self.output, hashes)

    def test_runner_uses_selected_resume_step(self):
        continuation = {"from_step": "OpenROAD.CheckAntennas-1", "initial_state": "saved.json"}
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.prepare_resume", return_value=continuation), \
                patch("scripts.run_openlane.subprocess.run", return_value=SimpleNamespace(returncode=1)) as invoke:
            run_flow(self.output, self.root / "pdk", self.toolchain, resume_from=self.root / "parent")
        command = invoke.call_args.args[0]
        self.assertEqual(command[command.index("--from") + 1], "OpenROAD.CheckAntennas-1")
        self.assertEqual(command[command.index("--with-initial-state") + 1], "saved.json")

    def test_routed_repair_preserves_classic_checks_and_snapshots_repair_code(self):
        continuation = {"from_step": "OpenROAD.CheckAntennas-1", "initial_state": "saved.json"}
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.prepare_resume", return_value=continuation), \
                patch("scripts.run_openlane.subprocess.run", return_value=SimpleNamespace(returncode=1)) as invoke:
            run_flow(self.output, self.root / "pdk", self.toolchain,
                     resume_from=self.root / "parent", repair_routed_antennas=True)
        command = invoke.call_args.args[0]
        self.assertEqual(command[1], str(self.output / "inputs/scripts/openlane_routed_repair.py"))
        self.assertEqual(command[command.index("--flow") + 1], "ClassicWithRoutedAntennaRepair")
        self.assertEqual(command[command.index("--from") + 1], "SystolicForge.RepairRoutedAntennas")
        self.assertNotIn("--skip", command)
        self.assertTrue((self.output / "inputs/pd/openlane/routed_antenna_repair.tcl").is_file())

    def test_routed_repair_rejects_placement_and_requires_parent(self):
        with self.assertRaisesRegex(ValueError, "requires --resume-from"):
            run_flow(self.output, self.root / "pdk", self.toolchain, repair_routed_antennas=True)
        continuation = {"from_step": "OpenROAD.CTS", "initial_state": "saved.json"}
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.prepare_resume", return_value=continuation), \
                patch("scripts.run_openlane.subprocess.run") as invoke:
            with self.assertRaisesRegex(ValueError, "requires a completed routing"):
                run_flow(self.output, self.root / "pdk", self.toolchain,
                         resume_from=self.root / "parent", repair_routed_antennas=True)
        invoke.assert_not_called()

    def test_closure_repair_starts_before_cts_and_records_optimizer_settings(self):
        continuation = {"from_step": "OpenROAD.CTS", "initial_state": "saved.json"}
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.prepare_resume", return_value=continuation), \
                patch("scripts.run_openlane.subprocess.run", return_value=SimpleNamespace(returncode=1)) as invoke:
            run_flow(self.output, self.root / "pdk", self.toolchain,
                     resume_from=self.root / "parent", closure_repair=True)
        command = invoke.call_args.args[0]
        self.assertEqual(command[command.index("--from") + 1], "OpenROAD.CTS")
        self.assertIn(str(self.output / "inputs/pd/openlane/closure_overrides.json"), command)
        manifest = json.loads((self.output / "run_manifest.json").read_text())
        self.assertTrue(manifest["closure_overrides"]["RUN_POST_GRT_DESIGN_REPAIR"])
        self.assertTrue(manifest["closure_overrides"]["RUN_POST_GRT_RESIZER_TIMING"])

    def test_closure_repair_rejects_routed_checkpoint(self):
        continuation = {"from_step": "OpenROAD.CheckAntennas-1", "initial_state": "saved.json"}
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.prepare_resume", return_value=continuation), \
                patch("scripts.run_openlane.subprocess.run") as invoke:
            with self.assertRaisesRegex(ValueError, "requires a completed placement"):
                run_flow(self.output, self.root / "pdk", self.toolchain,
                         resume_from=self.root / "parent", closure_repair=True)
        invoke.assert_not_called()

    def test_interrupt_is_explicit_and_still_archived(self):
        with patch("scripts.run_openlane.shutil.which", return_value="/fake/bin"), \
                patch("scripts.run_openlane.command_info", side_effect=self.tool_info), \
                patch("scripts.run_openlane.subprocess.run", side_effect=KeyboardInterrupt):
            self.assertEqual(run_flow(self.output, self.root / "pdk", self.toolchain), 130)
        report = json.loads((self.output / "run_manifest.json").read_text())
        self.assertEqual(report["outcome"], "INTERRUPTED")
        self.assertTrue(self.output.with_suffix(".zip").is_file())


if __name__ == "__main__":
    unittest.main()
