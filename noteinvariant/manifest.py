"""Deterministic content manifests, portable names, exact change comparison."""
from __future__ import annotations

import hashlib
import os
import re
import stat
import time
from pathlib import Path
from typing import Any

from .contract import Limits, keys
from .safety import (VaultError, relative, plain_int, path_guard, read_bytes,
                     HARD_FILES, HARD_BYTES, HARD_DIRS)

SHA = re.compile(r"[0-9a-f]{64}\Z")
MAX_MANIFEST_BYTES = 24 * 1024 * 1024

def deadline_check(deadline: float | None) -> None:
    if deadline is not None and time.monotonic() > deadline:
        raise VaultError("elapsed time budget exceeded")

def scan(root: Path, limits: Limits, deadline: float | None = None) -> dict:
    root = path_guard(root)
    if not root.is_dir():
        raise VaultError("vault root must be a directory")
    files: list[dict] = []
    size = 0
    directories = 0
    seen: set[str] = set()
    queue: list[tuple[Path,str]] = [(root, "")]
    while queue:
        folder, prefix = queue.pop()
        path_guard(folder)
        with os.scandir(folder) as entries:
            for entry in entries:
                deadline_check(deadline)
                path = relative(prefix + entry.name)
                folded = path.casefold()
                if folded in seen:
                    raise VaultError(f"case-colliding paths: {path!r}")
                seen.add(folded)
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                    raise VaultError(f"link/reparse point: {path!r}")
                if stat.S_ISDIR(info.st_mode):
                    directories += 1
                    if directories > min(HARD_DIRS, max(64, limits.max_files * 32)):
                        raise VaultError("directory limit exceeded")
                    queue.append((Path(entry.path), path + "/"))
                elif stat.S_ISREG(info.st_mode):
                    if len(files) >= limits.max_files:
                        raise VaultError("file count limit exceeded")
                    raw = read_bytes(Path(entry.path), limits.max_bytes - size)
                    size += len(raw)
                    files.append({"path": path, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
                else:
                    raise VaultError(f"nonregular file: {path!r}")
    deadline_check(deadline)
    return {"schemaVersion": 1, "algorithm": "sha256", "files": sorted(files, key=lambda x: x["path"])}

def validate_manifest(raw: Any) -> dict:
    d = keys(raw, {"schemaVersion", "algorithm", "files", "workspaceId", "contractSha256"}, {"schemaVersion", "algorithm", "files"}, "manifest")
    plain_int(d["schemaVersion"], "schemaVersion", 1, 1)
    if d["algorithm"] != "sha256":
        raise VaultError("unsupported manifest digest algorithm")
    for key in ("workspaceId", "contractSha256"):
        if key in d and (not isinstance(d[key], str) or not SHA.fullmatch(d[key])):
            raise VaultError(f"invalid {key}")
    if ("workspaceId" in d) != ("contractSha256" in d):
        raise VaultError("workspace and contract bindings must appear together")
    if not isinstance(d["files"], list) or len(d["files"]) > HARD_FILES:
        raise VaultError("invalid manifest file list")
    seen: dict[str,str] = {}; full: set[str] = set(); total = 0
    for f in d["files"]:
        f = keys(f, {"path","size","sha256"}, {"path","size","sha256"}, "file entry")
        path = relative(f["path"])
        if path.casefold() in full:
            raise VaultError("duplicate or case-colliding manifest file")
        full.add(path.casefold())
        parts = path.split("/")
        for i in range(1, len(parts)+1):
            prefix = "/".join(parts[:i])
            if prefix.casefold() in seen and seen[prefix.casefold()] != prefix:
                raise VaultError("case-colliding manifest directory")
            seen[prefix.casefold()] = prefix
        total += plain_int(f["size"], "file size", 0, HARD_BYTES)
        if total > HARD_BYTES or not isinstance(f["sha256"], str) or not SHA.fullmatch(f["sha256"]):
            raise VaultError("invalid manifest size or SHA-256 digest")
    for path in full:
        parts = path.split("/")
        if any("/".join(parts[:i]) in full for i in range(1,len(parts))):
            raise VaultError("manifest file/directory conflict")
    return d

def compare(before: dict, after: dict) -> dict[str,list[str]]:
    old = {x["path"]: (x["size"],x["sha256"]) for x in validate_manifest(before)["files"]}
    new = {x["path"]: (x["size"],x["sha256"]) for x in validate_manifest(after)["files"]}
    return {
        "added": sorted(new.keys() - old.keys()),
        "modified": sorted(p for p in old.keys() & new.keys() if old[p] != new[p]),
        "deleted": sorted(old.keys() - new.keys()),
    }

def evaluate(actual: dict[str,list[str]], expected: dict[str,list[str]], allowed: tuple[str,...]) -> dict:
    missing = {k: sorted(set(expected[k]) - set(actual[k])) for k in actual}
    unexpected = {k: sorted(set(actual[k]) - set(expected[k]) - set(allowed)) for k in actual}
    allowed_seen = {k: sorted(set(actual[k]) & set(allowed)) for k in actual}
    return {"actual": actual, "expected": expected, "allowedRuntimeChanges": allowed_seen,
            "unexpected": unexpected, "missing": missing,
            "passed": not any(missing.values()) and not any(unexpected.values())}
