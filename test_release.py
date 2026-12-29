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
                for path in ("commons_verify.py", "test_commons_verify.py", "docs/commons-verify.md",
                             "docs/community-rules.md", "docs/ecosystem.md"):
                    self.assertIn(path, names)
                self.assertIn('communist distribution', arc.read('README.md').decode())
                self.assertIn('The current prototype handles a single meal task', arc.read('README.md').decode())
                english = arc.read("README.md").decode()
                chinese = arc.read("README.zh-CN.md").decode()
                for stem in ("community-rules", "ecosystem"):
                    self.assertIn(f"](docs/{stem}.en.md)", english)
                    self.assertIn(f"](docs/{stem}.md)", chinese)
                    self.assertIn(f"[English]({stem}.en.md)", arc.read(f"docs/{stem}.md").decode())
                    self.assertIn(f"[简体中文]({stem}.md)", arc.read(f"docs/{stem}.en.md").decode())
                self.assertTrue(english.startswith("# AI Commons\n"))
                self.assertNotIn("## English", english)
                self.assertIn("[简体中文](README.zh-CN.md)", english)
                self.assertIn("[English](README.md)", chinese)
                for page, lang, other in ((english, "en", "zh-CN"), (chinese, "zh-CN", "en")):
                    for stem, ext in (("commons-distribution", "png"), ("commons-distribution", "svg"),
                                      ("commons-loop", "png"), ("commons-loop", "svg"),
                                      ("distribution-system", "gif"), ("distribution-system", "mp4")):
                        asset = f"docs/media/{stem}.{lang}.{ext}"
                        self.assertIn(asset, names)
                        self.assertIn(asset, page)
                        self.assertNotIn(f"docs/media/{stem}.{other}.{ext}", page)
                    self.assertNotIn("docs/media/one-meal.", page)
                manual = arc.read("docs/operations.md").decode()
                for ext in ("gif", "mp4"):
                    self.assertIn(f"docs/media/one-meal.{ext}", names)
                    self.assertIn(f"media/one-meal.{ext}", manual)
                self.assertNotIn("127.0.0.1", english)
                self.assertNotIn("127.0.0.1", chinese)
                for line in arc.read("SHA256SUMS").decode().splitlines():
                    digest, name = line.split("  ")
                    self.assertEqual(hashlib.sha256(arc.read(name)).hexdigest(), digest)
