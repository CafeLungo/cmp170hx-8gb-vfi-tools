"""Offline tests of tools/cimp/cimp_plansha.py: the controller-side plan SHA gate. Pure stdlib:
hashlib on the local files, tar streams built in memory for the injected fetch, name validation,
and the three documented status strings. No ssh, no bench, no network.

Run:  python3 -I tests/test_cimp_plansha.py"""
import io
import os as _os_g, sys as _sys_g
_tdir_g = _os_g.path.dirname(_os_g.path.abspath(__file__))
if _tdir_g not in _sys_g.path:
    _sys_g.path.insert(0, _tdir_g)
import _hw_guard as _HW_GUARD  # noqa: E402
_HW_GUARD.bootstrap_test_process(__file__)
import contextlib
import os
import shutil
import sys
import tarfile
import tempfile
import unittest

REPO = _os_g.path.dirname(_os_g.path.dirname(_os_g.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools", "cimp"))
import cimp_plansha as ps  # noqa: E402


def _tar_bytes(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:") as tf:
        for name in sorted(files):
            data = files[name]
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class VerifyPlanFilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        for name, data in (("plan.json", b"plan-bytes"), ("dump.json", b"dump-bytes")):
            with open(os.path.join(self.tmp, name), "wb") as f:
                f.write(data)

    def _ok(self, remote=None, **kw):
        if remote is None:
            remote = {"plan.json": b"plan-bytes", "dump.json": b"dump-bytes"}
        return ps.verify_plan_files(self.tmp, "plan.json dump.json", "h", "/r",
                                    fetch=lambda *a: _tar_bytes(remote), **kw)

    def test_match(self):
        ok, lines = self._ok()
        self.assertTrue(ok)
        self.assertEqual(lines, ["PLAN SHA MATCH"])

    def test_match_with_card_tag(self):
        ok, lines = self._ok(card="e")
        self.assertTrue(ok)
        self.assertEqual(lines, ["PLAN SHA MATCH (e)"])

    def test_content_mismatch_names_the_file(self):
        ok, lines = self._ok({"plan.json": b"plan-bytes", "dump.json": b"changed"})
        self.assertFalse(ok)
        self.assertEqual(lines[-1], ps.STATUS_MISMATCH)
        self.assertIn("dump.json", lines[0])

    def test_missing_local_file(self):
        os.remove(os.path.join(self.tmp, "dump.json"))
        ok, lines = ps.verify_plan_files(self.tmp, "plan.json dump.json", "h", "/r",
                                         fetch=lambda *a: _tar_bytes({}))
        self.assertFalse(ok)
        self.assertEqual(lines[-1], ps.STATUS_LOCAL)
        self.assertIn("dump.json", lines[0])

    def test_fetch_failure(self):
        ok, lines = ps.verify_plan_files(self.tmp, "plan.json", "h", "/r", fetch=lambda *a: None)
        self.assertFalse(ok)
        self.assertEqual(lines, [ps.STATUS_BENCH])

    def test_missing_remote_member(self):
        ok, lines = ps.verify_plan_files(self.tmp, "plan.json", "h", "/r",
                                         fetch=lambda *a: _tar_bytes({"other.json": b"x"}))
        self.assertFalse(ok)
        self.assertEqual(lines[-1], ps.STATUS_BENCH)
        self.assertIn("missing", lines[0])

    def test_unreadable_tar_stream(self):
        ok, lines = ps.verify_plan_files(self.tmp, "plan.json", "h", "/r", fetch=lambda *a: b"not a tar")
        self.assertFalse(ok)
        self.assertEqual(lines[-1], ps.STATUS_BENCH)
        self.assertIn("could not be read", lines[0])

    def test_subdirectory_name(self):
        os.makedirs(os.path.join(self.tmp, "sub"))
        with open(os.path.join(self.tmp, "sub", "plan.json"), "wb") as f:
            f.write(b"sub-bytes")
        ok, lines = ps.verify_plan_files(self.tmp, "sub/plan.json", "h", "/r",
                                         fetch=lambda *a: _tar_bytes({"sub/plan.json": b"sub-bytes"}))
        self.assertTrue(ok, lines)

    def test_unsafe_names_refused(self):
        for bad in ("-x", "/abs/x", "../escape", "a/../../b"):
            with self.subTest(name=bad):
                ok, lines = ps.verify_plan_files(self.tmp, bad, "h", "/r", fetch=lambda *a: None)
                self.assertFalse(ok)
                self.assertEqual(lines[-1], ps.STATUS_LOCAL)
                self.assertIn("unsafe", lines[0])

    def test_empty_file_list_refused(self):
        ok, lines = ps.verify_plan_files(self.tmp, "   ", "h", "/r", fetch=lambda *a: None)
        self.assertFalse(ok)
        self.assertIn("no plan files", lines[0])

    def test_fetch_binary_missing_returns_none(self):
        self.assertIsNone(ps._fetch("/nonexistent-ssh-binary-xyz", "h", "/r", ["a"], 5))


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        with open(os.path.join(self.tmp, "plan.json"), "wb") as f:
            f.write(b"plan-bytes")

    def _run_main(self, argv, remote):
        orig = ps._fetch
        ps._fetch = lambda *a: _tar_bytes(remote)
        self.addCleanup(setattr, ps, "_fetch", orig)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ps.main(argv)
        return rc, buf.getvalue()

    def test_usage_error(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            self.assertEqual(ps.main(["only", "two"]), 1)

    def test_match_and_mismatch_exit_codes(self):
        argv = [self.tmp, "plan.json", "h", "/r", "e", "/bin/ssh"]
        rc, out = self._run_main(argv, {"plan.json": b"plan-bytes"})
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), "PLAN SHA MATCH (e)")
        rc, out = self._run_main(argv, {"plan.json": b"other"})
        self.assertEqual(rc, 1)
        self.assertIn("PLAN SHA MISMATCH: stop", out)


if __name__ == "__main__":
    unittest.main()