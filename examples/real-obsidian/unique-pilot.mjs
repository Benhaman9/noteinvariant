import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile, writeFile, rm, lstat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { performance } from 'node:perf_hooks';
import { validateStartupDiff } from './run.mjs';

export const UNIQUE_REVISION='ca4bf9f163d0f82cc8c7901442a8dbd2667b11fd';
export const APP_VERSION='1.16.2';
export const PLUGIN_VERSION='0.2.13';
const base=path.dirname(fileURLToPath(import.meta.url));
export const hashes=Object.freeze({
  'manifest.json':'07a7300e58ecb3305319224ca696b84ef0c38326d0574bf052ddf1942056a881',
  'main.js':'d0602298ef654236900e79544e50aa0d5a209798adf92dfa4ec9c4091ad215cf',
  'styles.css':'f649d3723518c3c7b9e8db0157a2ff090919b2bbc758393c41fd49aa1b7ffbe0'
});
const prefix='.obsidian/plugins/unique-suite';
const pluginData=`${prefix}/data.json`;
const diary='Diario/2026-10/2026-10-16.md';
const target='Folder/Note.md';
const other='Other/Note.md';
const canary='Private-marker.md';
const initialFixtures=[diary,target,other,canary];
const knownScaffold=new Set(['00 Inicio/Guia de inicio.md','Sistema/Agenda/README.md','Sistema/Agenda/Historial.md']);
const sha=b=>createHash('sha256').update(b).digest('hex');
class PilotError extends Error {}
const noNetworkSettings={suite:{language:'es'},unique:{},agenda:{externalCalendars:[],enableGoogleImport:false,autoSyncEnabled:false,googleClientId:'',googleCalendarId:'primary',pruneMissingGoogle:false,lastSyncAt:'',lastSyncError:''}};

const modelPath=path.join(base,'../../pilots/examples/unique-cleanup.json');
async function readModelContract(contractPath=modelPath){return JSON.parse(await readFile(contractPath,'utf8'));}

export async function buildConfig(artifactDirectory, contractPath=modelPath, reviewedSource) {
  const source=reviewedSource??await readModelContract(contractPath);
  const expected=source.expectedChanges;
  if (JSON.stringify(expected)!==JSON.stringify({added:[],modified:[diary],deleted:[target]}) || !initialFixtures.every(p=>source.fixtures.some(f=>f.path===p)) || source.fixtures.length!==initialFixtures.length) throw new PilotError('Existing Unique fixture contract has changed; review before running.');
  // Preserve the original model fixture. The diary may gain strictly validated startup YAML;
  // the exact runtime diary prefix + original expected model body are checked independently.
  const cfg={...source,name:'Unique Suite / real desktop deletion invariant',steps:[],fixtures:[...source.fixtures],assertions:[...source.assertions.map(a=>a.path===diary&&a.op==='assert_text'?{op:'assert_exists',path:diary}:a),{op:'assert_text',path:canary,content:source.fixtures.find(f=>f.path===canary).content}],allowedRuntimeChanges:['.obsidian/workspace.json','.obsidian/workspace-mobile.json'],limits:{...source.limits,maxFiles:100,maxBytes:4194304}};
  for(const [filename,expectedHash] of Object.entries(hashes)) {
    const file=path.join(artifactDirectory,filename);
    const st=await lstat(file);
    if(!st.isFile() || st.isSymbolicLink() || st.size>1000000) throw new PilotError(`Refusing artifact ${filename}`);
    const bytes=await readFile(file);
    if(sha(bytes)!==expectedHash) throw new PilotError(`Pinned artifact hash mismatch: ${filename}`);
    const content=bytes.toString('utf8');
    if(!Buffer.from(content,'utf8').equals(bytes)) throw new PilotError(`Non-roundtrippable UTF-8 artifact: ${filename}`);
    cfg.fixtures.push({path:`${prefix}/${filename}`,content});
    if(filename==='manifest.json') {
      const manifest=JSON.parse(content);
      if(manifest.id!=='unique-suite'||manifest.version!==PLUGIN_VERSION||manifest.minAppVersion!=='1.11.5') throw new PilotError('Pinned plugin manifest mismatches expected metadata.');
    }
  }
  cfg.fixtures.push({path:'.obsidian/community-plugins.json',content:JSON.stringify(['unique-suite'])});
  cfg.fixtures.push({path:pluginData,content:JSON.stringify(noNetworkSettings)});
  return cfg;
}

