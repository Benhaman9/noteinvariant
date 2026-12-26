"""Validate and unpack a pinned official Linux release without privileges.

Only invoked by the manual, disposable GitHub-hosted job. No downloads or
privilege changes happen here. Reject mismatches rather than use a fallback.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import shutil
import sys
import tarfile

# 1.8.10: Nixpkgs package.nix at ed1f41e7ddd65e3ff28028176dd4d3fd243347f1
# (GitHub's release metadata predates published SHA-256 digests).
# 1.16.2: SHA-256 and size from the official GitHub release asset metadata.
ASSETS = {
    "1.8.10": (110592123, "c59a22e19f4930cfc510f7ef8c15c46a0de94ffb891fd76f169f2a1e74c534a1"),
    "1.16.2": (128459347, "22c9fb2747ce7c960e030087cc3d6fc2a1e4402a09fdb82ec131485a348527bd"),
}


def unpack(version: str, archive: Path, output: Path) -> None:
    size, fingerprint = ASSETS[version]
    with archive.open("rb") as stream:
        if archive.stat().st_size != size or hashlib.file_digest(stream, "sha256").hexdigest() != fingerprint:
            raise ValueError("Official installer size or SHA-256 mismatch")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as tar:
            members = []
            seen: set[tuple[str, ...]] = set()
            expanded = 0
            for member in tar:
                path = tuple(member.name.rstrip("/").split("/"))
                if (path[0] != f"obsidian-{version}" or any(p in {"", ".", ".."} or "\\" in p for p in path)
                        or path in seen or not (member.isdir() or member.isfile())):
                    raise ValueError("Unexpected installer archive member")
                if len(path) == 1 and not member.isdir():
                    raise ValueError("Expected a top-level directory")
                seen.add(path)
                expanded += member.size
                if len(seen) > 4096 or expanded > 1024 ** 3:
                    raise ValueError("Installer extraction budget exceeded")
                members.append((member, path[1:]))
            output.mkdir(mode=0o700)
            for member, parts in members:
                if not parts:
                    continue
                target = output.joinpath(*parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                source = tar.extractfile(member)
                if source is None:
                    raise ValueError("No file content")
                with source, target.open("xb") as sink:
                    shutil.copyfileobj(source, sink, length=1024 ** 2)
                # Drop every special/group/world-write permission from the archive.
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    for name in ("obsidian", "chrome-sandbox"):
        path = output / name
        with path.open("rb") as binary:
            if binary.read(4) != b"\x7fELF" or not path.stat().st_mode & 0o100:
                raise ValueError(f"Invalid executable: {name}")
    print(f"Verified official installer SHA-256: {fingerprint}")


if __name__ == "__main__":
    unpack(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
