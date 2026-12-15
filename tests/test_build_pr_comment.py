import json
import pathlib
import tempfile
import unittest

from helpers import load

comment = load("build-pr-comment.py")

CONFIG = (
    [("secrets", "Secret scan"), ("lint", "Lint"), ("unit-tests", "Tests")],
    [("push", "Push image"), ("tag", "Release tag")],
    {"lint"},
    None,
)
ENV = {"COMMIT_SHA": "0123456789abcdef", "BUILD_NUMBER": "7", "BUILD_URL": "https://ci/7"}


def ok(detail="fine"):
    return {"passed": True, "detail": detail}


class RenderTest(unittest.TestCase):
    def test_all_required_rows_passing_is_a_pass(self):
        body = comment.render(ENV, {"secrets": ok(), "unit-tests": ok("53 passed")}, CONFIG)
        self.assertIn("✅ PRE-MERGE gate passed for `01234567`", body)
        self.assertIn("| Tests | ✅ pass | 53 passed |", body)
        self.assertNotIn("Lint", body)  # optional and absent: no row
        self.assertIn("[Run #7](https://ci/7)", body)

    def test_one_failing_row_fails_the_gate(self):
        body = comment.render(ENV, {"secrets": ok(), "unit-tests": {"passed": False, "detail": "2 failed"}}, CONFIG)
        self.assertIn("❌ PRE-MERGE gate failed - do not merge", body)
        self.assertIn("| Tests | ❌ **FAIL** | 2 failed |", body)

    def test_a_missing_required_row_is_incomplete_not_passed(self):
        body = comment.render(ENV, {"secrets": ok()}, CONFIG)
        self.assertIn("⚠️ PRE-MERGE gate incomplete", body)
        self.assertIn("| Tests | ⏭️ _not run_ | |", body)

    def test_no_results_at_all_is_incomplete(self):
        no_required = ([("lint", "Lint")], [], {"lint"}, None)
        self.assertIn("incomplete", comment.render(ENV, {}, no_required))

    def test_a_failed_build_fails_even_with_green_rows(self):
        env = dict(ENV, BUILD_RESULT="FAILURE")
        self.assertIn("failed", comment.render(env, {"secrets": ok(), "unit-tests": ok()}, CONFIG))

    def test_delivery_mode_uses_the_delivery_rows(self):
        body = comment.render(dict(ENV, CI_MODE="delivery"), {"push": ok(), "tag": ok("v1.2.0")}, CONFIG)
        self.assertIn("✅ Released", body)
        self.assertIn("| Step | Result | Details |", body)
        self.assertNotIn("Secret scan", body)


class ConfigTest(unittest.TestCase):
    def test_reads_the_repository_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "ci-gates.json"
            path.write_text(json.dumps({"gates": [["a", "A"]], "delivery": [["b", "B"]], "optional": ["a"]}))
            gates, delivery, optional, note = comment.load_config(path)
        self.assertEqual((gates, delivery, optional, note), ([("a", "A")], [("b", "B")], {"a"}, None))

    def test_a_missing_file_falls_back_and_says_so(self):
        gates, _, _, note = comment.load_config("/nonexistent/ci-gates.json")
        self.assertIn(("secrets", "Secret scan (gitleaks)"), gates)
        self.assertIn("unreadable", note)
        body = comment.render(ENV, {}, comment.load_config("/nonexistent/ci-gates.json"))
        self.assertIn("generic rows shown", body)


if __name__ == "__main__":
    unittest.main()
