"""Export the reviewed source files only. Never sweep the working directory."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
PUBLIC = """.gitignore LICENSE README.md README.zh-CN.md CHARTER.md CHARTER.md.ots
app.py inference.py schema.sql requirements.txt release.py test_app.py test_release.py
commons_verify.py test_commons_verify.py docs/commons-verify.md
docs/community-rules.md docs/ecosystem.md
docs/community-rules.en.md docs/ecosystem.en.md
static/style.css templates/index.html templates/ledger.html docs/agreements.md docs/outreach.md
docs/operations.md docs/media/one-meal.gif docs/media/one-meal.mp4
docs/media/distribution-system.en.gif docs/media/distribution-system.en.mp4
docs/media/distribution-system.zh-CN.gif docs/media/distribution-system.zh-CN.mp4
docs/media/commons-distribution.en.png docs/media/commons-distribution.en.svg
docs/media/commons-distribution.zh-CN.png docs/media/commons-distribution.zh-CN.svg
docs/media/commons-loop.en.png docs/media/commons-loop.en.svg
docs/media/commons-loop.zh-CN.png docs/media/commons-loop.zh-CN.svg
""".split()


def package(destination):
    with ZipFile(destination, "x", ZIP_DEFLATED) as archive:
        manifest = []
        for name in PUBLIC:
            path = ROOT / name
            if path.resolve() != path:
                raise ValueError(f"Unexpected symlink: {name}")
            data = path.read_bytes()
            archive.writestr(name, data)
            manifest.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
        archive.writestr("SHA256SUMS", "".join(manifest))


if __name__ == "__main__":
    (ROOT / "dist").mkdir(exist_ok=True)
    package(ROOT / "dist" / "ai-commons-v0.1.zip")
