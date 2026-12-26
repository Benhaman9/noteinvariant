"""Read-only verification of named, pinned GitHub archives. No repository code executes."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

REPOS = {
    "obsidian-pdf-digital-signature": "65811b0899a002428113bfa529e80740eb82987d",
    "unique-suite": "ca4bf9f163d0f82cc8c7901442a8dbd2667b11fd",
    "obsidian-security-patches": "94b96b213bcf8efbab5722aa5f12c57e40f79a60",
}
SECURITY_PLUGINS = (
    "dataview", "editing-toolbar", "numerals", "obsidian-excalidraw-plugin",
    "obsidian-functionplot", "obsidian-tasks-plugin", "table-editor-obsidian",
)
UNIQUE_SOURCE_SHA256 = "b2c77bf852ffe155659859c74373dc5b6b23c973cbc00afc1d0402a0dc869835"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def require(value, message):
    if not value:
        raise ValueError(message)

def open_archive(path, name):
    require(path.is_file() and not path.is_symlink(), "Expected a regular local archive")
    require(path.stat().st_size <= 30_000_000, "Archive compressed byte limit exceeded")
    archive=zipfile.ZipFile(path)
    try:
        expected=f"{name}-{REPOS[name]}/"
        entries=archive.infolist()
        require(0 < len(entries) <= 1000, "Archive entry limit exceeded")
        require(sum(e.file_size for e in entries) <= 40_000_000, "Archive expanded byte limit exceeded")
        names=set()
        for entry in entries:
            rel=entry.filename
            require(rel.startswith(expected), "Archive root does not match pinned revision")
            p=PurePosixPath(rel)
            require(".." not in p.parts and not p.is_absolute() and "\\" not in rel and "\x00" not in rel, "Unsafe archive path")
            require(rel not in names, "Duplicate ZIP entry")
            names.add(rel)
            mode=(entry.external_attr >> 16) & 0xffff
            require(stat.S_IFMT(mode) in (0, stat.S_IFDIR, stat.S_IFREG), "Archive contains special file or link")
            require(entry.file_size <= 8_000_000, "Archive entry byte limit exceeded")
        return archive, expected
    except Exception:
        archive.close()
        raise

def manifest_record(archive, prefix, path):
    fields=json.loads(archive.read(prefix+path+"manifest.json"))
    main=archive.read(prefix+path+"main.js")
    mandatory=("id","name","version","minAppVersion","description","author")
    for key in mandatory:
        require(isinstance(fields.get(key),str) and fields[key].strip(), f"Missing manifest field {path}:{key}")
    require(isinstance(fields.get("isDesktopOnly"), bool), f"Missing desktop flag {path}")
    require(bool(main), f"Empty bundle {path}")
    return {"path":path or ".",**{k:fields[k] for k in ("id","version","minAppVersion","isDesktopOnly")},
            "bundleBytes":len(main),"bundleSha256":digest(main)}

def audit(archives):
    result={"schemaVersion":1,"mode":"static-pinned-snapshot","projects":[],"checksPassed":True,
            "limitations":["No plugin code executed","minAppVersion is a manifest declaration, not a runtime compatibility verdict",
                           "Successful vendor hash checks are reproducibility checks, not a security certification"]}
    for name, commit in REPOS.items():
        path=archives/(name+".zip")
        archive,prefix=open_archive(path,name)
        with archive:
            project={"repository":"Benhaman9/"+name,"revision":commit,
                     "sourceUrl":f"https://github.com/Benhaman9/{name}/tree/{commit}",
                     "archiveSha256":digest(path.read_bytes()),"manifests":[]}
            if name=="obsidian-security-patches":
                lock=json.loads(archive.read(prefix+"upstream-lock.json"))
                require(set(lock)==set(SECURITY_PLUGINS),"Upstream lock entries changed")
                project["vendorBundleChecks"]=[]
                for plugin in SECURITY_PLUGINS:
                    project["manifests"].append(manifest_record(archive,prefix,"dist/"+plugin+"/"))
                    vendor=digest(archive.read(prefix+"vendor/"+plugin+"/main.js"))
                    require(vendor==lock[plugin]["sha256"], f"Unexpected vendor bundle digest: {plugin}")
                    project["vendorBundleChecks"].append({"id":plugin,"sha256":vendor,"matchesLock":True})
                    require(project["manifests"][-1]["id"] == plugin, f"Incorrect distribution identity: {plugin}")
                    require(project["manifests"][-1]["version"].startswith(lock[plugin]["version"]+"+security."),f"Unexpected distribution edition: {plugin}")
            else:
                project["manifests"].append(manifest_record(archive,prefix,""))
                pkg=json.loads(archive.read(prefix+"package.json"))
                require(pkg["version"]==project["manifests"][0]["version"],"Package manifest mismatch")
                project["packageVersionMatches"]=True
                if name=="unique-suite":
                    released=manifest_record(archive,prefix,"release/")
                    require(released["bundleSha256"]==project["manifests"][0]["bundleSha256"],"Root and packaged Unique bundles diverged")
                    require(archive.read(prefix+"release/manifest.json")==archive.read(prefix+"manifest.json"),"Root and release manifests diverged")
                    actual=digest(archive.read(prefix+"src/unique-core.js"))
                    require(actual==UNIQUE_SOURCE_SHA256,"Unique source differs from reviewed source")
                    project["releaseMatchesRoot"]=True
                    project["uniqueCoreSha256"]=actual
            result["projects"].append(project)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives",type=Path,help="Local directory containing three pinned archives; no downloads performed")
    args=parser.parse_args()
    try:
        print(json.dumps(audit(args.archives),indent=2,sort_keys=True))
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(2,f"Snapshot audit failed: {exc}\n")

if __name__=="__main__":
    main()
