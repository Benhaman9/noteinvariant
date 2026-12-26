"""Disposable workspaces; declarative mutations never target an existing arbitrary vault."""
from __future__ import annotations

import json
import os
import secrets
import stat
import time
from pathlib import Path

from .contract import Contract, Limits, keys
from .manifest import scan, validate_manifest, MAX_MANIFEST_BYTES, SHA, deadline_check
from .safety import (VaultError, relative, encoded, path_guard, read_json,
                     write_new, read_bytes, checked_regular, plain_int)

MARKER = ".noteinvariant.json"

def json_bytes(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")

def _lookup(root: Path, path: str, *, make_parents: bool = False) -> Path:
    root = path_guard(root)
    parts = relative(path).split("/")
    cur = root
    for i, part in enumerate(parts):
        # Exact casing prevents accidental aliases on case-insensitive filesystems.
        if cur.exists():
            path_guard(cur)
            if not cur.is_dir():
                raise VaultError("file/directory conflict")
            with os.scandir(cur) as siblings:
                for entry in siblings:
                    if entry.name.casefold() == part.casefold() and entry.name != part:
                        raise VaultError("case-colliding path")
        cur = cur / part
        path_guard(cur, missing=True)
        if i < len(parts)-1 and not cur.exists() and make_parents:
            cur.mkdir(mode=0o700)
    return cur

def prepare(contract: Contract, workspace: Path) -> tuple[Path, dict]:
    workspace = path_guard(workspace, missing=True)
    if workspace.exists():
        raise VaultError("workspace must not already exist")
    path_guard(workspace.parent)
    workspace.mkdir(mode=0o700)
    root = workspace / "vault"
    root.mkdir(mode=0o700)
    deadline = time.monotonic() + contract.limits.max_elapsed_ms/1000
    for name, data in contract.fixtures:
        deadline_check(deadline)
        target = path_guard(root / name, missing=True)
        target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        write_new(target,data)
    baseline = scan(root, contract.limits, deadline)
    uid = secrets.token_hex(32)
    baseline.update(workspaceId=uid, contractSha256=contract.digest)
    data = {"schemaVersion": 1, "workspaceId": uid, "contractSha256": contract.digest,
            "limits": dict(maxFiles=contract.limits.max_files, maxBytes=contract.limits.max_bytes,
                           maxStepMs=contract.limits.max_step_ms,maxElapsedMs=contract.limits.max_elapsed_ms),
            "baseline": baseline, "vaultIdentity": [root.stat().st_dev, root.stat().st_ino]}
    write_new(workspace / MARKER, json_bytes(data))
    return workspace, baseline

def opened(workspace: Path) -> tuple[Path,dict,Limits]:
    from .contract import parse_limits
    workspace = path_guard(workspace)
    if not workspace.is_dir():
        raise VaultError("workspace root is not a directory")
    marker = read_json(workspace / MARKER, MAX_MANIFEST_BYTES)
    d = keys(marker, {"schemaVersion","workspaceId","contractSha256","limits","baseline","vaultIdentity"},
             {"schemaVersion","workspaceId","contractSha256","limits","baseline","vaultIdentity"}, "workspace marker")
    plain_int(d["schemaVersion"],"workspace schema",1,1)
    for key in ("workspaceId","contractSha256"):
        if not isinstance(d[key], str) or not SHA.fullmatch(d[key]):
            raise VaultError("invalid workspace binding")
    m = validate_manifest(d["baseline"])
    if any(m.get(k) != d[k] for k in ("workspaceId","contractSha256")):
        raise VaultError("baseline workspace binding mismatch")
    limits = parse_limits(d["limits"])
    if len(m["files"]) > limits.max_files or sum(f["size"] for f in m["files"]) > limits.max_bytes:
        raise VaultError("baseline exceeds configured limits")
    root = path_guard(workspace / "vault")
    if not root.is_dir():
        raise VaultError("vault root is not a directory")
    ident = d["vaultIdentity"]
    if (not isinstance(ident,list) or len(ident)!=2 or any(type(x) is not int for x in ident)
        or ident != [root.stat().st_dev,root.stat().st_ino]):
        raise VaultError("vault directory identity changed; use a fresh workspace")
    return root, d, limits

def snapshot(workspace: Path) -> dict:
    root, marker, limits = opened(workspace)
    manifest = scan(root, limits, time.monotonic() + limits.max_elapsed_ms/1000)
    manifest.update(workspaceId=marker["workspaceId"],contractSha256=marker["contractSha256"])
    return manifest

class MutationSession:
    def __init__(self, root: Path, baseline: dict, limits: Limits):
        self.root = root
        self.limits = limits
        self.sizes = {f["path"]:f["size"] for f in baseline["files"]}
        self.total_bytes = sum(self.sizes.values())

    def _fits(self, count: int, total: int) -> None:
        if count > self.limits.max_files or total > self.limits.max_bytes:
            raise VaultError("mutation would exceed file count or byte limit")

    def op(self, step: dict) -> None:
        name, op = step["path"], step["op"]
        path = _lookup(self.root,name)
        exists = path.exists()
        if exists:
            checked_regular(path)
        if op == "assert_exists":
            if not exists:
                raise VaultError("required file missing")
            return
        if op == "assert_missing":
            if exists:
                raise VaultError("file expected absent")
            return
        if op == "assert_text":
            if not exists or read_bytes(path,self.limits.max_bytes) != encoded(step["content"]):
                raise VaultError("file content differs from expected UTF-8 text")
            return
        if op == "create":
            if exists:
                raise VaultError("refusing to overwrite existing file")
            data = encoded(step["content"])
            self._fits(len(self.sizes)+1,self.total_bytes+len(data))
            write_new(_lookup(self.root,name,make_parents=True),data)
            self.sizes[name] = len(data); self.total_bytes += len(data)
            return
        if not exists or name not in self.sizes:
            raise VaultError("required tracked file missing")
        if op in {"write","append"}:
            max_before = self.sizes[name]
            extra = encoded(step["content"])
            data = read_bytes(path,max_before) + extra if op == "append" else extra
            self._fits(len(self.sizes),self.total_bytes-max_before+len(data))
            # Write a private sibling then atomically replace; no user-supplied code runs.
            tmp = path.parent / (".noteinvariant-tmp-" + secrets.token_hex(12))
            write_new(tmp,data)
            try:
                checked_regular(path)
                os.replace(tmp,path)
            finally:
                if tmp.exists():
                    tmp.unlink()
            self.sizes[name] = len(data); self.total_bytes += len(data)-max_before
        elif op == "rename":
            to = step["to"]
            new = _lookup(self.root,to)
            if new.exists():
                raise VaultError("rename destination already exists")
            new = _lookup(self.root,to,make_parents=True)
            path.rename(new)
            self.sizes[to] = self.sizes.pop(name)
        elif op == "delete":
            path.unlink()
            self.total_bytes -= self.sizes.pop(name)
        else:
            raise VaultError("unsupported mutation operation")