export function validateUniqueStartup(result,diaryProof) {
  const generic=validateStartupDiff(result);
  // App-generated files and known plugin startup scaffold are only allowed in startup phase.
  // Original fixtures, binary/plugin sources and plugin data deletion are never allowed.
  return generic.filter(v=>{
    const colon=v.indexOf(': ');
    const kind=v.slice(0,colon), file=v.slice(colon+2);
    return !(kind==='modified'&&file===pluginData)&&!(kind==='added'&&knownScaffold.has(file))&&!(kind==='modified'&&file===diary&&diaryProof?.normalizationOccurred===true);
  });
}

// This is deliberately a restricted grammar for the exact five fields emitted by Unique 0.2.13
// for this synthetic date, not a general-purpose YAML parser. Anchors, aliases, duplicate keys,
// tags, comments, unexpected values, multiline scalars and arbitrary objects are rejected.
const expectedScalars=Object.freeze({fecha:'2026-10-16',periodo:'2026-2',tipo:'diario',estado:'archivado'});
const expectedTags=Object.freeze(['universidad','periodo/2026-2','tipo/diario']);
const decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
function literalValue(raw,expected){return raw===expected||raw===`'${expected}'`||raw===`"${expected}"`;}
export function validateStartupDiary(value,originalBody){
  if(typeof value!=='string'||typeof originalBody!=='string')throw new PilotError('Startup diary is not valid UTF-8 text.');
  if(value===originalBody)return {normalizationOccurred:false,prefix:'',metadata:null};
  if(!value.startsWith('---\n'))throw new PilotError('Startup diary changed without the expected frontmatter envelope.');
  const end=value.indexOf('\n---\n',4);
  if(end<0||end>1024)throw new PilotError('Startup frontmatter delimiter missing or excessive.');
  const rawHeader=value.slice(4,end),body=value.slice(end+5);
  // Obsidian may insert exactly one separating blank line after closing YAML.
  // The preexisting note body itself must match byte-for-byte, including all four links.
  const separator=body===originalBody?'':body==='\n'+originalBody?'\n':null;
  if(separator===null)throw new PilotError('Startup diary body or links changed; no baseline accepted.');
  const lines=rawHeader.split('\n'),seen=new Set(),metadata=Object.create(null);
  for(let i=0;i<lines.length;i++){
    const match=/^(fecha|periodo|tipo|estado|tags):(?: (.*))?$/.exec(lines[i]);
    if(!match||seen.has(match[1]))throw new PilotError('Unexpected or duplicate startup metadata key.');
    const [,key,raw]=match;seen.add(key);
    if(key==='tags'){
      if(raw!==undefined)throw new PilotError('Unexpected startup tags syntax.');
      const first=/^( {0,2})- (.+)$/.exec(lines[++i]??'');
      if(!first||![0,2].includes(first[1].length)||!literalValue(first[2],expectedTags[0]))throw new PilotError('Unexpected startup tags.');
      const indentation=first[1];
      for(const tag of expectedTags.slice(1)){
        const entry=/^( {0,2})- (.+)$/.exec(lines[++i]??'');
        if(!entry||entry[1]!==indentation||!literalValue(entry[2],tag))throw new PilotError('Unexpected startup tags.');
      }
      metadata.tags=[...expectedTags];
    }else{
      if(!literalValue(raw,expectedScalars[key]))throw new PilotError('Unexpected startup metadata value.');
      metadata[key]=expectedScalars[key];
    }
  }
  if(seen.size!==5)throw new PilotError('Startup frontmatter is incomplete.');
  return {normalizationOccurred:true,prefix:value.slice(0,end+5)+separator,metadata};
}
export function validateRuntimeDiary(actual,prefix,expectedBody){
  if(typeof actual!=='string'||actual!==prefix+expectedBody)throw new PilotError('Runtime diary differs from the approved startup header and original expected cleanup body.');
}
export function bindDiaryToSnapshot(value,manifest){
  const entry=manifest?.files?.find(x=>x.path===diary),bytes=Buffer.from(value,'utf8');
  if(!entry||entry.size!==bytes.length||entry.sha256!==sha(bytes))throw new PilotError('Startup diary content is not bound to the captured snapshot.');
}
async function readUtf8File(file){
  const st=await lstat(file);if(!st.isFile()||st.isSymbolicLink()||st.size>4194304)throw new PilotError('Diary is not a bounded regular file.');
  return decoder.decode(await readFile(file));
}

