<p align="center"><img src="assets/wordmark.svg" alt="NoteInvariant — The vault is the contract" width="440"></p>

# Catch unexpected changes before users do.

**NoteInvariant is an independent, local-first regression harness for Obsidian plugin developers.** Define a synthetic vault and its expected file changes. Run a deterministic scenario, compare content hashes, and fail the check if a file is missing, unexpectedly changed or unexpectedly created.

[Español](README.es.md) · [Scenario format](docs/scenarios.md) · [Security model](SECURITY.md) · [Roadmap](ROADMAP.md)

## Why this exists

Unit tests can tell you that a function returns the right result. An application runner can tell you that a command works on screen. But if a migration rewrites a note outside its intended folder, neither necessarily tells you which files were affected. NoteInvariant makes that boundary explicit: the **expected change set** is an assertion, not just a screenshot or an exit code.

- Generate synthetic, repeatable notes and exercise bounded, declarative filesystem operations.
- Compare before/after snapshots by SHA-256 hash and path.
- Make missing or unexpected file changes visible with a human-friendly report or JSON for CI.
- Inspect plugin metadata without loading the plugin.
- Prepare a disposable workspace for an independently isolated application runner, then inspect the resulting changes.

**This is not an Obsidian emulator or a security sandbox.** Declarative tests execute filesystem operations, not the Obsidian API. Static inspection cannot establish runtime compatibility. External verification attests only the observed file state; use a properly isolated, separately configured runner to test the real application.

**See the regression contract in action:** these images come from actual CLI output, not a mockup. [Reproduce the demo](docs/demo/README.md).

![Actual synthetic passing and failing regression results](assets/regression-demo.svg)

## Start in under five minutes

Prerequisites: Python 3.10 or newer, a temporary development checkout of this project, and pip.

```sh
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell (instead):
# .venv\Scripts\Activate.ps1
python -m pip install .
noteinvariant demo
```

The demo uses synthetic material only. No Obsidian account, real-world notes or API keys are required.

Run a saved JSON scenario:

```sh
noteinvariant run path/to/scenario.json
noteinvariant run path/to/scenario.json --json
```

Inspect a plugin checkout's manifest and compare its declared minimum with selected numeric versions:

```sh
noteinvariant inspect path/to/plugin --app-version 1.8.10 --json
```

### Already using a test runner?

NoteInvariant complements tools such as [WDIO Obsidian Service](https://github.com/jesse-r-s-hines/wdio-obsidian-service) rather than replacing UI or API tests. Prepare a disposable test vault with `prepare`, use your own isolated runner, then validate its file state with `verify`. See the [external runner guide](docs/external-runners.md). A [manual real-app fixture](examples/real-obsidian/README.md) is provided. [The December 26, 2026 CI run](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) passed both real-application fixture tests in Obsidian 1.8.10 and 1.16.2 on Linux x64 (Ubuntu 24.04), with the Chromium sandbox enabled. Those two tests verify the bundled synthetic plugin. A separate [real Unique Suite pilot](https://github.com/Benhaman9/noteinvariant/actions/runs/52006021937) passed one deletion/diary integrity scenario with the pinned production plugin 0.2.13 in Obsidian 1.16.2 on Linux x64, including a deliberately detected canary mutation. The [three owner-authorized repository pilots](pilots/README.md) distinguish this real-app evidence from the static, modeled and reviewed-source evidence; no other pilot, OS or scenario is implied.

## What a result means

| Mode | Evidence | Does **not** establish |
| --- | --- | --- |
| Declarative scenario | Exact changes and model assertions on a synthetic filesystem | Obsidian API behavior or plugin runtime correctness |
| Static inspection | Manifest metadata, version mappings and main.js presence | Compatibility, lack of vulnerabilities or correct cryptography |
| External verification | File state observed after separately executed work | What ran, app version, outside-vault side effects or sandbox isolation |
| Actual Obsidian execution | Bundled synthetic fixture passed in 1.8.10 and 1.16.2; pinned Unique 0.2.13 deletion contract passed in 1.16.2 (Linux x64, separate runner) | Other plugins, platforms or scenarios not executed |

Use the same fixture, seed, version and environment when comparing performance. Reports include elapsed time, Python CPU time and peak traced Python allocations, not Obsidian timings, native-process RSS or plugin resource use. Static inspection compares the supplied app version to the manifest’s declared minimum: meeting it is not runtime confirmation; a below-minimum classification must be interpreted explicitly rather than treated as a general metadata validation error.

## Adopt in CI

Use a fresh checkout and Python environment; install from a trusted pinned release or verified commit. A non-passing run must fail CI. Archive the JSON report, not your actual vault. See [CI recipe](docs/ci.md) and the [examples](docs/scenarios.md).

## Project

Read the [contribution guide](CONTRIBUTING.md), [security policy](SECURITY.md), [code of conduct](CODE_OF_CONDUCT.md) and [roadmap](ROADMAP.md).

Learn more about the [ecosystem research](docs/research.md) and [community plan](docs/community-plan.md).

MIT-licensed. Independent project; not affiliated with or endorsed by Obsidian. No official compatibility certification. Built for plugin maintainers who want to show exactly what their test changes.
