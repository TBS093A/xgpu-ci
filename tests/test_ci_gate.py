"""ci-gate.py had no tests in any repository that vendored it; these pin its fail-closed rules."""

import datetime
import json
import os
import pathlib
import tempfile
import types
import unittest

from helpers import load

gate = load("ci-gate.py")

PINNED = "actions/checkout@" + "b" * 40


class InTempDir(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._cwd = os.getcwd()
        os.chdir(self._tmp.name)
        self.dir = pathlib.Path(self._tmp.name)

    def tearDown(self):
        os.chdir(self._cwd)
        self._tmp.cleanup()

    def results(self):
        return json.loads(pathlib.Path(gate.RESULTS_FILE).read_text())


class RecordTest(InTempDir):
    def test_result_records_the_verdict_and_returns_the_exit_code(self):
        self.assertEqual(gate.gate_result(types.SimpleNamespace(name="lint", exit_code=0, detail="clean")), 0)
        self.assertEqual(gate.gate_result(types.SimpleNamespace(name="tests", exit_code=2, detail="2 failed")), 1)
        self.assertEqual(
            self.results(),
            {"lint": {"passed": True, "detail": "clean"}, "tests": {"passed": False, "detail": "2 failed"}},
        )


class CiPolicyTest(InTempDir):
    def workflow(self, body):
        (self.dir / "wf").mkdir(exist_ok=True)
        (self.dir / "wf" / "ci.yml").write_text(body)
        return gate.audit_workflows(self.dir / "wf")

    def test_a_clean_workflow_passes(self):
        self.assertEqual(self.workflow(f"on: push\npermissions:\n  contents: read\njobs:\n  - uses: {PINNED}\n"), [])

    def test_a_tag_pinned_action_fails(self):
        problems = self.workflow("permissions:\n  contents: read\nsteps:\n  - uses: actions/checkout@v5\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("not pinned to full 40-char SHA", problems[0])

    def test_missing_permissions_and_pull_request_target_fail(self):
        problems = self.workflow(f"on: pull_request_target\nsteps:\n  - uses: {PINNED}\n")
        self.assertEqual(len(problems), 2)

    def test_a_floating_scanner_image_fails(self):
        problems = self.workflow("permissions:\n  contents: read\nenv:\n  TRIVY_IMAGE: aquasec/trivy:latest\n")
        self.assertIn("floating :latest", problems[0])

    def test_no_workflows_at_all_fails(self):
        (self.dir / "empty").mkdir()
        self.assertEqual(len(gate.audit_workflows(self.dir / "empty")), 1)


class ExceptionsTest(InTempDir):
    def exceptions(self, entries):
        path = self.dir / "exceptions.json"
        path.write_text(json.dumps({"exceptions": entries}))
        return path

    def test_an_expired_exception_is_refused(self):
        path = self.exceptions(
            [{"gate": "semgrep", "id": "rule.x", "owner": "a", "reason": "b", "expires_on": "2020-01-01"}]
        )
        with self.assertRaises(ValueError):
            gate.load_exceptions(str(path), "semgrep", today=datetime.date(2026, 1, 1))


class CoverageTest(InTempDir):
    def test_below_the_floor_fails_and_an_unreadable_report_fails(self):
        (self.dir / "coverage.xml").write_text('<coverage line-rate="0.80"></coverage>')
        args = types.SimpleNamespace(report="coverage.xml", min=87.0)
        self.assertEqual(gate.gate_coverage(args), 1)
        args.min = 75.0
        self.assertEqual(gate.gate_coverage(args), 0)
        with self.assertRaises(Exception):
            gate.coverage_percent("missing.xml")


if __name__ == "__main__":
    unittest.main()
