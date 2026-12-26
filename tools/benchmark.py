import json, platform
from noteinvariant.contract import parse
from noteinvariant.engine import run
out={"python":platform.python_version(),"platform":platform.system(),"scope":"Synthetic declarative filesystem runs, not Obsidian process benchmarks","samples":[]}
for n in (100,1000,2000):
    c=parse({"schemaVersion":1,"name":f"Benchmark {n} generated notes","seed":42,"generatedNotes":n,"expectedChanges":{},"limits":{"maxFiles":n}})
    r=run(c)
    out["samples"].append({"notes":n,"passed":r["passed"],"before":r["before"],"metrics":r["metrics"]})
print(json.dumps(out,indent=2))
