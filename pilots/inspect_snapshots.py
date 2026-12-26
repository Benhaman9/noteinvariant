"""Run NoteInvariant static inspect on selected pinned manifest/bundle entries only."""
import argparse,json,subprocess,tempfile
from pathlib import Path
from audit_snapshots import REPOS, SECURITY_PLUGINS, open_archive

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives",type=Path)
    parser.add_argument("--cli",required=True,type=Path)
    args=parser.parse_args()
    cli=args.cli.resolve()
    if not cli.is_file():parser.error("CLI executable does not exist")
    results=[]
    with tempfile.TemporaryDirectory(prefix="noteinvariant-static-pilot-") as tmp:
        for name,commit in REPOS.items():
            archive,root=open_archive(args.archives/(name+".zip"),name)
            with archive:
                folders=["dist/"+i+"/" for i in SECURITY_PLUGINS] if name=="obsidian-security-patches" else [""]
                for prefix in folders:
                    # Never extract arbitrary filenames, and never execute main.js.
                    artifact=Path(tmp)/str(len(results))
                    artifact.mkdir()
                    for file in ("manifest.json","main.js","versions.json"):
                        entry=root+prefix+file
                        if entry in archive.namelist():
                            (artifact/file).write_bytes(archive.read(entry))
                    desired=["1.0.0","1.8.7","1.11.5","1.13.0"]
                    invocation=[str(cli),"inspect",str(artifact),"--json"]
                    for target in desired:invocation.extend(("--app-version",target))
                    completed=subprocess.run(invocation,text=True,capture_output=True,timeout=20)
                    if completed.returncode not in (0,1):
                        raise RuntimeError(f"Inspect failed incorrectly: {completed.stderr[:500]}")
                    report=json.loads(completed.stdout)
                    if not report["mainJsPresent"]:raise AssertionError("Bundle missing")
                    results.append({"repository":"Benhaman9/"+name,"revision":commit,"path":prefix or ".",
                                    "exit":completed.returncode,"report":report})
    print(json.dumps(results,indent=2,sort_keys=True))

if __name__=="__main__":main()
