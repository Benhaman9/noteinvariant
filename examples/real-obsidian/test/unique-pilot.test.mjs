import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile,writeFile,unlink,mkdir,mkdtemp,rm,copyFile } from 'node:fs/promises';
import { writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { buildConfig,validateUniqueStartup,validateControlledNegative,observeDiary,localCli,executePilot,APP_VERSION,PLUGIN_VERSION } from '../unique-pilot.mjs';
const artifactDirectory=process.env.NOTEINVARIANT_TEST_UNIQUE_ARTIFACTS;
const comparison=changes=>({schemaVersion:1,mode:'manifest-comparison',changes:{added:[],modified:[],deleted:[],...changes}});
const diary='Diario/2026-10/2026-10-16.md';
const canary='Private-marker.md';

test('boot exceptions narrowly scoped and file deletion never allowed',()=>{
  assert.deepEqual(validateUniqueStartup(comparison({added:['00 Inicio/Guia de inicio.md'],modified:['.obsidian/plugins/unique-suite/data.json']})),[]);
  assert.deepEqual(validateUniqueStartup(comparison({modified:['Other/Note.md','.obsidian/plugins/unique-suite/main.js'],deleted:['.obsidian/plugins/unique-suite/data.json'],added:['Sistema/Agenda/Unexpected.md']})),['added: Sistema/Agenda/Unexpected.md','modified: Other/Note.md','modified: .obsidian/plugins/unique-suite/main.js','deleted: .obsidian/plugins/unique-suite/data.json']);
});

test('verified artifacts match original fixture contract; mismatch fails closed',{skip:!artifactDirectory},async()=>{
  const cfg=await buildConfig(artifactDirectory);
  assert.deepEqual(cfg.expectedChanges,{added:[],modified:[diary],deleted:['Folder/Note.md']});
  assert.equal(cfg.steps.length,0);
  const dir=await mkdtemp(path.join(tmpdir(),'unique-artifact-negative-'));
  try{
    for(const f of ['manifest.json','main.js','styles.css'])await copyFile(path.join(artifactDirectory,f),path.join(dir,f));
    await writeFile(path.join(dir,'main.js'),'not the pinned artifact');
    await assert.rejects(()=>buildConfig(dir),/hash mismatch/);
  }finally{await rm(dir,{recursive:true,force:true});}
});

// Harness test only: scripted fixture outcome, not a Unique implementation or Obsidian proof.
function scriptedAdapter({vault,wrongApp=false,wrongPath=false,activeFeed=false,startupCorruption=false,unexpectedDiary=false}){
  const f=p=>path.join(vault,p);
  let calls=0;
  return {
    async evalInObsidian(){
      calls++;
      if(calls===1){
        await mkdir(f('00 Inicio'),{recursive:true});
        await writeFile(f('00 Inicio/Guia de inicio.md'),'Synthetic scaffold');
        if(startupCorruption)await writeFile(f(canary),'unexpected startup damage');
        return {appVersion:wrongApp?'0.1.0':APP_VERSION,pluginVersion:PLUGIN_VERSION,vaultPath:wrongPath?f('wrong'):vault,loaded:true,layoutReady:true,indexed:true,diaryRecognized:true,diaryLinks:4,feeds:activeFeed?1:0,autoSync:false,googleImport:false,hasGoogleToken:false,hasGoogleSecret:false};
      }
      if(calls===2)return true;
      if(calls===3){
        await unlink(f('Folder/Note.md'));
        // Fixed expected result from the original model contract; this is a mocked observation, not a test of plugin logic.
        await writeFile(f(diary),unexpectedDiary?'wrong diary':'# Synthetic study diary\nPersonal  text\n- [[Other/Note]]\n- [[Note]]\n');
        return true;
      }
      return await readFile(f(diary),'utf8');
    },async [Symbol.asyncDispose](){await writeFile(f('.obsidian/workspace.json'),'{}');}
  };
}
for(const [label,opts,wanted,error] of [
  ['positive and controlled canary negative',{},true],
  ['wrong app',{wrongApp:true},false,/does not match/],
  ['wrong vault',{wrongPath:true},false,/does not match/],
  ['active external calendar',{activeFeed:true},false,/External calendar/],
  ['startup corruption',{startupCorruption:true},false,/Unexpected startup change/]
]) test(`scripted harness ${label}`,{skip:!artifactDirectory},async()=>{
  const r=await executePilot({artifactDirectory,connect:async args=>scriptedAdapter({...args,...opts}),settleMs:0});
  assert.equal(r.evidenceMode,'adapter-test');assert.equal(r.passed,wanted,JSON.stringify(r));
  if(error)assert.match(r.error,error);
  if(wanted){assert.equal(r.positiveExit,0);assert.equal(r.negativeExit,1);assert.deepEqual(r.negative.changes.unexpected.modified,[canary]);}
});


test('controlled negative rejects any missing category and wrong assertion result',()=>{
  const defs=[{op:'assert_text',path:diary},{op:'assert_text',path:canary}];
  const positiveShape={mode:'external-unverified',passed:false,changes:{unexpected:{added:[],modified:[canary],deleted:[]},missing:{added:[],modified:[],deleted:[]}},assertions:[{index:1,path:diary,op:'assert_text',passed:true},{index:2,path:canary,op:'assert_text',passed:false,error:'file content differs from expected UTF-8 text'}]};
  assert.doesNotThrow(()=>validateControlledNegative(positiveShape,defs));
  for(const category of ['added','modified','deleted']){
    const r=structuredClone(positiveShape);r.changes.missing[category]=['lost.md'];
    assert.throws(()=>validateControlledNegative(r,defs),/lost an expected change/);
  }
  for(const mutator of [r=>r.assertions[1].passed=true,r=>r.assertions[0].passed=false,r=>r.assertions[1].path='different.md',r=>r.assertions.pop(),r=>r.assertions[1].error='step exceeded time budget']){
    const r=structuredClone(positiveShape);mutator(r);
    assert.throws(()=>validateControlledNegative(r,defs),/negative/);
  }
});

test('report does not emit arbitrary diary contents',()=>{
  const sentinel='UNEXPECTED-SENSITIVE-CONTENT';
  const observed=observeDiary(sentinel+' [[Other/Note]]','synthetic expected');
  assert.equal(observed.matchesExpected,false);assert.equal(observed.links.sameBasenameQualified,true);
  assert.equal('text' in observed,false);assert.equal(JSON.stringify(observed).includes(sentinel),false);
  assert.equal(observeDiary('synthetic expected','synthetic expected').text,'synthetic expected');
});

test('real-CLI late target restoration rejects controlled negative even though sole unexpected mutation is canary',{skip:!artifactDirectory},async()=>{
  let verifications=0;
  const cli=(args,codes)=>{
    const r=localCli(args,codes);
    if(args[0]==='verify'&&++verifications===1){
      assert.equal(r.status,0);
      // Restore exact original target between the positive and negative verification.
      writeFileSync(path.join(args[2],'vault','Folder','Note.md'),'# Delete only this note\n');
    }
    return r;
  };
  const r=await executePilot({artifactDirectory,connect:async args=>scriptedAdapter(args),cli,settleMs:0});
  assert.equal(r.positiveExit,0);assert.equal(r.negativeExit,1);assert.equal(r.passed,false);
  assert.deepEqual(r.negative.changes.unexpected.modified,[canary]);
  assert.deepEqual(r.negative.changes.missing.deleted,['Folder/Note.md']);
  assert.match(r.error,/lost an expected change/);
});

test('negative must carry canary assertion failure, not just a diff mismatch',{skip:!artifactDirectory},async()=>{
  let verifications=0;
  const cli=(args,codes)=>{
    const r=localCli(args,codes);
    if(args[0]==='verify'&&++verifications===2){
      const data=JSON.parse(r.stdout);data.assertions.at(-1).passed=true;
      return {...r,stdout:JSON.stringify(data)};
    }
    return r;
  };
  const r=await executePilot({artifactDirectory,connect:async args=>scriptedAdapter(args),cli,settleMs:0});
  assert.equal(r.positiveExit,0);assert.equal(r.negativeExit,1);assert.equal(r.passed,false);
  assert.match(r.error,/exactly the canary assertion/);
});

test('successful report contains only documented synthetic diary text and no local workspace or plugin source content',{skip:!artifactDirectory},async()=>{
  const report=await executePilot({artifactDirectory,connect:async args=>scriptedAdapter(args),settleMs:0});
  const json=JSON.stringify(report);
  assert.equal(report.passed,true);assert.equal(report.diaryObservation.matchesExpected,true);
  assert.equal(report.diaryObservation.text,'# Synthetic study diary\nPersonal  text\n- [[Other/Note]]\n- [[Note]]\n');
  for(const forbidden of [artifactDirectory,tmpdir()+'/noteinvariant-unique-real-','vaultPath','"externalCalendars"','"googleClientSecret"','Controlled negative mutation.'])assert.equal(json.includes(forbidden),false,forbidden);
});
