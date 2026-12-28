import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
CLI = ROOT / "commons_verify.py"


class CommonsVerify(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "a report.txt"
        self.file.write_bytes(b"report\n")
        self.manifest = self.root / "SHA256SUMS"
        self.row = f"{hashlib.sha256(self.file.read_bytes()).hexdigest()}  {self.file.name}\n"

    def cli(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(CLI), *args], cwd=self.root,
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        if not ok:
            self.assertIn("commons-verify:", result.stderr)
        return result

    def test_manifest_round_trip(self):
        (self.root / "b.txt").write_bytes(b"second")
        self.cli("manifest", self.manifest.name, "b.txt", self.file.name)
        self.cli("manifest", "other", self.file.name, "b.txt")
        self.assertEqual(self.manifest.read_bytes(), (self.root / "other").read_bytes())
        self.assertTrue(self.manifest.read_text().startswith(self.row))
        output = self.cli("verify", self.manifest.name, "--integrity-only").stdout
        self.assertIn("Bitcoin timestamp not checked", output)
        self.file.write_bytes(b"changed")
        self.assertIn("digest mismatch", self.cli("verify", self.manifest.name, "--integrity-only", ok=False).stderr)
        self.file.unlink()
        self.cli("verify", self.manifest.name, "--integrity-only", ok=False)

    def test_rejects_unsafe_entries(self):
        digest, _, _ = self.row.partition("  ")
        (self.root / "alias").symlink_to(self.file)
        for name in ("../other", str(self.file), "./a report.txt", "dir//file", "a\\b", "alias", self.manifest.name):
            with self.subTest(name=name):
                self.manifest.write_text(f"{digest}  {name}\n")
                self.cli("verify", self.manifest.name, "--integrity-only", ok=False)
        for malformed in (self.row * 2, self.row + "\n", ""):
            self.manifest.write_text(malformed)
            self.cli("verify", self.manifest.name, "--integrity-only", ok=False)
        self.cli("manifest", "out", "alias", ok=False)
        self.cli("manifest", "out", self.file.name, self.file.name, ok=False)
        self.cli("manifest", "out", "out", ok=False)
        self.assertFalse((self.root / "out").exists())

    def test_preserves_existing_manifest(self):
        self.manifest.write_bytes(b"keep\n")
        self.cli("manifest", self.manifest.name, self.file.name, ok=False)
        self.assertEqual(self.manifest.read_bytes(), b"keep\n")

    def test_verify_calls_ots_without_calendars_or_cache(self):
        from commons_verify import main

        self.manifest.write_text(self.row)
        proof = self.manifest.with_suffix(".ots")
        proof.write_bytes(b"stub")
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(main(["verify", str(self.manifest)]), 0)
            run.assert_called_once_with([
                "ots", "--no-cache", "--no-default-whitelist", "verify", "-d",
                hashlib.sha256(self.manifest.read_bytes()).hexdigest(), str(proof),
            ], check=False)

    def test_ots_failures_are_not_success(self):
        from commons_verify import main
        import contextlib
        import io

        charter = ROOT / "CHARTER.md"
        proof = ROOT / "CHARTER.md.ots"
        for outcome in (subprocess.CompletedProcess([], 1), FileNotFoundError("ots")):
            with self.subTest(outcome=outcome), contextlib.redirect_stdout(io.StringIO()) as output:
                with contextlib.redirect_stderr(io.StringIO()) as errors:
                    with patch("subprocess.run", side_effect=[outcome]) as run:
                        self.assertNotEqual(main(["verify-file", str(charter), str(proof)]), 0)
                run.assert_called_once_with([
                    "ots", "--no-cache", "--no-default-whitelist", "verify", "-f",
                    str(charter), str(proof),
                ], check=False)
                self.assertNotIn("Bitcoin timestamp verified", output.getvalue())
                self.assertIn("commons-verify:", errors.getvalue())

    def test_stamp_and_upgrade_only_pass_explicit_paths(self):
        from commons_verify import main

        self.manifest.write_text(self.row)
        proof = self.manifest.with_suffix(".ots")
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(main(["stamp", str(self.manifest)]), 0)
            run.assert_called_once_with(["ots", "--no-cache", "stamp", str(self.manifest)], check=False)
            proof.write_bytes(b"stub")
            run.reset_mock()
            self.assertEqual(main(["upgrade", str(proof)]), 0)
            run.assert_called_once_with(["ots", "--no-cache", "upgrade", str(proof)], check=False)
            self.file.write_bytes(b"changed")
            run.reset_mock()
            self.assertEqual(main(["stamp", str(self.manifest)]), 1)
            run.assert_not_called()