export function observeDiary(value,expected) {
  if(typeof value!=='string')return {matchesExpected:false,present:false};
  const matchesExpected=value===expected,bytes=Buffer.from(value,'utf8');
  return {matchesExpected,present:true,bytes:bytes.length,sha256:sha(bytes),
    links:{deletedAliased:value.includes('[[Folder/Note|reference]]'),deletedDirect:value.includes('[[Folder/Note]]'),sameBasenameQualified:value.includes('[[Other/Note]]'),ambiguous:value.includes('[[Note]]')},
    ...(matchesExpected?{text:expected}:{})};
}

export function validateControlledNegative(result,expectedAssertions) {
  const unexpected=result?.changes?.unexpected,missing=result?.changes?.missing;
  const empty=value=>Array.isArray(value)&&value.length===0;
  if(result?.passed!==false||result.mode!=='external-unverified'||!empty(unexpected?.added)||!empty(unexpected?.deleted)||JSON.stringify(unexpected?.modified)!==JSON.stringify([canary]))
    throw new PilotError('Controlled negative was not isolated to the canary.');
  if(!['added','modified','deleted'].every(k=>empty(missing?.[k])))
    throw new PilotError('Controlled negative lost an expected change; possible late regression.');
  const assertions=result.assertions;
  if(!Array.isArray(assertions)||assertions.length!==expectedAssertions.length||expectedAssertions.at(-1)?.path!==canary||expectedAssertions.at(-1)?.op!=='assert_text')
    throw new PilotError('Controlled negative must complete all expected assertions.');
  if(!assertions.every((row,i)=>row?.index===i+1&&row.path===expectedAssertions[i].path&&row.op===expectedAssertions[i].op&&row.passed===(i!==assertions.length-1)))
    throw new PilotError('Controlled negative must fail exactly the canary assertion.');
  if(assertions.at(-1).error!=='file content differs from expected UTF-8 text')
    throw new PilotError('Controlled negative canary failure is not the expected content mismatch.');
}

export function localCli(args,expectedCodes=[0]) {
  const r=spawnSync('python3',['-m','noteinvariant',...args],{encoding:'utf8',timeout:30000,maxBuffer:4*1024*1024,shell:false});
  if(r.error) throw r.error;
  if(!expectedCodes.includes(r.status)) throw new PilotError(`NoteInvariant ${args[0]} exit ${r.status}; no raw process output included in report.`);
  return {status:r.status,stdout:r.stdout};
}

async function waitForIndex(conn, timeoutMs=15000) {
  const deadline=performance.now()+timeoutMs;
  do {
    const state=await conn.evalInObsidian({callback:({app,obsidianModule})=>{
      const suite=app.plugins.plugins['unique-suite'];
      const agenda=suite?.agenda;
      const files=['Diario/2026-10/2026-10-16.md','Folder/Note.md','Other/Note.md','Private-marker.md'];
      const diary=app.vault.getAbstractFileByPath(files[0]);
      const cache=diary && app.metadataCache.getFileCache(diary);
      return {appVersion:obsidianModule.apiVersion,pluginVersion:suite?.manifest?.version??null,vaultPath:app.vault.adapter.getBasePath(),loaded:Boolean(suite?.unique?.handleFileDeletion&&agenda?.getIcsFeeds),layoutReady:Boolean(app.workspace.layoutReady),indexed:files.every(p=>{const f=app.vault.getAbstractFileByPath(p);return Boolean(f&&app.metadataCache.getFileCache(f));}),diaryRecognized:Boolean(diary&&suite?.unique?.isDailyFile(diary)),diaryLinks:cache?.links?.length??0,feeds:agenda?.getIcsFeeds?.().length??-1,autoSync:Boolean(agenda?.settings?.autoSyncEnabled),googleImport:Boolean(agenda?.settings?.enableGoogleImport),hasGoogleToken:Boolean(agenda?.settings?.googleAccessToken),hasGoogleSecret:Boolean(agenda?.settings?.googleClientSecret)};
    }});
    if(state?.loaded&&(state.feeds!==0||state.autoSync||state.googleImport||state.hasGoogleToken||state.hasGoogleSecret)) throw new PilotError('External calendar features are not inactive; aborting.');
    if(state?.loaded&&state.layoutReady&&state.indexed&&state.diaryRecognized&&state.diaryLinks===4) return state;
    await delay(300);
  } while(performance.now()<deadline);
  throw new PilotError('Unique Suite startup/index not ready: expected four indexed diary links and inactive external-calendar settings.');
}

