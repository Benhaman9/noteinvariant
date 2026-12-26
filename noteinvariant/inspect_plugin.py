"""Read a plugin's public manifest metadata without running or importing code."""
from __future__ import annotations

import re
from pathlib import Path

from .safety import VaultError, path_guard, read_json, checked_regular

SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?\Z")

def _semver(s: object) -> bool:
    if not isinstance(s,str) or len(s)>120:
        raise VaultError("plugin version must be SemVer")
    m=SEMVER.fullmatch(s)
    if not m or (m[4] and any(x.isdigit() and len(x)>1 and x.startswith("0") for x in m[4].split("."))):
        raise VaultError("plugin version must be SemVer")
    return bool(m[4] or m[5])

VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
def _version(s: object) -> tuple[int,...]:
    if not isinstance(s, str) or len(s) > 40 or not VERSION.fullmatch(s):
        raise VaultError("version must be numeric major.minor.patch")
    return tuple(map(int,s.split(".")))

def inspect(directory: Path, versions: list[str]) -> dict:
    directory = path_guard(directory)
    if not directory.is_dir():
        raise VaultError("plugin directory must exist")
    manifest_path = directory/"manifest.json"
    raw = read_json(manifest_path,1024*1024)
    if not isinstance(raw,dict):
        raise VaultError("plugin manifest must be an object")
    errors=[]; warnings=[]
    for key in ("id","name","description","author"):
        value=raw.get(key)
        if not isinstance(value,str) or not value.strip() or len(value)>4000:
            errors.append(f"missing or malformed {key}")
    if type(raw.get("isDesktopOnly")) is not bool:
        errors.append("missing or malformed isDesktopOnly")
    version_ok=True
    try:
        if _semver(raw.get("version")):
            warnings.append("plugin version has SemVer prerelease/build labels; verify your distribution policy")
    except VaultError: errors.append("version is not valid SemVer"); version_ok=False
    minimum=None
    try: minimum=_version(raw.get("minAppVersion"))
    except VaultError: errors.append("minAppVersion is not numeric major.minor.patch")
    artifact=directory/"main.js"
    artifact_present=False
    if artifact.exists() or artifact.is_symlink():
        checked_regular(path_guard(artifact))
        artifact_present=True
    else:
        warnings.append("main.js absent; source may require building")
    compat=[]
    for value in versions:
        candidate=_version(value)
        compat.append({"appVersion":value,
                       "status":"unknown" if minimum is None else "below-declared-minimum" if candidate<minimum else "meets-declared-minimum"})
    version_file=directory/"versions.json"
    mappings=None
    if version_file.exists() or version_file.is_symlink():
        version_map=read_json(version_file,1024*1024)
        if not isinstance(version_map,dict):
            errors.append("versions.json must be an object")
        else:
            mappings=len(version_map)
            for key,value in version_map.items():
                try: _semver(key); _version(value)
                except VaultError: errors.append("versions.json contains a malformed version mapping"); break
            if version_ok and raw.get("version") in version_map and version_map[raw["version"]]!=raw.get("minAppVersion"):
                errors.append("versions.json disagrees with manifest minAppVersion")
    return {"schemaVersion":1,"mode":"static-plugin-metadata","passed":not errors,
            "plugin":{k:raw.get(k) if isinstance(raw.get(k),(str,bool)) else None for k in ("id","name","version","minAppVersion","isDesktopOnly")},
            "mainJsPresent":artifact_present,"versionMappings":mappings,
            "compatibility":compat,"errors":errors,"warnings":warnings,
            "scope":"Declared metadata only. Neither runtime compatibility nor plugin safety was tested."}
