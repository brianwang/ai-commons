#!/usr/bin/env python3
"""Generate and verify integrity manifests for explicitly selected public files."""

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path


def absolute(path):
    path = Path.cwd() / path
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"parent traversal or symlink not allowed: {str(path)!r}")
    return path


def regular(path):
    path = absolute(path)
    if not path.is_file():
        raise ValueError(f"not a regular file: {str(path)!r}")
    return path


def entry_path(root, name, manifest):
    if (any(part in ("", ".", "..") for part in name.split("/"))
        or re.search(r"[\\\x00-\x1f\x7f]", name) or Path(name).anchor):
        raise ValueError(f"unsafe manifest entry: {name!r}")
    path = regular(root / name)
    if not path.is_relative_to(root) or path == manifest:
        raise ValueError(f"manifest entry must be below its directory and not itself: {name!r}")
    return path


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def create(output, files):
    output = absolute(output)
    entries = {}
    for item in files:
        name = absolute(item).relative_to(output.parent).as_posix()
        if name in entries:
            raise ValueError(f"duplicate file: {name!r}")
        entries[name] = digest(entry_path(output.parent, name, output))
    if not entries:
        raise ValueError("empty manifest")
    content = "".join(f"{entries[name]}  {name}\n" for name in sorted(entries)).encode()
    with output.open("xb") as f:
        f.write(content)


def check(manifest):
    manifest = regular(manifest)
    raw = manifest.read_bytes()
    seen = set()
    for line in raw.decode("utf-8").removesuffix("\n").split("\n"):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise ValueError("invalid or empty SHA-256 manifest")
        expected, name = match.groups()
        if name in seen:
            raise ValueError(f"duplicate manifest entry: {name!r}")
        seen.add(name)
        if digest(entry_path(manifest.parent, name, manifest)) != expected:
            raise ValueError(f"digest mismatch: {name!r}")
    print(f"File integrity OK ({len(seen)} files).", flush=True)
    return hashlib.sha256(raw).hexdigest()


def ots(*args):
    try:
        status = subprocess.run(["ots", "--no-cache", *args], check=False).returncode
        return status if status >= 0 else 1
    except FileNotFoundError as exc:
        raise ValueError("install the OpenTimestamps client (`ots`) on PATH") from exc


def verify_timestamp(flag, value, proof):
    status = ots("--no-default-whitelist", "verify", flag, str(value), str(regular(proof)))
    if status:
        print(
            "commons-verify: Bitcoin timestamp not verified. See OTS output above; "
            "a confirmed proof and a reachable, trusted Bitcoin Core node are required.",
            file=sys.stderr,
        )
        return status
    print("Bitcoin timestamp verified by OpenTimestamps.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="commons-verify", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    manifest = commands.add_parser("manifest", help="create a SHA-256 manifest")
    manifest.add_argument("output", type=Path)
    manifest.add_argument("files", type=Path, nargs="+")
    stamp = commands.add_parser("stamp", help="request a timestamp for a checked manifest")
    stamp.add_argument("manifest", type=Path)
    upgrade = commands.add_parser("upgrade", help="request an updated timestamp proof")
    upgrade.add_argument("proof", type=Path)
    verify = commands.add_parser("verify", help="verify a manifest and its Bitcoin timestamp")
    verify.add_argument("manifest", type=Path)
    verify_mode = verify.add_mutually_exclusive_group()
    verify_mode.add_argument("--integrity-only", action="store_true")
    verify_mode.add_argument("--proof", type=Path, help="default: MANIFEST.ots")
    verify_file = commands.add_parser("verify-file", help="verify a direct file timestamp")
    verify_file.add_argument("file", type=Path)
    verify_file.add_argument("proof", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "manifest":
            create(args.output, args.files)
            return 0
        if args.command == "upgrade":
            return ots("upgrade", str(regular(args.proof)))
        if args.command == "verify-file":
            return verify_timestamp("-f", regular(args.file), args.proof)
        manifest_digest = check(args.manifest)
        if args.command == "stamp":
            return ots("stamp", str(absolute(args.manifest)))
        if args.integrity_only:
            print("Bitcoin timestamp not checked (--integrity-only).")
            return 0
        proof = args.proof or Path(f"{args.manifest}.ots")
        return verify_timestamp("-d", manifest_digest, proof)
    except (OSError, ValueError) as exc:
        print(f"commons-verify: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