export async function executePilot({artifactDirectory,connect,cli=localCli,evidenceMode='adapter-test',contractPath,settleMs=800}) {
  const runDir=await mkdtemp(path.join(tmpdir(),'noteinvariant-unique-real-'));
  const workspace=path.join(runDir,'workspace'),vault=path.join(workspace,'vault');
  const cfgPath=path.join(runDir,'contract.json'),before=path.join(runDir,'before-boot.json'),baseline=path.join(runDir,'after-index.json');
  const report={schemaVersion:1,evidenceMode,uniqueRevision:UNIQUE_REVISION,uniqueVersion:PLUGIN_VERSION,artifactHashes:hashes,requestedAppVersion:APP_VERSION,actual:null,passed:false};
  let conn;
  try {
    const model=await readModelContract(contractPath);
    const cfg=await buildConfig(artifactDirectory,contractPath,model);
    const originalBody=model.fixtures.find(x=>x.path===diary).content;
    const wantedBody=model.assertions.find(x=>x.op==='assert_text'&&x.path===diary).content;
    await writeFile(cfgPath,JSON.stringify(cfg,null,2)+'\n',{flag:'wx'});
    cli(['prepare',cfgPath,workspace]); cli(['snapshot',workspace,'--output',before]);
    const started=performance.now();
    conn=await connect({obsidianVersion:APP_VERSION,obsidianInstallerVersion:APP_VERSION,vault,host:'127.0.0.1',isObsidianAppVisible:false,shouldRemoveVaultOnDispose:false,shouldDisableSandbox:false,shouldThrowOnIncompatibleInstaller:true,shouldThrowOnSilentAsarFallback:true,commandTimeoutInMilliseconds:30000});
    const state=await waitForIndex(conn);
    if(state.appVersion!==APP_VERSION||state.pluginVersion!==PLUGIN_VERSION||path.resolve(state.vaultPath)!==path.resolve(vault)) throw new PilotError('Runtime app/plugin/vault does not match the exact test selection.');
    delete state.vaultPath;report.actual=state;report.bootAndIndexMs=Math.round(performance.now()-started);
    // Wait for the plugin's own asynchronous startup settings queue, then settle the known 500 ms initial routing callback.
    await conn.evalInObsidian({callback:async ({app})=>{await app.plugins.plugins['unique-suite']._saveQueue;return true;}});
    await delay(settleMs);
    cli(['snapshot',workspace,'--output',baseline]);
    report.startupChanges=JSON.parse(cli(['compare',before,baseline,'--json'],[0,1]).stdout);
    const startupText=await readUtf8File(path.join(vault,diary));
    // Capture bounded digest/known-link diagnostics before validation, not arbitrary file contents.
    report.startupDiaryObservation=observeDiary(startupText,originalBody);
    bindDiaryToSnapshot(startupText,JSON.parse(await readFile(baseline,'utf8')));
    const diaryProof=validateStartupDiary(startupText,originalBody);
    const diaryModified=report.startupChanges.changes.modified.includes(diary);
    if(diaryModified!==diaryProof.normalizationOccurred)throw new PilotError('Startup diary observation does not agree with the captured manifest.');
    report.startupNormalization={occurred:diaryProof.normalizationOccurred,metadata:diaryProof.metadata,bodyByteIdentical:true,prefixSha256:sha(Buffer.from(diaryProof.prefix,'utf8')),prefixBytes:Buffer.byteLength(diaryProof.prefix,'utf8')};
    const bootViolations=validateUniqueStartup(report.startupChanges,diaryProof);
    if(bootViolations.length) throw new PilotError('Unexpected startup change(s); inspect relative-path startup diff.');
    const wantedDiary=diaryProof.prefix+wantedBody;
    // The genuine plugin receives a real Obsidian vault deletion event. Do not call or duplicate its cleanup handler.
    const opStart=performance.now();
    report.vaultDeleteInvoked=await conn.evalInObsidian({callback:async ({app,obsidianModule})=>{
      const file=app.vault.getAbstractFileByPath('Folder/Note.md');
      if(!(file instanceof obsidianModule.TFile)) throw new Error('Exact delete target is absent.');
      await app.vault.delete(file,true);
      return !app.vault.getAbstractFileByPath('Folder/Note.md');
    }});
    if(report.vaultDeleteInvoked!==true) throw new PilotError('Obsidian did not delete target.');
    const deadline=performance.now()+10000;
    let observedDiary=null;
    do {
      observedDiary=await conn.evalInObsidian({callback:async ({app})=>{const f=app.vault.getAbstractFileByPath('Diario/2026-10/2026-10-16.md');return f?await app.vault.read(f):null;}});
      if(observedDiary===wantedDiary) break;
      await delay(250);
    } while(performance.now()<deadline);
    report.operationMs=Math.round(performance.now()-opStart);
    // Emit literal diary text only when exactly identical to the predeclared synthetic expected text.
    // Mismatches remain diagnosable without exporting arbitrary plugin-generated content.
    report.diaryObservation=observeDiary(observedDiary,wantedDiary);
    await conn[Symbol.asyncDispose](); conn=undefined;
    const afterClose=await readUtf8File(path.join(vault,diary));
    report.postCloseDiaryObservation=observeDiary(afterClose,wantedDiary);
    const positive=cli(['verify',cfgPath,workspace,'--before',baseline,'--json'],[0,1]);
    report.positiveExit=positive.status;report.positive=JSON.parse(positive.stdout);
    if(positive.status!==0||report.positive.passed!==true||!report.diaryObservation.matchesExpected) throw new PilotError('Actual Unique cleanup differs from the original contract; inspect diary diagnostics and full diff.');
    validateRuntimeDiary(afterClose,diaryProof.prefix,wantedBody);
    report.runtimeDiaryExact=true;
    // Controlled negative after the actual app has closed: change only the synthetic canary.
    const canaryFile=path.join(vault,canary),original=await readFile(canaryFile);
    if(!original.equals(Buffer.from(cfg.fixtures.find(x=>x.path===canary).content,'utf8'))) throw new PilotError('Canary differs before controlled negative.');
    await writeFile(canaryFile,Buffer.concat([original,Buffer.from('Controlled negative mutation.\n')]));
    const negative=cli(['verify',cfgPath,workspace,'--before',baseline,'--json'],[1]);
    report.negativeExit=negative.status;report.negative=JSON.parse(negative.stdout);
    validateControlledNegative(report.negative,cfg.assertions);
    validateRuntimeDiary(await readUtf8File(path.join(vault,diary)),diaryProof.prefix,wantedBody);
    report.negativeDiaryExact=true;
    report.passed=true;
  } catch(error) { report.error=error instanceof PilotError?error.message:'Runner or filesystem operation failed; inspect CI logs.'; }
  finally {
    if(conn) try{await conn[Symbol.asyncDispose]();}catch{report.passed=false;report.cleanupError='Owned app disposal failed';}
    try{await rm(runDir,{recursive:true,force:true});}catch{report.passed=false;report.cleanupError='Synthetic workspace cleanup failed';}
  }
  return report;
}

async function main(){
  const [artifactDirectory,reportFile,...other]=process.argv.slice(2);
  if(!artifactDirectory||!reportFile||other.length)throw new PilotError('Usage: node unique-pilot.mjs PINNED_ARTIFACT_DIRECTORY NEW_REPORT.json');
  if(process.env.NOTEINVARIANT_ENABLE_REAL_OBSIDIAN!=='1'||process.env.CI!=='true'||process.env.RUNNER_ENVIRONMENT!=='github-hosted'||process.platform!=='linux')throw new PilotError('Opt-in required on a dedicated GitHub-hosted Linux runner only.');
  const {connectToCdp}=await import('obsidian-integration-testing');
  const report=await executePilot({artifactDirectory,connect:connectToCdp,evidenceMode:'real-obsidian-unique-pilot'});
  await writeFile(reportFile,JSON.stringify(report,null,2)+'\n',{flag:'wx'});
  if(!report.passed)process.exitCode=1;
  console.log(report.passed?'Unique Suite real-desktop pilot passed.':'Unique Suite pilot failed; inspect exact report.');
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(e=>{console.error(e.message);process.exitCode=2;});
