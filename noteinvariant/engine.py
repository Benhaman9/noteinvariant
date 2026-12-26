"""Test orchestration. No imports of or execution of plugin code."""
from __future__ import annotations

import tempfile
import time
import tracemalloc
from pathlib import Path

from .contract import Contract
from .manifest import (scan, compare, evaluate, deadline_check, MAX_MANIFEST_BYTES,
                       validate_manifest)
from .safety import VaultError, read_json
from .workspace import prepare, opened, MutationSession

def metrics(start: float, cpu_start: float) -> dict:
    return {"elapsedMs": round((time.monotonic()-start)*1000,3),
            "cpuMs": round((time.process_time()-cpu_start)*1000,3),
            "peakPythonBytes": tracemalloc.get_traced_memory()[1],
            "scope": "NoteInvariant Python process; not Obsidian/plugin process"}

def _steps(session: MutationSession, steps: tuple[dict,...], deadline: float, max_ms: int) -> list[dict]:
    result = []
    for index, step in enumerate(steps,1):
        start = time.monotonic()
        record = {"index":index,"op":step["op"],"path":step["path"],"passed":True}
        try:
            deadline_check(deadline)
            session.op(step)
            deadline_check(deadline)
            if (time.monotonic()-start)*1000 > max_ms:
                raise VaultError("step exceeded time budget")
        except (VaultError, OSError) as e:
            # Avoid including arbitrary file contents or absolute paths in reports.
            record.update(passed=False,error=str(e) if isinstance(e,VaultError) else f"filesystem operation failed ({type(e).__name__})")
        record["elapsedMs"] = round((time.monotonic()-start)*1000,3)
        result.append(record)
        if not record["passed"]:
            break
    return result

def _report(contract: Contract, mode: str, baseline: dict, current: dict,
            steps: list[dict], assertions: list[dict], start: float, cpu: float) -> dict:
    check = evaluate(compare(baseline,current),contract.expected,contract.allowed_runtime)
    ms = metrics(start,cpu)
    expected_steps = len(contract.steps) if mode == "declarative-filesystem" else 0
    passed = (check["passed"] and len(steps)==expected_steps and len(assertions)==len(contract.assertions)
              and all(s["passed"] for s in steps+assertions) and ms["elapsedMs"] <= contract.limits.max_elapsed_ms)
    return {"schemaVersion":1,"name":contract.name,"mode":mode,"passed":passed,
            "steps":steps,"assertions":assertions,"changes":check,
            "metrics":ms,"limits":{"maxFiles":contract.limits.max_files,"maxBytes":contract.limits.max_bytes,
                                    "maxStepMs":contract.limits.max_step_ms,"maxElapsedMs":contract.limits.max_elapsed_ms},
            "before":{"files":len(baseline["files"]),"bytes":sum(f["size"] for f in baseline["files"])},
            "after":{"files":len(current["files"]),"bytes":sum(f["size"] for f in current["files"])}}

def run(contract: Contract) -> dict:
    tracemalloc.start()
    start, cpu = time.monotonic(), time.process_time()
    deadline = start + contract.limits.max_elapsed_ms/1000
    try:
        with tempfile.TemporaryDirectory(prefix="noteinvariant-") as temp:
            workspace, baseline = prepare(contract,Path(temp).resolve()/"workspace")
            root, _, _ = opened(workspace)
            session = MutationSession(root, baseline, contract.limits)
            steps = _steps(session,contract.steps,deadline,contract.limits.max_step_ms)
            assertions = _steps(session,contract.assertions,deadline,contract.limits.max_step_ms) if all(s["passed"] for s in steps) else []
            # On timeout fail closed; no further filesystem reads beyond configured deadline.
            current = scan(root,contract.limits,deadline)
            return _report(contract,"declarative-filesystem",baseline,current,steps,assertions,start,cpu)
    finally:
        tracemalloc.stop()

def verify(contract: Contract, workspace: Path, before: Path | None = None) -> dict:
    tracemalloc.start()
    start,cpu = time.monotonic(),time.process_time()
    deadline = start + contract.limits.max_elapsed_ms/1000
    try:
        root,d,stored_limits = opened(workspace)
        if d["contractSha256"] != contract.digest or stored_limits != contract.limits:
            raise VaultError("workspace belongs to a different contract")
        baseline = d["baseline"] if before is None else validate_manifest(read_json(before,MAX_MANIFEST_BYTES))
        if any(baseline.get(k) != d[k] for k in ("workspaceId","contractSha256")):
            raise VaultError("snapshot belongs to a different workspace or contract")
        if len(baseline["files"]) > contract.limits.max_files or sum(f["size"] for f in baseline["files"]) > contract.limits.max_bytes:
            raise VaultError("baseline exceeds configured limits")
        current = scan(root,contract.limits,deadline)
        session = MutationSession(root,current,contract.limits)
        assertions = _steps(session,contract.assertions,deadline,contract.limits.max_step_ms)
        return _report(contract,"external-unverified",baseline,current,[],assertions,start,cpu)
    finally:
        tracemalloc.stop()
