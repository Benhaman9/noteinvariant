"""Fast unit and isolated integration tests with no third-party execution."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from noteinvariant.cli import DEMO
from noteinvariant.contract import parse
from noteinvariant.engine import run, verify
from noteinvariant.manifest import scan, compare, validate_manifest, evaluate
from noteinvariant.safety import VaultError, relative, read_json, write_new
from noteinvariant.workspace import prepare, snapshot

def cfg(**kwargs):
    return {"schemaVersion":1,"name":"test","fixtures":[{"path":"notes/a.md","content":"alpha"}],
            "expectedChanges":{},**kwargs}

class ContractTest(unittest.TestCase):
    def test_valid_portable(self):
        for path in ("README.md","a/b/é.md",".obsidian/plugins/demo/main.js","中文.md","a b.md"):
            self.assertEqual(relative(path),path)
    def test_unsafe_relative_paths(self):
        for path in ("","../a","/etc/passwd","a//b","a/./b","a/../b","a\\b","C:a","a:n","a?","a.", "a ",
                     "nul.md","lpt1","COM1.txt","NUL .txt","CON .md","CONIN$","CONOUT$.md",
                     "a\x00.txt","a\ud800","a\u202e.txt","e\u0301.md","x/"*33+"a"):
            with self.subTest(path=repr(path)),self.assertRaises(VaultError): relative(path)
    def test_invalid_json_object(self):
        for d in ({},cfg(schemaVersion=True),cfg(schemaVersion=2),cfg(seed=-1),cfg(seed=True),
                  cfg(unknown=True),cfg(limits={"maxBytes":0}),cfg(limits={"maxFiles":20001}),
                  cfg(limits={"unknown":1}),cfg(name=""),cfg(steps=[{"op":"exec","path":"a"}]),
                  cfg(assertions=[{"op":"delete","path":"a"}]),
                  cfg(steps=[{"op":"rename","path":"a"}]),
                  cfg(steps=[{"op":"delete","path":"a","content":"extra"}]),
                  cfg(expectedChanges={"deleted":["a"],"added":["a"]}),
                  cfg(allowedRuntimeChanges=["notes/a.md"])):
            with self.subTest(d=d),self.assertRaises(VaultError): parse(d)
    def test_case_collisions(self):
        for paths in (["a.md","A.md"],["folder/a.md","Folder/b.md"],["folder","folder/a.md"],
                      ["folder","Folder/a.md"]):
            with self.subTest(paths=paths),self.assertRaises(VaultError):
                parse(cfg(fixtures=[{"path":p,"content":"x"} for p in paths]))
    def test_expected_change_collision_diagnostics(self):
        # Test every disjoint pair of categories in both orders and Unicode casefold.
        kinds = ("added", "modified", "deleted")
        for first in kinds:
            for second in kinds:
                if first == second:
                    continue
                with self.subTest(first=first, second=second):
                    with self.assertRaisesRegex(VaultError, "one path cannot"):
                        parse(cfg(expectedChanges={first:["old.md"],second:["old.md"]}))
                    for a,b in (("old.md","Old.md"),("straße.md","STRASSE.md")):
                        with self.assertRaisesRegex(VaultError,"case-colliding paths across categories"):
                            parse(cfg(expectedChanges={first:[a],second:[b]}))
                    self.assertEqual(parse(cfg(expectedChanges={first:["old.md"],second:["new.md"]})).expected[first],["old.md"])
        for kind in kinds:
            with self.subTest(kind=kind):
                with self.assertRaisesRegex(VaultError,"includes duplicate paths"):
                    parse(cfg(expectedChanges={kind:["old.md","old.md"]}))
                with self.assertRaisesRegex(VaultError,"includes case-colliding paths"):
                    parse(cfg(expectedChanges={kind:["old.md","Old.md"]}))
    def test_generated_reproducibility(self):
        a=parse(cfg(generatedNotes=20,seed=123))
        b=parse(cfg(generatedNotes=20,seed=123))
        c=parse(cfg(generatedNotes=20,seed=124))
        self.assertEqual(a.fixtures,b.fixtures); self.assertNotEqual(a.fixtures,c.fixtures)
        self.assertEqual(a.digest,b.digest)
    def test_fixture_budget(self):
        with self.assertRaises(VaultError): parse(cfg(limits={"maxFiles":1},generatedNotes=1))
        with self.assertRaises(VaultError): parse(cfg(limits={"maxBytes":4}))
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()/"a.json"
            p.write_text('{"foo":1,"foo":2}')
            with self.assertRaises(VaultError): read_json(p)
    def test_json_nan_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()/"a.json"
            p.write_text('{"foo":NaN}')
            with self.assertRaises(VaultError): read_json(p)

class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name).resolve()
    def tearDown(self): self.tmp.cleanup()
    def test_demo(self):
        result=run(parse(DEMO))
        self.assertTrue(result["passed"])
        self.assertEqual(result["before"]["files"],6)
        self.assertEqual(result["after"]["files"],7)
    def test_crud(self):
        d=cfg(steps=[{"op":"append","path":"notes/a.md","content":" beta"},
                     {"op":"create","path":"notes/b.md","content":"new"},
                     {"op":"rename","path":"notes/b.md","to":"notes/c.md"},
                     {"op":"delete","path":"notes/c.md"}],
              expectedChanges={"modified":["notes/a.md"]},
              assertions=[{"op":"assert_text","path":"notes/a.md","content":"alpha beta"},
                          {"op":"assert_missing","path":"notes/c.md"}])
        self.assertTrue(run(parse(d))["passed"])
    def test_unexpected_deletion(self):
        d=cfg(steps=[{"op":"delete","path":"notes/a.md"}])
        result=run(parse(d)); self.assertFalse(result["passed"])
        self.assertEqual(result["changes"]["unexpected"]["deleted"],["notes/a.md"])
    def test_missing_expected_change(self):
        result=run(parse(cfg(expectedChanges={"modified":["notes/a.md"]})))
        self.assertFalse(result["passed"])
        self.assertEqual(result["changes"]["missing"]["modified"],["notes/a.md"])
    def test_failed_assertion(self):
        d=cfg(assertions=[{"op":"assert_text","path":"notes/a.md","content":"wrong"}])
        result=run(parse(d)); self.assertFalse(result["passed"])
        self.assertFalse(result["assertions"][0]["passed"])
        self.assertNotIn("alpha",json.dumps(result))
    def test_no_overwrite(self):
        result=run(parse(cfg(steps=[{"op":"create","path":"notes/a.md","content":"oops"}])))
        self.assertFalse(result["passed"]); self.assertEqual(result["changes"]["actual"],{"added":[],"modified":[],"deleted":[]})
    def test_rename_no_overwrite(self):
        result=run(parse(cfg(fixtures=[{"path":"a","content":"a"},{"path":"b","content":"b"}],
                            steps=[{"op":"rename","path":"a","to":"b"}])))
        self.assertFalse(result["passed"]); self.assertFalse(any(result["changes"]["actual"].values()))
    def test_budget_reject_before_mutation(self):
        result=run(parse(cfg(limits={"maxBytes":5},steps=[{"op":"append","path":"notes/a.md","content":"x"}])))
        self.assertFalse(result["passed"]); self.assertFalse(any(result["changes"]["actual"].values()))
    def test_file_budget(self):
        result=run(parse(cfg(limits={"maxFiles":1},steps=[{"op":"create","path":"notes/b.md","content":""}])))
        self.assertFalse(result["passed"]); self.assertFalse(any(result["changes"]["actual"].values()))
    def test_cross_case_step(self):
        result=run(parse(cfg(steps=[{"op":"create","path":"Notes/b.md","content":"x"}])))
        self.assertFalse(result["passed"])
    def test_external_actual_changes_and_assertions(self):
        c=parse(cfg(expectedChanges={"modified":["notes/a.md"]},
                    assertions=[{"op":"assert_text","path":"notes/a.md","content":"beta"}],
                    steps=[{"op":"delete","path":"notes/a.md"}]))
        w,_=prepare(c,self.path/"work")
        (w/"vault/notes/a.md").write_text("beta")
        r=verify(c,w); self.assertTrue(r["passed"])
        self.assertEqual(r["mode"],"external-unverified"); self.assertEqual(r["steps"],[])
        (w/"vault/notes/a.md").write_text("gamma")
        self.assertFalse(verify(c,w)["passed"])
    def test_workspace_existing_refused(self):
        w=self.path/"work"; w.mkdir()
        (w/"private.txt").write_text("untouched")
        with self.assertRaises(VaultError): prepare(parse(cfg()),w)
        self.assertEqual((w/"private.txt").read_text(),"untouched")
        with self.assertRaises(VaultError): snapshot(w)
    def test_binding_mismatch(self):
        w,_=prepare(parse(cfg()),self.path/"one")
        with self.assertRaises(VaultError): verify(parse(cfg(name="different")),w)
        w2,_=prepare(parse(cfg()),self.path/"two")
        baseline=self.path/"before.json"
        baseline.write_text(json.dumps(snapshot(w)))
        with self.assertRaises(VaultError): verify(parse(cfg()),w2,baseline)
    def test_baseline_after_boot(self):
        c=parse(cfg(expectedChanges={"modified":["notes/a.md"]}))
        w,_=prepare(c,self.path/"work")
        (w/"vault/.obsidian").mkdir()
        (w/"vault/.obsidian/app.json").write_text("{}")
        base=self.path/"before.json"; base.write_text(json.dumps(snapshot(w)))
        (w/"vault/notes/a.md").write_text("updated")
        self.assertFalse(verify(c,w)["passed"])
        self.assertTrue(verify(c,w,base)["passed"])
    def test_exact_runtime_allowance(self):
        c=parse(cfg(allowedRuntimeChanges=[".obsidian/workspace.json"]))
        w,_=prepare(c,self.path/"work")
        (w/"vault/.obsidian").mkdir()
        (w/"vault/.obsidian/workspace.json").write_text("{}")
        r=verify(c,w); self.assertTrue(r["passed"])
        self.assertEqual(r["changes"]["actual"]["added"],[".obsidian/workspace.json"])
        (w/"vault/.obsidian/other.json").write_text("{}")
        self.assertFalse(verify(c,w)["passed"])
    def test_replaced_directory(self):
        c=parse(cfg())
        w,_=prepare(c,self.path/"work")
        (w/"vault").rename(w/"old")
        (w/"vault").mkdir()
        with self.assertRaises(VaultError): snapshot(w)
    def test_symlink_refusal(self):
        c=parse(cfg())
        w,_=prepare(c,self.path/"work")
        target=self.path/"outside"; target.write_text("outside")
        try: (w/"vault/link").symlink_to(target)
        except (OSError,NotImplementedError): self.skipTest("symlinks not supported")
        with self.assertRaises(VaultError): snapshot(w)
        self.assertEqual(target.read_text(),"outside")
    def test_hardlink_refused(self):
        w,_=prepare(parse(cfg()),self.path/"work")
        target=self.path/"outside"; target.write_text("outside")
        try: os.link(target,w/"vault/linked")
        except OSError: self.skipTest("hardlinks unavailable")
        with self.assertRaises(VaultError): snapshot(w)
    @unittest.skipUnless(hasattr(os,"mkfifo"),"FIFO unavailable")
    def test_fifo_refused(self):
        w,_=prepare(parse(cfg()),self.path/"work")
        os.mkfifo(w/"vault/pipe")
        with self.assertRaises(VaultError): snapshot(w)
    def test_snapshot_deterministic(self):
        c=parse(cfg(generatedNotes=40))
        a,ab=prepare(c,self.path/"a")
        b,bb=prepare(c,self.path/"b")
        self.assertEqual(ab["files"],bb["files"])
        self.assertFalse(any(compare(snapshot(a),snapshot(b)).values()))
    def test_byte_changes_same_size(self):
        w,base=prepare(parse(cfg()),self.path/"work")
        (w/"vault/notes/a.md").write_text("omega")
        self.assertEqual(compare(base,snapshot(w))["modified"],["notes/a.md"])
    def test_binary_file_hash(self):
        w,base=prepare(parse(cfg()),self.path/"work")
        (w/"vault/binary").write_bytes(bytes(range(256)))
        self.assertEqual(compare(base,snapshot(w))["added"],["binary"])
    def test_file_count_after_external(self):
        w,_=prepare(parse(cfg(limits={"maxFiles":1})),self.path/"work")
        (w/"vault/extra").write_bytes(b"")
        with self.assertRaises(VaultError): snapshot(w)
    def test_read_bytes_limit_after_external(self):
        w,_=prepare(parse(cfg(limits={"maxBytes":5})),self.path/"work")
        (w/"vault/notes/a.md").write_text("larger")
        with self.assertRaises(VaultError): snapshot(w)
    def test_manifest_validation(self):
        for f in ({"path":"../outside","size":1,"sha256":"a"*64},
                  {"path":"a","size":True,"sha256":"b"*64},
                  {"path":"a","size":0,"sha256":"x"*64}):
            with self.assertRaises(VaultError):
                validate_manifest({"schemaVersion":1,"algorithm":"sha256","files":[f]})
    def test_exclusive_output(self):
        p=self.path/"output"; p.write_text("keep")
        with self.assertRaises(OSError): write_new(p,b"replace")
        self.assertEqual(p.read_text(),"keep")

class CLITest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name).resolve()
        self.config=self.path/"config.json"
        self.config.write_text(json.dumps(cfg()),encoding="utf-8")
    def tearDown(self): self.tmp.cleanup()
    def call(self,*args,code=0):
        p=subprocess.run([sys.executable,"-m","noteinvariant",*map(str,args)],capture_output=True,text=True,encoding="utf-8",timeout=20)
        self.assertEqual(p.returncode,code,p.stdout+p.stderr)
        return p.stdout
    def test_cli_modes(self):
        self.assertIn("0.1.0",self.call("--version"))
        self.assertTrue(json.loads(self.call("demo","--json"))["passed"])
        self.assertEqual(json.loads(self.call("run",self.config,"--json"))["mode"],"declarative-filesystem")
        w=self.path/"work"
        self.call("prepare",self.config,w)
        a=self.path/"a.json"; b=self.path/"b.json"
        self.call("snapshot",w,"--output",a)
        self.call("snapshot",w,"--output",a,code=2)
        self.call("snapshot",w,"--output",w/"vault/snapshot.json",code=2)
        self.assertFalse((w/"vault/snapshot.json").exists())
        self.call("snapshot",w,"--output",b)
        self.assertTrue(json.loads(self.call("compare",a,b,"--json"))["passed"])
        (w/"vault/notes/a.md").write_text("beta")
        b=self.path/"changed.json"; self.call("snapshot",w,"--output",b)
        self.assertFalse(json.loads(self.call("compare",a,b,"--json",code=1))["passed"])
        self.assertFalse(json.loads(self.call("verify",self.config,w,"--json",code=1))["passed"])
    def test_case_only_rename_contract_rejected_but_compare_reports_paths(self):
        self.config.write_text(json.dumps(cfg(
            fixtures=[{"path":"old.md","content":"x"}],
            steps=[{"op":"rename","path":"old.md","to":"Old.md"}],
            expectedChanges={"added":["Old.md"],"deleted":["old.md"]}
        )),encoding="utf-8")
        w=self.path/"work"
        for args in (("run",self.config),("prepare",self.config,w)):
            result=json.loads(self.call(*args,"--json",code=2))
            self.assertEqual(result["mode"],"error")
            self.assertIn("case-only renames are unsupported",result["error"])
        self.assertFalse(w.exists())
        a=self.path/"before.json"; b=self.path/"after.json"
        for path,name in ((a,"old.md"),(b,"Old.md")):
            path.write_text(json.dumps({"schemaVersion":1,"algorithm":"sha256",
                          "files":[{"path":name,"size":1,"sha256":"a"*64}]}),encoding="utf-8")
        result=json.loads(self.call("compare",a,b,"--json",code=1))
        self.assertEqual(result["changes"],{"added":["Old.md"],"deleted":["old.md"],"modified":[]})

    def test_cli_usage_errors_vs_structured_input_errors(self):
        # argparse cannot emit a report before it has accepted the command grammar.
        # Preserve standard stderr/stdout separation, including help/version behavior.
        for args in (("run","--json"),("run",str(self.config),"--json","--unknown"),
                     ("unknown","--json"),("snapshot","--output")):
            p=subprocess.run([sys.executable,"-m","noteinvariant",*args],capture_output=True,text=True,encoding="utf-8",timeout=20)
            self.assertEqual(p.returncode,2)
            self.assertEqual(p.stdout,"")
            self.assertIn("usage:",p.stderr)
        for args in (("run",str(self.path/"absent.json"),"--json"),
                     ("snapshot",str(self.path/"missing"))):
            p=subprocess.run([sys.executable,"-m","noteinvariant",*args],capture_output=True,text=True,encoding="utf-8",timeout=20)
            self.assertEqual(p.returncode,2)
            self.assertEqual(p.stderr,"")
            report=json.loads(p.stdout)
            self.assertEqual(report["mode"],"error")
            self.assertFalse(report["passed"])
        self.assertIn("usage:",self.call("run","--help"))
    def test_inspect(self):
        manifest={"id":"demo","name":"Demo","description":"demo","author":"x","version":"1.2.3","minAppVersion":"1.4.0","isDesktopOnly":False}
        (self.path/"manifest.json").write_text(json.dumps(manifest))
        p=json.loads(self.call("inspect",self.path,"--app-version","1.3.9","--app-version","1.4.0","--json"))
        self.assertEqual([x["status"] for x in p["compatibility"]],["below-declared-minimum","meets-declared-minimum"])
        self.assertFalse(p["mainJsPresent"])
        manifest["minAppVersion"]="x"
        (self.path/"manifest.json").write_text(json.dumps(manifest))
        self.assertFalse(json.loads(self.call("inspect",self.path,"--json",code=1))["passed"])

if __name__=="__main__": unittest.main()
