import hashlib
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from release import package


class Distribution(unittest.TestCase):
    def test_archive(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "public.zip"
            package(path)
            with zipfile.ZipFile(path) as arc:
                names = arc.namelist()
                self.assertFalse(
                    any(
                        "instance/" in n
                        or n.endswith((".db", ".env", ".log", ".docx"))
                        or n.startswith(".")
                        and n != ".gitignore"
                        for n in names
                    )
                )
                self.assertIn("CHARTER.md.ots", names)
                self.assertIn("templates/index.html", names)
                for item in ("docs/operations.md", "docs/media/one-meal.gif", "docs/media/one-meal.mp4"):
                    self.assertIn(item, names)
                    self.assertIn(item, arc.read("README.md").decode())
                self.assertNotIn(b"127.0.0.1", arc.read("README.md"))
                for line in arc.read("SHA256SUMS").decode().splitlines():
                    digest, name = line.split("  ")
                    self.assertEqual(hashlib.sha256(arc.read(name)).hexdigest(), digest)
