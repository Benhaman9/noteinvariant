# Changelog

Versioning follows [Semantic Versioning](https://semver.org/). This is an unreleased candidate; there is no package registry publication yet.

## 0.1.0 (unreleased)
- Strict versioned JSON contracts, deterministic synthetic notes, declarative file operations, final assertions.
- SHA-256 before/after manifests, exact change sets, metadata-only inspector, JSON and text reports.
- New disposable workspaces and external-runner handoff; explicit distinction between file-state evidence and runtime evidence.
- Portable path validation, link and nonregular file refusal, bounded data and elapsed-time checks.
- Unit and CLI tests, optional separately gated actual Obsidian fixture runner, bilingual documentation and pilot recipes.

**Post-release validation (2026-12-26):** [The December 26, 2026 CI run](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) passed both real-application fixture tests in Obsidian 1.8.10 and 1.16.2 on Linux x64 (Ubuntu 24.04), with the Chromium sandbox enabled. The bundled synthetic fixture passed; the three repository pilots initially had separate static and reviewed-source evidence, not actual-app compatibility evidence. No package or version change was made by this CI/documentation maintenance.

**Real-plugin evidence (2026-12-26):** [Unique Suite pilot CI](https://github.com/Benhaman9/noteinvariant/actions/runs/52006021937) passed a genuine deletion event and diary/canary integrity contract in Unique 0.2.13 on Obsidian 1.16.2 Linux x64. The first failed startup is retained; the controlled mutation was detected as expected. This does not certify other scenarios, apps, operating systems or the remaining pilots.

Not included: process-level sandbox, runtime certification, Obsidian API emulator, network or package publication.
