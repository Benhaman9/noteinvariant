from __future__ import annotations
import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
from copy import deepcopy
from pathlib import Path

ROOT = Path(sys.argv[1]).absolute()
PACKAGE = sys.argv[2] if len(sys.argv)>2 else 'noteinvariant'
ENV = {'PATH':os.environ['PATH'], 'PYTHONPATH':str(ROOT), 'PYTHONDONTWRITEBYTECODE':'1', 'LANG':'C.UTF-8'}
REPORT = []
BASE = {'schemaVersion':1,'name':'review synthetic contract','seed':17,'fixtures':[{'path':'A.md','content':'alpha\n'}, {'path':'dir/B.md','content':'beta\n'}],'steps':[], 'expectedChanges':{'added':[],'modified':[],'deleted':[]}}

def invoke(*args):
    p = subprocess.run([sys.executable,'-m', PACKAGE,*map(str,args)], cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
    return p

def config(work, d, name='config.json'):
    p = work / name
    p.write_text(json.dumps(d,ensure_ascii=True),encoding='utf-8')
    return p

def record(name,p,ok,detail=''):
    REPORT.append({'case':name,'pass':bool(ok),'rc':p.returncode if p else None,'detail':detail or (p.stderr[-500:] or p.stdout[-500:] if p else '')})

def valid(name,p):record(name,p,p.returncode==0)
def error(name,p):record(name,p,p.returncode!=0 and 'Traceback (most recent call last)' not in p.stderr)

def isolated(name,fn):
    with tempfile.TemporaryDirectory(prefix='nireview-',dir=Path(__file__).parent) as d:
        try:fn(Path(d))
        except Exception as e:REPORT.append({'case':name,'pass':False,'rc':None,'detail':f'{type(e).__name__}: {str(e)}'})

def run_case(name, mutate):
    def f(w):
        d=deepcopy(BASE); mutate(d)
        p=invoke('run',config(w,d),'--json')
        error(name,p)
    isolated(name,f)

# Baseline CLI + positive scenario.
isolated('baseline',lambda w:valid('baseline run',invoke('run',config(w,BASE),'--json')))

def scenario(w):
    d=deepcopy(BASE); d['steps']=[{'op':'rename','path':'A.md','to':'Moved.md'},{'op':'append','path':'dir/B.md','content':'edited\n'},{'op':'create','path':'New.md','content':'new\n'},{'op':'assert_text','path':'dir/B.md','content':'beta\nedited\n'},{'op':'assert_missing','path':'A.md'}];d['expectedChanges']={'added':['Moved.md','New.md'],'deleted':['A.md'],'modified':['dir/B.md']}
    p=invoke('run',config(w,d),'--json'); valid('CRUD migration and content assertions',p)
    d['expectedChanges']['modified']=[];error('unexpected modification detected',invoke('run',config(w,d,'wrong.json'),'--json'))
isolated('positive scenario',scenario)

for path in ['../escape.md','x/../../escape.md','/tmp/escape.md','C:/outside.md','C:\\outside.md','//server/share.md','x\\y.md','dir//a.md','x/./a.md','x/.','x/..','x\x00.md','x\n.md','name:ads','CON','NUL.txt','COM1.md','LPT9.md','COM¹.txt','name.','name ','e\u0301.md','a\u202e.md','\ud800.md','a'*201]:
    run_case('refuse path '+ascii(path),lambda d,p=path:d['fixtures'].append({'path':p,'content':'unexpected\n'}))
for a,b in [('Same.md','same.md'),('A/x.md','a/y.md'),('leaf','leaf/sub.md'),('dir/sub.md','dir'),('Case.md','Case.md')]:
    run_case('reject fixture collision '+repr((a,b)),lambda d,a=a,b=b:d['fixtures'].extend([{'path':a,'content':'x'},{'path':b,'content':'y'}]))
run_case('unknown operation',lambda d:d['steps'].append({'op':'execute','path':'A.md'}))
run_case('unknown config key',lambda d:d.update({'anything':True}))
run_case('boolean maxFiles',lambda d:d.update({'limits':{'maxFiles':True}}))
run_case('negative byte budget',lambda d:d.update({'limits':{'maxBytes':-1}}))
run_case('fixture file budget',lambda d:d.update({'limits':{'maxFiles':1}}))
run_case('fixture byte budget',lambda d:d.update({'limits':{'maxBytes':2}}))
run_case('generate bound',lambda d:d.update({'generatedNotes':20001}))
run_case('duplicate changed categories',lambda d:d.update({'expectedChanges':{'modified':['A.md'],'added':['a.md']}}))
run_case('step path traversal',lambda d:d['steps'].append({'op':'create','path':'../../escape.md','content':'x'}))
run_case('rename destination traversal',lambda d:d['steps'].append({'op':'rename','path':'A.md','to':'../escape.md'}))
run_case('assertion failure',lambda d:d['steps'].append({'op':'assert_text','path':'A.md','content':'never true secret content NEVER_SHOW_482'}))
run_case('creating existing file forbidden',lambda d:d['steps'].append({'op':'create','path':'A.md','content':'overwrite'}))
run_case('writing missing file forbidden',lambda d:d['steps'].append({'op':'write','path':'absent.md','content':'overwrite'}))
run_case('rename cannot overwrite existing file',lambda d:d['steps'].append({'op':'rename','path':'A.md','to':'dir/B.md'}))
run_case('append cumulative byte budget enforced',lambda d:(d.update({'limits':{'maxBytes':20}}),d['steps'].extend([{'op':'append','path':'A.md','content':'1234567'},{'op':'append','path':'A.md','content':'1234567'}])))
run_case('step case collision',lambda d:d['steps'].append({'op':'create','path':'a.md','content':'x'}))

def malformed(w):
    for name,raw in [('duplicate json', '{"schemaVersion":1,"schemaVersion":1}'),('nonfinite json', '{"schemaVersion": NaN}'),('invalid utf8', b'\xff'),('deeply nested', '['*1500+'0'+']'*1500)]:
        f=w/'bad.json'; f.write_bytes(raw.encode() if isinstance(raw,str) else raw)
        error(name,invoke('run',f,'--json'))
isolated('malformed',malformed)

def prepare(w,d=BASE):
    cp=config(w,d)
    ws=w/'workspace'; p=invoke('prepare',cp,ws)
    if p.returncode:raise RuntimeError(f'prepare failed {p.stderr} {p.stdout}')
    return cp,ws,ws/'vault'

def refuse_workspace_file(w):
    cp=config(w,BASE); ws=w/'workspace';ws.write_text('sentinel')
    p=invoke('prepare',cp,ws);record('existing workspace file no-clobber',p,p.returncode!=0 and ws.read_text()=='sentinel')
isolated('no-clobber',refuse_workspace_file)

def refuse_workspace_dir(w):
    cp=config(w,BASE); ws=w/'workspace';ws.mkdir();(ws/'note.md').write_text('sentinel')
    p=invoke('prepare',cp,ws);record('existing workspace dir no-clobber',p,p.returncode!=0 and (ws/'note.md').read_text()=='sentinel')
isolated('no-clobber',refuse_workspace_dir)

def bad_links(w,kind):
    cp,ws,vault=prepare(w); target=w/'outside.txt';target.write_text('SYNTHETIC_OUTSIDE_CONTENT_482')
    victim=vault/'danger.md'
    if kind=='file symlink':victim.symlink_to(target)
    elif kind=='directory symlink':victim.symlink_to(w,target_is_directory=True)
    elif kind=='hardlink':os.link(target,victim)
    elif kind=='FIFO':os.mkfifo(victim)
    p=invoke('snapshot',ws,'--output',w/'manifest.json')
    record('snapshot refuses '+kind,p,p.returncode!=0 and target.read_text()=='SYNTHETIC_OUTSIDE_CONTENT_482' and 'SYNTHETIC_OUTSIDE_CONTENT_482' not in p.stdout+p.stderr)
for kind in ['file symlink','directory symlink','hardlink','FIFO']:
    isolated(kind,lambda w,k=kind:bad_links(w,k))

def output_clobber(w):
    cp,ws,vault=prepare(w); f=w/'manifest.json';f.write_text('sentinel')
    p=invoke('snapshot',ws,'--output',f);record('snapshot output existing file no-clobber',p,p.returncode!=0 and f.read_text()=='sentinel')
    link=w/'link.json';link.symlink_to(f); p=invoke('snapshot',ws,'--output',link);record('snapshot output existing symlink no-clobber',p,p.returncode!=0 and f.read_text()=='sentinel')
    d=w/'dir';d.mkdir();sd=w/'dirlink';sd.symlink_to(d,target_is_directory=True); p=invoke('snapshot',ws,'--output',sd/'new.json');record('snapshot output symlink parent refusal',p,p.returncode!=0 and not (d/'new.json').exists())
isolated('outputs',output_clobber)

def workspace_replace(w):
    cp,ws,vault=prepare(w); target=w/'other';target.mkdir();(target/'private.md').write_text('SYNTHETIC_OUTSIDE_CONTENT_482')
    shutil.rmtree(vault);vault.symlink_to(target,target_is_directory=True)
    p=invoke('snapshot',ws,'--output',w/'manifest.json'); record('snapshot rejects replaced vault symlink',p,p.returncode!=0 and 'SYNTHETIC_OUTSIDE_CONTENT_482' not in p.stdout+p.stderr)
isolated('vault replace',workspace_replace)

def snapshot_privacy(w):
    d=deepcopy(BASE);d['fixtures'][0]['content']='SECRET_CONTENT_SYNTHETIC_482';cp,ws,vault=prepare(w,d);f=w/'snapshot.json';p=invoke('snapshot',ws,'--output',f)
    valid('snapshot good',p); bytes_=f.read_bytes() if f.exists() else b'';record('snapshot data minimization',p,b'SECRET_CONTENT_SYNTHETIC_482' not in bytes_ and 'SECRET_CONTENT_SYNTHETIC_482' not in p.stdout+p.stderr)
    second=w/'snapshot2.json';q=invoke('snapshot',ws,'--output',second);valid('second snapshot good',q)
    r=invoke('compare',f,second,'--json');valid('unchanged comparison',r)
isolated('privacy and compare',snapshot_privacy)

def unmarked(w):
    v=w/'ordinary';v.mkdir();(v/'private.md').write_text('SYNTHETIC_OUTSIDE_CONTENT_482');p=invoke('snapshot',v,'--output',w/'bad.json');record('unmarked workspace refusal',p,p.returncode!=0 and 'SYNTHETIC_OUTSIDE_CONTENT_482' not in p.stdout+p.stderr)
isolated('unmarked',unmarked)

def assertions_privacy(w):
    d=deepcopy(BASE);d['fixtures'][0]['content']='SECRET_CONTENT_SYNTHETIC_482';d['steps']=[{'op':'assert_text','path':'A.md','content':'EXPECTED_PRIVATE_482'}];p=invoke('run',config(w,d),'--json');record('assertion failure avoids note content',p,p.returncode!=0 and all(x not in p.stdout+p.stderr for x in ['SECRET_CONTENT_SYNTHETIC_482','EXPECTED_PRIVATE_482']))
isolated('assertion privacy',assertions_privacy)

# External workflow and cross-workspace baseline provenance.
def external(w):
    d=deepcopy(BASE);d['expectedChanges']['modified']=['A.md'];d['assertions']=[{'op':'assert_text','path':'A.md','content':'approved\n'}];cp,ws,vault=prepare(w,d);base=w/'before.json';p=invoke('snapshot',ws,'--output',base);valid('external baseline',p)
    (vault/'A.md').write_text('approved\n');p=invoke('verify',cp,ws,'--before',base,'--json');valid('external workflow correct expected mutation',p)
    (vault/'A.md').write_text('wrong\n');p=invoke('verify',cp,ws,'--before',base,'--json');error('external postcondition detects wrong content',p)
    (vault/'A.md').write_text('approved\n');(vault/'dir/B.md').unlink();p=invoke('verify',cp,ws,'--before',base,'--json');error('external detects unexpectedly deleted file',p)
    ws2=w/'workspace-other';p=invoke('prepare',cp,ws2);valid('second workspace',p);(ws2/'vault'/'A.md').write_text('approved\n');p=invoke('verify',cp,ws2,'--before',base,'--json');error('cross-workspace baseline rejected',p)
isolated('external workflow',external)


# Additional portability and integrity scenarios.
for path in ['CONIN$','CONOUT$.md','NUL .txt','CON .md']:
    run_case('reserved DOS names '+ascii(path),lambda d,p=path:d['fixtures'].append({'path':p,'content':'synthetic'}))

def deterministic(w):
    d=deepcopy(BASE);d['generatedNotes']=25
    cp,ws,vault=prepare(w,d)
    ws2=w/'workspace2';valid('deterministic preparation #2',invoke('prepare',cp,ws2))
    m1=w/'s1.json';m2=w/'s2.json';valid('snapshot generated fixture A',invoke('snapshot',ws,'--output',m1));valid('snapshot generated fixture B',invoke('snapshot',ws2,'--output',m2))
    a=json.loads(m1.read_text());b=json.loads(m2.read_text());record('deterministic generation, unique workspace IDs',None,a['files']==b['files'] and a['workspaceId']!=b['workspaceId'] and len(a['files'])==27)
    valid('different workspace compare content equality',invoke('compare',m1,m2,'--json'))
    (ws2/'vault'/'A.md').write_text('changed\n');m3=w/'s3.json';valid('changed generated manifest capture',invoke('snapshot',ws2,'--output',m3));r=invoke('compare',m1,m3,'--json');j=json.loads(r.stdout);record('compare emits exact changed path and exit 1',r,r.returncode==1 and j['changes']['modified']==['A.md'])
isolated('determinism',deterministic)

def restricted_output(w):
    cp,ws,vault=prepare(w);dest=vault/'report.json';p=invoke('snapshot',ws,'--output',dest);record('snapshot output inside vault rejected',p,p.returncode!=0 and not dest.exists())
isolated('inside vault output',restricted_output)

def runtime_metadata(w):
    d=deepcopy(BASE);d['allowedRuntimeChanges']=['.obsidian/workspace.json'];d['expectedChanges']['modified']=['A.md'];cp,ws,vault=prepare(w,d)
    (vault/'A.md').write_text('changed\n');(vault/'.obsidian').mkdir();(vault/'.obsidian/workspace.json').write_text('{}');p=invoke('verify',cp,ws,'--json');j=json.loads(p.stdout);record('runtime metadata permitted and visible',p,p.returncode==0 and '.obsidian/workspace.json' in j['changes']['actual']['added'])
    (vault/'.obsidian/plugins').mkdir();(vault/'.obsidian/plugins/data.json').write_text('{}');p=invoke('verify',cp,ws,'--json');error('unexpected plugin settings file detected',p)
isolated('metadata',runtime_metadata)
run_case('wildcard runtime exception forbidden',lambda d:d.update({'allowedRuntimeChanges':['.obsidian/*']}))
run_case('note path runtime exception forbidden',lambda d:d.update({'allowedRuntimeChanges':['A.md']}))

def scan_limits(w):
    d=deepcopy(BASE);d['limits']={'maxFiles':3,'maxBytes':128};cp,ws,vault=prepare(w,d)
    (vault/'large.md').write_bytes(b'x'*256);error('snapshot byte budget rejects oversized file',invoke('snapshot',ws,'--output',w/'bad.json'))
    (vault/'large.md').unlink();(vault/'one.md').write_text('x');(vault/'two.md').write_text('y');error('snapshot file count budget',invoke('snapshot',ws,'--output',w/'bad2.json'))
    (vault/'one.md').unlink();(vault/'two.md').unlink()
    for i in range(97):(vault/f'empty-{i}').mkdir()
    error('snapshot excessive empty directories budget',invoke('snapshot',ws,'--output',w/'bad3.json'))
isolated('scan limits',scan_limits)

def manifest_inputs(w):
    cp,ws,vault=prepare(w);good=w/'good.json';valid('valid compare manifest capture',invoke('snapshot',ws,'--output',good));base=json.loads(good.read_text())
    for name,mut in [('invalid digest',lambda d:d['files'][0].update({'sha256':'z'*64})),('duplicate file entry',lambda d:d['files'].append(d['files'][0])),('oversized file entry',lambda d:d['files'][0].update({'size':2**30})),('traversal path',lambda d:d['files'][0].update({'path':'../leak'})),('unknown key',lambda d:d.update({'unsafe':True})),('case path collision',lambda d:d['files'].append({'path':'a.md','size':0,'sha256':'0'*64})),('file directory conflict',lambda d:d['files'].append({'path':'A.md/child','size':0,'sha256':'0'*64}))]:
        val=deepcopy(base);mut(val);bad=w/'bad.json';bad.write_text(json.dumps(val));error('compare rejects '+name,invoke('compare',good,bad,'--json'))
isolated('manifest validation',manifest_inputs)

def static_inspect(w):
    plugin=w/'plugin';plugin.mkdir();m={'id':'review-fixture','name':'Review Fixture','description':'Synthetic test fixture.','author':'Tester','version':'1.2.3','minAppVersion':'1.4.0','isDesktopOnly':False};(plugin/'manifest.json').write_text(json.dumps(m));(plugin/'versions.json').write_text(json.dumps({'1.2.3':'1.4.0'}));(plugin/'main.js').write_text("throw new Error('MUST_NOT_EXECUTE');")
    p=invoke('inspect',plugin,'--app-version','1.3.0','--app-version','1.4.0','--json');j=json.loads(p.stdout);record('static inspect does not execute plugin, declared version statuses',p,p.returncode==0 and 'MUST_NOT_EXECUTE' not in p.stdout+p.stderr and j['mode']=='static-plugin-metadata' and [c['status'] for c in j['compatibility']]==['below-declared-minimum','meets-declared-minimum'])
    (plugin/'versions.json').write_text(json.dumps({'1.2.3':'1.4.1'}));error('static manifest versions disagreement',invoke('inspect',plugin,'--json'))
    (plugin/'versions.json').unlink();(plugin/'main.js').unlink();(plugin/'main.js').symlink_to(plugin/'manifest.json');error('static inspector rejects symlink main.js',invoke('inspect',plugin,'--json'))
isolated('static inspect',static_inspect)

def marker_tamper(w):
    cp,ws,vault=prepare(w);mark=ws/'.noteinvariant.json';d=json.loads(mark.read_text());d['contractSha256']='0'*64;mark.write_text(json.dumps(d));error('tampered marker baseline binding refusal',invoke('snapshot',ws,'--output',w/'bad.json'))
isolated('marker binding',marker_tamper)



def replace_real_directory(w):
    cp,ws,vault=prepare(w);vault.rename(ws/'kept-old-vault');vault.mkdir();(vault/'outside-fixture.md').write_text('SYNTHETIC_OUTSIDE_CONTENT_482')
    p=invoke('snapshot',ws,'--output',w/'bad.json');record('snapshot refuses replaced ordinary directory',p,p.returncode!=0 and not (w/'bad.json').exists() and 'SYNTHETIC_OUTSIDE_CONTENT_482' not in p.stdout+p.stderr)
isolated('ordinary directory replaced',replace_real_directory)



def semver(w):
    plugin=w/'plugin';plugin.mkdir();m={'id':'review-semver','name':'Review Fixture','description':'Synthetic test fixture.','author':'Tester','version':'1.2.3-beta.1+build.2','minAppVersion':'1.4.0','isDesktopOnly':False};(plugin/'manifest.json').write_text(json.dumps(m));p=invoke('inspect',plugin,'--json');j=json.loads(p.stdout);record('inspect permits SemVer prerelease/build with policy warning',p,p.returncode==0 and any('prerelease/build' in msg for msg in j['warnings']))
    m['version']='1.2.3-beta.01';(plugin/'manifest.json').write_text(json.dumps(m));error('inspect rejects invalid SemVer numeric prerelease leading zero',invoke('inspect',plugin,'--json'))
isolated('semver',semver)

failed=[r for r in REPORT if not r['pass']]
print(json.dumps({'package':PACKAGE,'total':len(REPORT),'passed':len(REPORT)-len(failed),'failed':failed,'details':REPORT},indent=2,ensure_ascii=True))
sys.exit(bool(failed))
