import { spawnSync } from 'node:child_process';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';

const pluginId = 'noteinvariant-fixture';
const base = path.dirname(fileURLToPath(import.meta.url));
const pluginPath = `.obsidian/plugins/${pluginId}`;
const versionPattern = /^\d+\.\d+\.\d+$/;
// Boot is itself monitored. No arbitrary .obsidian/ or wildcard exclusion.
const bootMetadata = new Set([
  '.obsidian/app.json', '.obsidian/appearance.json', '.obsidian/core-plugins.json',
  '.obsidian/core-plugins-migration.json', '.obsidian/community-plugins.json',
  '.obsidian/hotkeys.json', '.obsidian/workspace.json', '.obsidian/workspace-mobile.json',
  '.obsidian/graph.json', '.obsidian/types.json', '.obsidian/bookmarks.json'
]);

export function parseVersions(appVersion, installerVersion) {
  if (!versionPattern.test(appVersion ?? '') || !versionPattern.test(installerVersion ?? '')) {
    throw new Error('Both app and installer must be exact public x.y.z versions.');
  }
  return { obsidianVersion: appVersion, obsidianInstallerVersion: installerVersion };
}

export function validateStartupDiff(result) {
  if (result?.mode !== 'manifest-comparison' || result.schemaVersion !== 1 || !result.changes) {
    throw new Error('Unexpected NoteInvariant comparison result.');
  }
  const violations = [];
  for (const kind of ['added', 'modified', 'deleted']) {
    const paths = result.changes[kind];
    if (!Array.isArray(paths) || paths.some(file => typeof file !== 'string')) throw new Error('Malformed change list.');
    for (const file of paths) {
      // Do not silence deletions even from application metadata.
      if (kind === 'deleted' || !bootMetadata.has(file)) violations.push(`${kind}: ${file}`);
    }
  }
  return violations;
}

export async function buildConfig() {
  const fixture = [{path:'SYNTHETIC.md',content:'NoteInvariant disposable test fixture.\n'},
    {path:'Legacy.md',content:'# Legacy\n\nSynthetic payload retained.\n'},
    {path:'Obsolete.md',content:'Disposable old index.\n'},
    {path:'Preserve.md',content:'UTF-8: café — untouched.\n'},
    {path:'.obsidian/community-plugins.json',content:JSON.stringify([pluginId])}];
  for (const filename of ['manifest.json','main.js']) {
    fixture.push({path:`${pluginPath}/${filename}`,content:await readFile(path.join(base,'fixture-plugin',filename),'utf8')});
  }
  return {
    schemaVersion:1, name:'real-obsidian-fixture-migration', seed:1,
    fixtures:fixture, steps:[],
    expectedChanges:{added:['Migrated.md','Migration log.md'],modified:[],deleted:['Legacy.md','Obsolete.md']},
    assertions:[
      {op:'assert_text',path:'Migrated.md',content:'# Migrated\n\nSynthetic payload retained.\n'},
      {op:'assert_text',path:'Migration log.md',content:'Migration completed.\n'},
      {op:'assert_text',path:'Preserve.md',content:'UTF-8: café — untouched.\n'},
      {op:'assert_missing',path:'Legacy.md'},{op:'assert_missing',path:'Obsolete.md'}
    ],
    allowedRuntimeChanges:['.obsidian/workspace.json','.obsidian/workspace-mobile.json'],
    limits:{maxFiles:100,maxBytes:2097152}
  };
}

// Local CLI only, never a shell command or project-supplied executable.
function localCli(args, expectedCodes = [0]) {
  const python = process.platform === 'win32' ? 'python' : 'python3';
  const result = spawnSync(python, ['-m','noteinvariant',...args], {
    encoding:'utf8', timeout:30000, maxBuffer:4*1024*1024,
    windowsHide:true, shell:false
  });
  if (result.error) throw result.error;
  if (!expectedCodes.includes(result.status)) throw new Error(`NoteInvariant ${args[0]} failed (exit ${result.status}): ${result.stderr.slice(0,2000)} ${result.stdout.slice(0,2000)}`);
  return result.stdout;
}

