import json
import pathlib
import tempfile
import unittest

from helpers import load

shared = load("ci-shared.py")

REF = "a" * 40
UPSTREAM = {"ci-gate.py": b"gate\n", "build-pr-comment.py": b"comment\n", "ci-shared.py": b"shared\n"}


def upstream(source, ref, name):
    assert (source, ref) == ("TBS093A/xgpu-ci", REF)
    return UPSTREAM[name]


class SharedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        shared.update(self.root, REF, fetcher=upstream)

    def tearDown(self):
        self._tmp.cleanup()

    def test_update_writes_the_files_and_a_lock_naming_the_commit(self):
        lock = json.loads((self.root / ".github/ci-shared.lock").read_text())
        self.assertEqual(lock["ref"], REF)
        self.assertEqual(lock["files"]["ci-gate.py"], shared.sha256(b"gate\n"))
        self.assertEqual((self.root / "build-pr-comment.py").read_bytes(), b"comment\n")

    def test_verify_passes_when_copies_lock_and_upstream_agree(self):
        self.assertEqual(shared.verify(self.root, offline=False, fetcher=upstream), [])

    def test_a_copy_edited_in_place_fails(self):
        (self.root / "ci-gate.py").write_bytes(b"gate, patched here\n")
        problems = shared.verify(self.root, offline=True)
        self.assertEqual(len(problems), 1)
        self.assertIn("ci-gate.py: edited here", problems[0])

    def test_a_lock_edited_to_match_a_local_patch_fails_against_upstream(self):
        (self.root / "ci-gate.py").write_bytes(b"gate, patched here\n")
        lock_path = self.root / ".github/ci-shared.lock"
        lock = json.loads(lock_path.read_text())
        lock["files"]["ci-gate.py"] = shared.sha256(b"gate, patched here\n")
        lock_path.write_text(json.dumps(lock))
        self.assertEqual(shared.verify(self.root, offline=True), [])
        problems = shared.verify(self.root, offline=False, fetcher=upstream)
        self.assertEqual(problems, ["ci-gate.py: the lock does not match TBS093A/xgpu-ci@aaaaaaaa"])

    def test_a_branch_name_instead_of_a_commit_fails(self):
        lock_path = self.root / ".github/ci-shared.lock"
        lock = json.loads(lock_path.read_text())
        lock["ref"] = "main"
        lock_path.write_text(json.dumps(lock))
        self.assertIn("ref 'main' is not a full commit SHA", shared.verify(self.root, offline=True))
        with self.assertRaises(SystemExit):
            shared.update(self.root, "main", fetcher=upstream)

    def test_a_missing_file_or_lock_fails(self):
        (self.root / "build-pr-comment.py").unlink()
        self.assertEqual(shared.verify(self.root, offline=True), ["build-pr-comment.py: missing"])
        (self.root / ".github/ci-shared.lock").unlink()
        self.assertIn("unreadable", shared.verify(self.root, offline=True)[0])

    def test_an_unreachable_upstream_fails_closed(self):
        def down(*_):
            raise OSError("network down")

        problems = shared.verify(self.root, offline=False, fetcher=down)
        self.assertEqual(len(problems), 3)
        self.assertIn("cannot fetch", problems[0])


if __name__ == "__main__":
    unittest.main()
