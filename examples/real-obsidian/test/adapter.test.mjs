import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, writeFile, rename, unlink, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import { buildConfig, executeExample, parseVersions, validateStartupDiff } from '../run.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const versions = parseVersions('1.8.10','1.8.10');
const mkDiff = changes => ({schemaVersion:1,mode:'manifest-comparison',changes:{added:[],modified:[],deleted:[],...changes}});

test('exact versions only',()=>{
  assert.throws(()=>parseVersions('latest','1.8.10'));
  assert.throws(()=>parseVersions('1.8.10-beta','1.8.10'));
  assert.equal(versions.obsidianVersion,'1.8.10');
});
test('startup metadata is visible and exact paths only',()=>{
  assert.deepEqual(validateStartupDiff(mkDiff({added:['.obsidian/workspace.json']})),[]);
  assert.deepEqual(validateStartupDiff(mkDiff({added:['.obsidian/plugins/unknown/main.js'],modified:['Preserve.md'],deleted:['.obsidian/community-plugins.json']})),[
    'added: .obsidian/plugins/unknown/main.js','modified: Preserve.md','deleted: .obsidian/community-plugins.json']);
  assert.throws(()=>validateStartupDiff({}));
});
test('config contains only the synthetic fixture plugin and known metadata exceptions',async()=>{
  const cfg=await buildConfig();
  assert.equal(cfg.fixtures.filter(x=>x.path.endsWith('/main.js')).length,1);
  assert.deepEqual(cfg.allowedRuntimeChanges,['.obsidian/workspace.json','.obsidian/workspace-mobile.json']);
  assert.equal(cfg.assertions.length,5);
});

// Local fake Obsidian API, never claims application behavior. Execute the same self-authored plugin against bounded filesystem operations.
async function openFake({vault,obsidianVersion,wrongVersion=false,wrongVault=false,startupChange=false,actionChange=false,missingPlugin=false}) {
  const source = await readFile(path.join(here,'../fixture-plugin/main.js'),'utf8');
  class TFile { constructor(filePath){this.path=filePath;} }
  class Plugin { constructor(app){this.app=app;} }
  const files=new Map(['SYNTHETIC.md','Legacy.md','Obsolete.md','Preserve.md'].map(p=>[p,new TFile(p)]));
  const safe = name => {assert.match(name,/^[A-Za-z .-]+\.md$/); return path.join(vault,name);};
  const app={vault:{
    adapter:{getBasePath:()=>wrongVault?path.join(vault,'not-this-vault'):vault},
    getAbstractFileByPath:p=>files.get(p),
    read:f=>readFile(safe(f.path),'utf8'),
    rename:async(f,to)=>{await rename(safe(f.path),safe(to));files.delete(f.path);f.path=to;files.set(to,f);},
    modify:async(f,content)=>writeFile(safe(f.path),content),
    create:async(p,content)=>{await writeFile(safe(p),content,{flag:'wx'});files.set(p,new TFile(p));},
    delete:async(f)=>{await unlink(safe(f.path));files.delete(f.path);}
  },plugins:{plugins:{}}};
  const module={exports:{}};
  vm.runInNewContext(source,{require:id=>{assert.equal(id,'obsidian');return {Plugin,TFile};},module},{timeout:1000});
  if(!missingPlugin) app.plugins.plugins['noteinvariant-fixture']=new module.exports(app);
  await mkdir(path.join(vault,'.obsidian'),{recursive:true});
  await writeFile(path.join(vault,'.obsidian/workspace.json'),'{}\n');
  if(startupChange) await writeFile(safe('Preserve.md'),'unexpected loss\n');
  let calls=0;
  return {async evalInObsidian({callback}){
    calls++;
    const result=await callback({app,obsidianModule:{apiVersion:wrongVersion?'0.0.1':obsidianVersion}});
    if(calls===2 && actionChange) await writeFile(safe('Preserve.md'),'unexpected loss\n');
    return result;
  },async [Symbol.asyncDispose](){await writeFile(path.join(vault,'.obsidian/workspace.json'),'{"closed":true}\n');}};
}

// These tests use the real NoteInvariant CLI and a fake app adapter. Explicitly enabled by maintainer/CI after installing core.
const enabled=process.env.NOTEINVARIANT_TEST_CLI==='1';
for (const [label,opts,passed,expectedError] of [
  ['filesystem bridge and plugin migration',{},true],
  ['startup note corruption',{startupChange:true},false,/Unexpected startup changes/],
  ['post-action note corruption',{actionChange:true},false,/integrity contract failed/],
  ['wrong app version',{wrongVersion:true},false,/version does not match/],
  ['wrong vault path',{wrongVault:true},false,/different vault/],
  ['plugin not loaded',{missingPlugin:true},false,/not loaded/],
]) {
  test(`mock integration: ${label}`,{skip:!enabled},async()=>{
    const report=await executeExample({versions,connect:options=>openFake({...options,...opts})});
    assert.equal(report.evidenceMode,'adapter-test');
    assert.equal(report.passed,passed,JSON.stringify(report));
    if(expectedError) assert.match(report.error,expectedError);
    if(passed) {
      assert.equal(report.integrity.mode,'external-unverified');
      assert.equal(report.integrity.passed,true);
    }
  });
}
