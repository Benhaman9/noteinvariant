"""Small dependency-free CLI. Exit 0 pass, 1 failed expectations, 2 unsafe/invalid invocation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .contract import load, parse
from .engine import run, verify
from .inspect_plugin import inspect
from .manifest import compare, MAX_MANIFEST_BYTES
from .safety import VaultError, path_guard, read_json, write_new
from .workspace import prepare, snapshot, json_bytes

DEMO={
    "schemaVersion":1,"name":"Schema migration demo","seed":19,"generatedNotes":4,
    "fixtures":[{"path":"notes/legacy.md","content":"# Draft\nstatus: old\n"},
                {"path":"notes/unrelated.md","content":"# Do not modify\n"}],
    "steps":[{"op":"rename","path":"notes/legacy.md","to":"notes/migrated.md"},
             {"op":"write","path":"notes/migrated.md","content":"# Draft\nstatus: new\n"},
             {"op":"create","path":"notes/index.md","content":"[[migrated]]\n"}],
    "assertions":[{"op":"assert_text","path":"notes/migrated.md","content":"# Draft\nstatus: new\n"},
                  {"op":"assert_missing","path":"notes/legacy.md"},
                  {"op":"assert_text","path":"notes/unrelated.md","content":"# Do not modify\n"}],
    "expectedChanges":{"added":["notes/migrated.md","notes/index.md"],"deleted":["notes/legacy.md"],"modified":[]}
}

def parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(prog="noteinvariant",description="Integrity contracts for synthetic Obsidian vaults")
    p.add_argument("--version",action="version",version=f"%(prog)s {__version__}")
    commands=p.add_subparsers(dest="command",required=True)
    def command(name,help):
        sub=commands.add_parser(name,help=help)
        sub.add_argument("--json",action="store_true",help="emit structured JSON instead of text")
        return sub
    c=command("run","execute declarative filesystem operations on a new temporary vault"); c.add_argument("config",type=Path)
    c=command("prepare","create a new marked disposable workspace and baseline"); c.add_argument("config",type=Path); c.add_argument("workspace",type=Path)
    c=command("snapshot","snapshot a marked workspace (JSON)"); c.add_argument("workspace",type=Path); c.add_argument("--output",type=Path,help="new file only; defaults to stdout")
    c=command("verify","verify external changes and final assertions; does not execute steps"); c.add_argument("config",type=Path); c.add_argument("workspace",type=Path); c.add_argument("--before",type=Path,help="optional snapshot from the same workspace")
    c=command("compare","compare two manifests; exit 1 if changed"); c.add_argument("before",type=Path); c.add_argument("after",type=Path)
    c=command("inspect","check metadata in a plugin folder, without running the plugin"); c.add_argument("directory",type=Path); c.add_argument("--app-version",action="append",default=[])
    command("demo","run a bundled deterministic migration demonstration")
    return p

def _text(data: dict) -> str:
    mode=data.get("mode","manifest")
    lines=[f"{'PASS' if data.get('passed') else 'FAIL'} | {data.get('name',mode)} | {mode}"]
    if "workspace" in data:
        lines.append(f"Workspace: {data['workspace']}")
    if "changes" in data:
        change=data["changes"]
        for label, value in (("Actual",change.get("actual",change)),("Unexpected",change.get("unexpected",{})),("Missing expected",change.get("missing",{}))):
            for kind in ("added","modified","deleted"):
                paths=value.get(kind,[])
                if paths:
                    lines.append(f"{label} {kind} ({len(paths)}):")
                    lines.extend(f"  {p}" for p in paths)
        if any(change.get("allowedRuntimeChanges",{}).values()):
            lines.append("Allowed runtime metadata changes remain in the actual change list.")
    for row in data.get("steps",[])+data.get("assertions",[]):
        if not row["passed"]:
            lines.append(f"Failed {row['op']} {row['path']}: {row['error']}")
    if "metrics" in data:
        m=data["metrics"]
        lines.append(f"{m['elapsedMs']:.1f} ms elapsed | {m['peakPythonBytes']} peak Python bytes")
        lines.append(m["scope"])
    if mode=="external-unverified":
        lines.append("External modifications evaluated; application/runtime not independently verified.")
    if mode=="static-plugin-metadata":
        lines.append(data["scope"])
        for key in ("errors","warnings"):
            lines.extend(f"{key}: {msg}" for msg in data[key])
        lines.extend(f"{c['appVersion']}: {c['status']}" for c in data["compatibility"])
    return "\n".join(lines)

def main(argv: list[str]|None=None) -> int:
    args=parser().parse_args(argv)
    try:
        if args.command=="demo":
            result=run(parse(DEMO))
        elif args.command=="run":
            result=run(load(args.config))
        elif args.command=="prepare":
            workspace, baseline=prepare(load(args.config),args.workspace)
            result={"schemaVersion":1,"mode":"workspace-preparation","passed":True,
                    "workspace":str(workspace),"vault":str(workspace/"vault"),
                    "files":len(baseline["files"])}
        elif args.command=="snapshot":
            result=snapshot(args.workspace)
            if args.output:
                output=path_guard(args.output,missing=True)
                workspace=path_guard(args.workspace)
                if output.is_relative_to(workspace):
                    raise VaultError('snapshot output must be outside the workspace')
                write_new(output,json_bytes(result))
            else:
                sys.stdout.buffer.write(json_bytes(result))
            return 0
        elif args.command=="verify":
            result=verify(load(args.config),args.workspace,args.before)
        elif args.command=="compare":
            changes=compare(read_json(args.before,MAX_MANIFEST_BYTES),read_json(args.after,MAX_MANIFEST_BYTES))
            result={"schemaVersion":1,"mode":"manifest-comparison","passed":not any(changes.values()),"changes":changes}
        elif args.command=="inspect":
            result=inspect(args.directory,args.app_version)
        else:
            raise VaultError("unknown command")
        if args.json:
            sys.stdout.buffer.write(json_bytes(result))
        else:
            print(_text(result))
        return 0 if result["passed"] else 1
    except (VaultError,OSError,UnicodeError,RecursionError,ValueError) as e:
        msg=str(e) if isinstance(e,VaultError) else f"invalid input or filesystem operation failed ({type(e).__name__})"
        if args.json or args.command=="snapshot":
            sys.stdout.buffer.write(json_bytes({"schemaVersion":1,"mode":"error","passed":False,"error":msg}))
        else:
            print(f"ERROR: {msg}",file=sys.stderr)
        return 2
