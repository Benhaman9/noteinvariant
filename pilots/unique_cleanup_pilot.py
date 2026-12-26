"""Run the two reviewed, digest-pinned Unique Suite cleanup fragments with mocked APIs.

This is source-function integration, not an Obsidian runtime test. Node's VM is
not a security sandbox: only the exact reviewed fragment digests are permitted,
the mock has no host objects, and no plugin install/build/main.js is executed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from audit_snapshots import open_archive, UNIQUE_SOURCE_SHA256

HERE=Path(__file__).resolve().parent
HELPER_SHA="f6972dc4f61de30ba2b5cb1547f733c5d6aab4b66172335a08cce24b28b95e53"
METHOD_SHA="46ff17c0d493d00dfbb232764eb863eb6395dc2e72ca4438afd86298de41ad5b"
DIARY="Diario/2026-10/2026-10-16.md"
TARGET="Folder/Note.md"
CANARY="Other/Note.md"

def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def fragment(archives):
    archive,prefix=open_archive(archives/"unique-suite.zip","unique-suite")
    with archive:
        source=archive.read(prefix+"src/unique-core.js")
    if hashlib.sha256(source).hexdigest()!=UNIQUE_SOURCE_SHA256:
        raise ValueError("Source differs from the reviewed Unique Suite revision; review again before running")
    text=source.decode("utf-8")
    h=text[text.index("function removeLinkFromContent("):text.index("function isDailyNoteEmpty(")]
    start=text.index("  async handleFileDeletion(")
    m=text[start:text.index("  async cleanEmptyDailyNotes(",start)]
    if sha(h)!=HELPER_SHA or sha(m)!=METHOD_SHA:
        raise ValueError("Cleanup fragment differs from reviewed code")
    return h,m

NODE_HARNESS=r"""
const vm = require('node:vm'), fs = require('node:fs');
(async () => {
  const input = JSON.parse(fs.readFileSync(0, 'utf8'));
  const ctx = vm.createContext(Object.create(null), {codeGeneration:{strings:false,wasm:false}});
  // The only inputs are JSON scalars / data; no process, require, host API, or host objects in ctx.
  const fixture = JSON.stringify(input.files);
  const code = `
    const files = new Map(Object.entries(${fixture}));
    const diary = ${JSON.stringify(input.diary)};
    const target = ${JSON.stringify(input.target)};
    const allModified = [];
    const getScopedMarkdownFiles = (_, roots) =>
      Array.from(files.keys()).filter(p => roots.some(r => p.startsWith(r + '/'))).map(path => ({path}));
    const escapeRegExp = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const withoutExtension = value => value.replace(/\\.md$/i, '');
    ${input.helper}
    class Plugin {
      ${input.method}
      isDailyFile(f) { return f.path === diary; }
      getLastClassPath() { return 'unrelated.md'; }
      setLastClassPath() { throw new Error('Unexpected local state mutation'); }
    }
    (async () => {
      const plugin = new Plugin();
      plugin.app = {
        vault: {
          read: async f => files.get(f.path),
          modify: async (f, v) => { files.set(f.path, v); allModified.push(f.path); }
        },
        metadataCache:{getFileCache:()=>({})},
      };
      files.delete(target);  // The user action that triggers the reviewed handler.
      await plugin.handleFileDeletion(target,'Note');
      return JSON.stringify({files:Object.fromEntries(files), allModified});
    })();
  `;
  const returned = await vm.runInContext(code, ctx, {timeout:1000});
  process.stdout.write(returned);
})().catch(e=>{process.stderr.write(String(e));process.exitCode=2});
"""
# Avoid a template literal's interpolation of the regex's literal dollar/braces.
NODE_HARNESS=NODE_HARNESS.replace("value.replace(/[.*+?^${}()|[", "value.replace(/[.*+?^\\${}()|[")

def execute_fragments(archives, config, node):
    helper,method=fragment(archives)
    payload={"helper":helper,"method":method,"files":{x["path"]:x["content"] for x in config["fixtures"]},
             "diary":DIARY,"target":TARGET}
    cmd=[node,"--permission","--max-old-space-size=64","-e",NODE_HARNESS]
    result=subprocess.run(cmd,input=json.dumps(payload),text=True,capture_output=True,timeout=10,
                          env={"PATH":os.defpath,"LANG":"C.UTF-8","HOME":"/nonexistent"},
                          cwd="/")
    if result.returncode!=0:
        raise RuntimeError(f"Reviewed source fragments failed ({result.returncode}): {result.stderr[:500]}")
    after=json.loads(result.stdout)
    expected=dict(payload["files"])
    expected.pop(TARGET)
    expected[DIARY]=next(x["content"] for x in config["assertions"] if x["op"]=="assert_text" and x["path"]==DIARY)
    if after["files"]!=expected or after["allModified"]!=[DIARY]:
        raise AssertionError("Actual reviewed source fragment did not preserve the expected synthetic vault")
    return after

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives",type=Path)
    p.add_argument("--cli",help="Optional absolute path to installed NoteInvariant CLI; execute prepare and verify twice")
    p.add_argument("--fragment-only",action="store_true",help="Run the reviewed source only; no NoteInvariant CLI integration")
    args=p.parse_args()
    if not args.cli and not args.fragment_only:
        p.error("Supply --cli or --fragment-only explicitly")
    node=shutil.which("node")
    if not node: p.error("Node.js 22+ with --permission is required")
    cfg_path=HERE/"examples"/"unique-cleanup.json"
    config=json.loads(cfg_path.read_text())
    actual=execute_fragments(args.archives,config,node)
    summary={"mode":"reviewed-source-fragments-with-mocked-api","revision":"ca4bf9f163d0f82cc8c7901442a8dbd2667b11fd",
             "actualFunctionExecuted":True,"actualObsidianExecuted":False,
             "modifiedByHandler":actual["allModified"],"targetRemoved":TARGET not in actual["files"],"unrelatedNotePreserved":CANARY in actual["files"]}
    if args.cli:
        cli=str(Path(args.cli).resolve())
        if not Path(cli).is_file(): p.error("--cli must name a local executable")
        with tempfile.TemporaryDirectory(prefix="noteinvariant-unique-pilot-") as t:
            root=Path(t)/"workspace"
            prepared=subprocess.run([cli,"prepare",str(cfg_path),str(root)],text=True,capture_output=True,timeout=20)
            if prepared.returncode: raise RuntimeError(prepared.stderr or prepared.stdout)
            vault=root/"vault"
            # Only the temporary vault created by NoteInvariant; exact original fixture names.
            (vault/TARGET).unlink()
            (vault/DIARY).write_bytes(actual["files"][DIARY].encode("utf-8"))
            verified=subprocess.run([cli,"verify",str(cfg_path),str(root),"--json"],text=True,capture_output=True,timeout=20)
            if verified.returncode!=0: raise AssertionError("NoteInvariant rejected expected actual cleanup: "+verified.stdout+verified.stderr)
            (vault/CANARY).unlink() # deliberate regression injection, not a claim of a project bug
            failed=subprocess.run([cli,"verify",str(cfg_path),str(root),"--json"],text=True,capture_output=True,timeout=20)
            if failed.returncode!=1: raise AssertionError("NoteInvariant did not detect injected unrelated deletion: "+failed.stdout+failed.stderr)
            summary["noteInvariant"]={"expectedCleanupExit":verified.returncode,"injectedRegressionExit":failed.returncode,
                                      "expectedCleanupReport":json.loads(verified.stdout),"injectedRegressionReport":json.loads(failed.stdout)}
    print(json.dumps(summary,indent=2,sort_keys=True))

if __name__=="__main__":main()