// Deliberately injectable for offline unit tests, which must never be labeled real-app evidence.
export async function executeExample({versions, connect, cli=localCli, evidenceMode='adapter-test'}) {
  const runDir = await mkdtemp(path.join(tmpdir(),'noteinvariant-obsidian-'));
  const workspace = path.join(runDir,'workspace');
  const vault = path.join(workspace,'vault');
  const configFile = path.join(runDir,'contract.json');
  const before = path.join(runDir,'before-boot.json');
  const afterBoot = path.join(runDir,'after-boot.json');
  const report = {schemaVersion:1, evidenceMode, requested:versions, actual:null, startedAt:new Date().toISOString(), passed:false};
  let conn;
  try {
    await writeFile(configFile, JSON.stringify(await buildConfig(),null,2)+'\n', {flag:'wx'});
    cli(['prepare',configFile,workspace]);
    cli(['snapshot',workspace,'--output',before]);
    const bootStarted = performance.now();
    conn = await connect({...versions,vault,host:'127.0.0.1',isObsidianAppVisible:false,shouldRemoveVaultOnDispose:false,shouldDisableSandbox:false,shouldThrowOnIncompatibleInstaller:true,shouldThrowOnSilentAsarFallback:true,commandTimeoutInMilliseconds:30000});
    report.startupMs = Math.round(performance.now()-bootStarted);
    report.actual = await conn.evalInObsidian({callback:({app,obsidianModule})=>({
      appVersion:obsidianModule.apiVersion,
      vaultPath:app.vault.adapter.getBasePath(),
      pluginLoaded:Boolean(app.plugins.plugins['noteinvariant-fixture'])
    })});
    if (report.actual?.appVersion !== versions.obsidianVersion) throw new Error('Runtime version does not match app pin.');
    if (typeof report.actual.vaultPath !== 'string' || path.resolve(report.actual.vaultPath) !== path.resolve(vault)) throw new Error('Runtime opened a different vault.');
    // Avoid exposing even the synthetic absolute path in the public report.
    delete report.actual.vaultPath;
    if (!report.actual.pluginLoaded) throw new Error('Self-authored fixture plugin was not loaded at app startup.');
    cli(['snapshot',workspace,'--output',afterBoot]);
    report.startupChanges = JSON.parse(cli(['compare',before,afterBoot,'--json'],[0,1]));
    const bootViolations = validateStartupDiff(report.startupChanges);
    if (bootViolations.length) throw new Error(`Unexpected startup changes: ${bootViolations.join('; ')}`);
    const started = performance.now();
    const completed = await conn.evalInObsidian({callback:async ({app}) => {
      const plugin = app.plugins.plugins['noteinvariant-fixture'];
      if (!plugin || typeof plugin.migrateSyntheticNotes !== 'function') throw new Error('Fixture method not available.');
      return await plugin.migrateSyntheticNotes();
    }});
    report.operationMs = Math.round(performance.now()-started);
    if (completed !== true) throw new Error('Fixture did not report completion.');
    await conn[Symbol.asyncDispose]();
    conn = undefined;
    report.integrity = JSON.parse(cli(['verify',configFile,workspace,'--before',afterBoot,'--json'],[0,1]));
    if (report.integrity?.passed !== true) throw new Error('Post-exit integrity contract failed.');
    report.passed = true;
  } catch (error) {
    report.error = error instanceof Error ? error.message : String(error);
  } finally {
    if (conn) {
      try { await conn[Symbol.asyncDispose](); } catch { report.passed=false; report.cleanupError='Owned app disposal failed'; }
    }
    try { await rm(runDir,{recursive:true,force:true}); } catch { report.passed=false; report.cleanupError='Synthetic workspace disposal failed'; }
  }
  // Avoid leaking an external path on mismatch.
  if (report.actual && typeof report.actual === 'object' && 'vaultPath' in report.actual) delete report.actual.vaultPath;
  return report;
}

async function main() {
  const [appVersion, installerVersion, reportFile, ...other] = process.argv.slice(2);
  if (other.length || !reportFile) throw new Error('Usage: node run.mjs APP_VERSION INSTALLER_VERSION NEW_REPORT.json');
  if (process.env.NOTEINVARIANT_ENABLE_REAL_OBSIDIAN !== '1') {
    throw new Error('Opt-in required: NOTEINVARIANT_ENABLE_REAL_OBSIDIAN=1. Use a dedicated disposable CI runner, not a personal machine.');
  }
  if (process.env.CI !== 'true') throw new Error('Example is restricted to an explicitly opted-in disposable CI environment.');
  const versions = parseVersions(appVersion, installerVersion);
  const { connectToCdp } = await import('obsidian-integration-testing');
  const report = await executeExample({versions,connect:connectToCdp,evidenceMode:'real-obsidian-runner'});
  await writeFile(reportFile,JSON.stringify(report,null,2)+'\n',{flag:'wx'});
  if (!report.passed) process.exitCode=1;
  console.log(report.passed ? 'Real Obsidian fixture contract passed.' : 'Real Obsidian fixture contract failed; inspect JSON report.');
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error=>{console.error(error.message);process.exitCode=2;});
}
