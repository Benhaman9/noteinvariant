"""Versioned, strict declarative test contract."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .safety import (VaultError, relative, encoded, read_json, plain_int,
                     HARD_FILES, HARD_BYTES, HARD_STEPS)
OPS = {"create", "write", "append", "rename", "delete", "assert_text",
       "assert_exists", "assert_missing"}

def keys(obj: Any, allowed: set[str], required: set[str], where: str) -> dict:
    if not isinstance(obj, dict):
        raise VaultError(f"{where} must be an object")
    bad = set(obj) - allowed
    missing = required - set(obj)
    if bad or missing:
        raise VaultError(f"{where}: unsupported {sorted(bad)}, missing {sorted(missing)}")
    return obj

@dataclass(frozen=True)
class Limits:
    max_files: int = 2000
    max_bytes: int = 32 * 1024 * 1024
    max_step_ms: int = 3000
    max_elapsed_ms: int = 60000

def parse_limits(raw: Any) -> Limits:
    obj = keys(raw, {"maxFiles", "maxBytes", "maxStepMs", "maxElapsedMs"}, set(), "limits")
    return Limits(
        plain_int(obj.get("maxFiles", 2000), "maxFiles", 1, HARD_FILES),
        plain_int(obj.get("maxBytes", 32 * 1024 * 1024), "maxBytes", 1, HARD_BYTES),
        plain_int(obj.get("maxStepMs", 3000), "maxStepMs", 1, 120000),
        plain_int(obj.get("maxElapsedMs", 60000), "maxElapsedMs", 1, 300000),
    )

@dataclass(frozen=True)
class Contract:
    name: str
    seed: int
    fixtures: tuple[tuple[str, bytes], ...]
    steps: tuple[dict[str, Any], ...]
    assertions: tuple[dict[str, Any], ...]
    expected: dict[str, list[str]]
    allowed_runtime: tuple[str, ...]
    limits: Limits
    digest: str

def _paths(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > HARD_FILES:
        raise VaultError(f"{label} must be a bounded list")
    entries = [relative(p) for p in value]
    if len(set(entries)) != len(entries):
        raise VaultError(f"{label} includes duplicate paths")
    if len(set(p.casefold() for p in entries)) != len(entries):
        raise VaultError(f"{label} includes case-colliding paths; portable contracts require distinct case-folded paths")
    return sorted(entries)

def parse(raw: Any) -> Contract:
    d = keys(raw, {"schemaVersion", "name", "seed", "generatedNotes", "fixtures", "steps",
                   "expectedChanges", "limits", "assertions", "allowedRuntimeChanges"}, {"schemaVersion", "name", "expectedChanges"}, "contract")
    plain_int(d["schemaVersion"], "schemaVersion", 1, 1)
    if not isinstance(d["name"], str) or not d["name"].strip() or len(d["name"]) > 120 or any(ord(c) < 32 for c in d["name"]):
        raise VaultError("name must be printable text, 1–120 characters")
    seed = plain_int(d.get("seed", 1), "seed", 0, 2**32-1)
    limits = parse_limits(d.get("limits", {}))
    n = plain_int(d.get("generatedNotes", 0), "generatedNotes", 0, limits.max_files)
    fixtures_raw = d.get("fixtures", [])
    if not isinstance(fixtures_raw, list) or len(fixtures_raw) + n > limits.max_files:
        raise VaultError("fixture count exceeds limit")
    fixtures: list[tuple[str, bytes]] = []
    for i in range(n):
        token = hashlib.sha256(f"{seed}:{i}".encode()).hexdigest()[:16]
        next_note = f"Note-{(i + 1) % n:05d}"
        path = f"generated/Note-{i:05d}.md"
        body = f"---\nsynthetic: true\nseed: {seed}\n---\n# Synthetic note {i}\n\nFixture {token}: [[{next_note}]]\n"
        fixtures.append((path, body.encode()))
    for fixture in fixtures_raw:
        f = keys(fixture, {"path", "content"}, {"path", "content"}, "fixture")
        fixtures.append((relative(f["path"]), encoded(f["content"])))
    if sum(len(content) for _, content in fixtures) > limits.max_bytes:
        raise VaultError("fixture content exceeds byte limit")
    seen: dict[str, str] = {}
    file_set: set[str] = set()
    for path, _ in fixtures:
        current = []
        for part in path.split("/"):
            current.append(part)
            prefix = "/".join(current)
            folded = prefix.casefold()
            if folded in seen and seen[folded] != prefix:
                raise VaultError(f"case-colliding fixture paths: {prefix!r}")
            seen[folded] = prefix
        if path.casefold() in file_set:
            raise VaultError(f"duplicate fixture path: {path!r}")
        file_set.add(path.casefold())
    for path in file_set:
        parts = path.split("/")
        if any("/".join(parts[:i]) in file_set for i in range(1, len(parts))):
            raise VaultError("fixture file/directory conflict")
    def parse_steps(rawsteps: Any, final: bool = False) -> list[dict[str, Any]]:
        steps = []
        if not isinstance(rawsteps, list) or len(rawsteps) > HARD_STEPS:
            raise VaultError("steps must be a bounded list")
        for i, step in enumerate(rawsteps):
            s = keys(step, {"op", "path", "content", "to"}, {"op", "path"}, f"step {i+1}")
            op = s["op"]
            if not isinstance(op, str) or op not in OPS:
                raise VaultError(f"step {i+1}: unknown operation")
            if final and not op.startswith("assert_"):
                raise VaultError("final assertions must be assertion operations")
            extra = {"content"} if op in {"create", "write", "append", "assert_text"} else {"to"} if op == "rename" else set()
            keys(s, {"op", "path"} | extra, {"op", "path"} | extra, f"step {i+1}")
            relative(s["path"])
            if "content" in extra and len(encoded(s["content"])) > limits.max_bytes:
                raise VaultError("step content exceeds byte limit")
            if "to" in extra:
                relative(s["to"])
            steps.append(s.copy())
        return steps
    steps = parse_steps(d.get("steps", []))
    assertions = parse_steps(d.get("assertions", []), final=True)
    if len(steps) + len(assertions) > HARD_STEPS:
        raise VaultError("steps and assertions exceed combined limit")
    exp = keys(d["expectedChanges"], {"added","modified","deleted"}, set(), "expectedChanges")
    expected = {kind: _paths(exp.get(kind, []), kind) for kind in ("added", "modified", "deleted")}
    exact_paths = [p for group in expected.values() for p in group]
    if len(set(exact_paths)) != len(exact_paths):
        raise VaultError("one path cannot be expected in multiple change categories")
    allpaths = [p.casefold() for p in exact_paths]
    if len(set(allpaths)) != len(allpaths):
        raise VaultError("expectedChanges contains case-colliding paths across categories; case-only renames are unsupported in portable contracts")
    allowed_runtime = tuple(_paths(d.get("allowedRuntimeChanges", []), "allowedRuntimeChanges"))
    if set(allowed_runtime) - {".obsidian/workspace.json", ".obsidian/workspace-mobile.json"}:
        raise VaultError("allowedRuntimeChanges accepts exact Obsidian workspace metadata paths only")
    if set(allowed_runtime) & set(allpaths):
        raise VaultError("runtime metadata paths cannot also be required changes")
    digest = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=True, separators=(",",":"), allow_nan=False).encode()).hexdigest()
    return Contract(d["name"], seed, tuple(sorted(fixtures)), tuple(steps), tuple(assertions), expected, allowed_runtime, limits, digest)

def load(path: Path) -> Contract:
    return parse(read_json(path))
