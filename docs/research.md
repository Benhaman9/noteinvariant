# Ecosystem research and product decision

**Research date:** 2026-12-26. This is a technical landscape review based on public primary sources, not a quantitative survey, an exhaustive proof of absence, a security audit, or test results. Features of third-party tools below are those documented by their maintainers; no independent execution of those tools is claimed here.

## Problem statement

Plugins may write, rename, migrate or delete files in a user's personal vault. A unit test might pass while an unintended file is modified, and an application smoke test might pass without establishing that all unrelated notes and attachments were preserved. The proposed solution is a runner-independent integrity contract over an explicitly synthetic workspace. The contract asks **what changed, what should not have changed, and whether the change was within the declared budget**, not just whether a command returned success.

## What already exists

| Tool | Documented strengths | Relationship to NoteInvariant |
| --- | --- | --- |
| [Official sample plugin](https://github.com/obsidianmd/obsidian-sample-plugin) and [Obsidian API](https://github.com/obsidianmd/obsidian-api) | TypeScript declarations, build template, release artifacts and version mapping | Keep the native development workflow; the tool does not replace compilation or release tooling. |
| [Official ESLint plugin](https://github.com/obsidianmd/eslint-plugin) / [official workflows](https://github.com/obsidianmd/obsidian-workflows) | Source rules, including API/version and policy checks; CI lint/release validation | Use directly for lint and manifest/release policy. Do not recreate the scanner. |
| [Community directory FAQ](https://docs.obsidian.md/community-directory/faq) and [review workflow](https://docs.obsidian.md/community-directory/manage-entry) | Automated checks on manifest, release assets, source and reproducible build; preview scan on branch/tag/SHA | Independent behavior/integrity checks complement these; there is no claim of official approval. |
| [Obsidian CLI](https://obsidian.md/help/cli), [development workflow](https://docs.obsidian.md/plugins/workflow) | Developer commands, plugin reload, shell automation, console and screenshots | Commands target an actual app; use only inside a deliberately isolated, authorized instance. CLI itself is not a plugin sandbox. |
| [Obsidian Test Mocks](https://mnaoumov.dev/obsidian-test-mocks/) | In-memory API mocks; fixtures; strict behavior for unimplemented properties; Jest/Vitest support | Keep pure/unit tests here. Mark all mock evidence as such; disk-level results from actual filesystem need their own tests. |
| [WDIO Obsidian Service](https://webdriver.io/docs/wdio-obsidian-service), [launcher](https://jesse-r-s-hines.github.io/wdio-obsidian-service/obsidian-launcher/README.html) | Real Obsidian sessions, version matrix, test vaults, Windows/macOS/Linux/Android and CI | Mature E2E option. Connect via a runner-neutral contract, rather than building another launcher. |
| [Obsidian Integration Testing](https://mnaoumov.dev/obsidian-integration-testing/) | Actual app through CDP or Appium; private profiles, version pinning/matrix, Vitest/Jest | Alternative real-runtime integration, distinct from mock tests. |
| [obsidian-e2e](https://github.com/chhoumann/obsidian-e2e) | Vitest fixtures, per-checkout instance, vault assertions, screenshots, Linux CI | Useful overlap. The core value here must be a portable integrity policy, baseline evidence and cross-runner reports, rather than fixtures alone. |
| [obsidian-test](https://github.com/b-camphart/obsidian-test) | Tests inside application using Node test runner, temporary vault, exit status and cached results | Alternative in-app tests; force actual execution when producing fresh evidence, not replayed logs. |
| [obsidian-plugin-validator](https://github.com/philpalmieri/obsidian-plugin-validator) | Local manifest checks, official lint rules and optional build verification | Existing tooling covers release-shape/static validation; don't recreate it as the core feature. |

These are documented capabilities, not evidence that a particular framework was tested successfully with NoteInvariant. Some frameworks perform file assertions, provide temporary vaults and expose rich reports; **we do not claim to be the first testing tool for Obsidian**, or that existing users are unable to write similar assertions. The opportunity is a configurable, repeatable *whole-vault* integrity check that can be used independently of any chosen runtime, provides a consistent structured artifact, and catches unexpected effects automatically rather than requiring a bespoke assertion for every unrelated file.

## Evidence of developer needs

The examples are maintainer reports and public issues, not our discoveries, not verified security vulnerabilities, and not an estimate of prevalence.

| Evidence | What it motivates |
| --- | --- |
| [LiveSync #1424](https://github.com/vrtmrz/obsidian-livesync/issues/1424): maintainer-facing report that externally moved notes were restored at old paths in some circumstances. | Compare expected additions, removals, moves and preserved bytes after a restart or migration. |
| [LiveSync architecture decision on real Obsidian E2E](https://github.com/vrtmrz/obsidian-livesync/blob/main/docs/adr/2026_06_real_obsidian_e2e.md): project describes mismatch between simulated and real startup, events, vault reflection and lifecycle. | Clearly separate simulation from real app evidence; maintain adapters and use actual app for app-specific behavior. |
| [Sync Engine #202](https://github.com/hesprs/sync-engine/issues/202): reported migration failure on a vault containing 2,000+ files. | Generate deterministic small/large workloads; test migrations, rollback, idempotence, and performance under declared limits. A failed migration is not necessarily data loss. |
| [Excalidraw developer discussion #179](https://github.com/obsidianmd/eslint-plugin/issues/179): compatibility tension from maintaining an older API floor while adopting newer APIs. | Report minAppVersion and target versions; use official type/lint checks plus real-version tests. A manifest alone isn't a compatibility test. |
| [Charted Roots developer decisions](https://github.com/banisterious/obsidian-charted-roots/blob/main/docs/developer/design-decisions.md): maintainer documents data-loss regressions in relationship handling and need for testable pure transformations in migrations. | Preserve unrelated frontmatter and attachments; use contract based on expected changes, and repeat migrations to establish idempotence. |
| [Obsidian Git test setup](https://github.com/Vinzent03/obsidian-git/blob/master/tests/README.md): local API stub plus temporary Git repos. | Respect existing test stacks; permit integration with real files without requiring adoption of another app launcher. |

Official guidance confirms the importance of using separate development vaults ([Build a plugin](https://docs.obsidian.md/plugins/build)), atomic editing methods and path normalization ([Vault API](https://docs.obsidian.md/plugins/vault), [Guidelines](https://docs.obsidian.md/plugins/releasing/guidelines)), and startup/lifecycle optimization ([Load time](https://docs.obsidian.md/plugins/guides/load-time), [Plugin anatomy](https://docs.obsidian.md/plugins/anatomy)). These do not eliminate the need to exercise plugin behavior against data fixtures.

## Product recommendation

Prioritize a compact, independently testable core:

1. Generate synthetic vaults reproducibly from a seed. Include nested Markdown paths, multi-byte text, frontmatter, wikilinks, binary attachments and explicitly supported edge cases. A generated test workspace must never be mistaken for a real user's vault. Coverage of each special-case fixture must be demonstrable.
2. Capture deterministic sorted path/length/digest manifests. A digest is evidence about bytes, not authorship or the semantic meaning of a change. Record schema/tool version; no timestamps or host paths in reproducible manifests. Do not silently normalize content.
3. Compare two states and classify added/removed/modified paths; conservatively infer renames only if unambiguous or explicitly declared. Enforce explicit expected/allowed changes, preserve sentinels, and make a failure machine-readable. Default deny unexpected changes rather than hide them.
4. Expose local CLI and JSON output with meaningful exit statuses; use atomic output and bounded traversal, no external telemetry. Report mode and evidence provenance. Avoid dumping note content in artifacts.
5. Provide an independently runnable example that passes with an expected change and fails after an intentionally introduced change or loss. Distinguish a fixture mutation demonstration from reproduction of an actual upstream plugin bug.

Recommended execution levels:

- **Filesystem contract** (the foundational independent layer): real disk operations / synthetic fixtures, no Obsidian API.
- **Mock/API simulation**: tests invoke authorized plugin code using an API double; reports label what is simulated and never imply real app compatibility.
- **Real Obsidian integration**: optional existing framework launches a private app instance, loads a built authorized plugin and reports exact app version, OS, and runtime. It feeds before/after manifests to the same contract. If app access or a suitable isolated runner is unavailable, mark the check skipped or not run, not passed.
- **Static compatibility**: validate manifest and mapping, call official lint where available, and report declared targets. A passing static check does not mean the runtime actually ran.

A sensible real-app matrix starts with the plugin's minimum supported version and pinned latest stable version (record exact versions). Add desktop OS and Android/iOS only as actually tested and supported by the plugin, never extrapolate. For timing use a monotonic clock, declare start/end, workload seed/count/bytes, record runtime and hardware/OS, distinguish the tool's own wall time and child process measurement. Repetitions and median/p95 become useful only with adequate samples. Report a budget result rather than market a benchmark from one machine. Do not promise hard resource enforcement where only metrics or a process timeout exist.

### Security and limitations

Obsidian plugins can access the host filesystem and internet using application permissions ([official plugin security guidance](https://obsidian.md/help/Extending%2BObsidian/Plugin%2Bsecurity)). A temporary vault and private profile prevent accidental interference but are **not** an OS-level security boundary. No test runner can guarantee malicious plugin code cannot modify host files merely because it supplies a vault path. The recommended core must be safe without executing plugin code. Treat external runners and projects as explicitly authorized, run only with no personal mounts or credentials in a disposable restricted VM or properly configured OS sandbox, deny network unless a test explicitly needs it, and bound time/files/bytes/process use. Do not execute package lifecycle scripts or unknown commands on a developer's normal host.

The fixture/diff utility should reject absolute and escaping paths, traversal through links/reparse points, unsafe hard links or special files, and malformed or duplicate normalized paths. Check actual implementation and platform behavior rather than making portability or race-free claims. Use unique workspaces, refuse overwrite or a nonempty target by default, refuse existing personal vaults, and avoid recursively deleting a caller-selected path. Fail on excessively large/generated contents within supported bounds. Validate manifest shape and version, check the declared scope, reject suspicious changes and avoid leaking filenames or note contents outside explicitly generated workspaces. Resource limits and file checks reduce risks; they do not certify arbitrary code as safe.

## Differentiation and decision

Pick **NoteInvariant** as the provisional brand: it describes the contract approach without implying absolute safety or restricting the concept to one application. A December 26 read-only search for `noteinvariant` and `note-invariant` produced no exact GitHub repository names in the search results; npm and PyPI endpoints for both returned HTTP 404. Existing unrelated software uses the provisional earlier name [VaultLab](https://github.com/bobbyni819/vaultlab). This check is not a trademark search, a reservation or a guarantee of availability at publication.

Focus on proof of integrity across a portable file corpus. In particular, prefer the following before feature expansion:
- actual negative tests showing an unexpected edit, deletion, binary alteration and invalid path trigger failures;
- documented fixture provenance, reproducible JSON evidence, no overbroad ignore rules;
- integration using existing runner rather than a new app launcher;
- tests runnable by a developer without private data or external accounts;
- honest status of each feature, e.g. tested, companion example, static-only, or planned.

## Resumen ejecutivo (español)

La oportunidad no es reinventar el testing en Obsidian. Hay herramientas consolidadas de lint, revisión, automatización, simulaciones y ejecución de la aplicación real. NoteInvariant propone una capa complementaria de **contratos de integridad de bóvedas sintéticas**: registrar el estado de todos los archivos cubiertos antes y después de una prueba, declarar qué cambios se esperan y detectar modificaciones, pérdidas o archivos inesperados.

Problemas reales reportados por mantenedores (sin reproducirlos aquí): notas movidas que reaparecen ([LiveSync #1424](https://github.com/vrtmrz/obsidian-livesync/issues/1424)); una migración que falla con más de 2.000 archivos ([Sync Engine #202](https://github.com/hesprs/sync-engine/issues/202)); compatibilidad de APIs nuevas con versiones mínimas antiguas ([Excalidraw #179](https://github.com/obsidianmd/eslint-plugin/issues/179)); regresiones y migraciones difíciles de probar ([Charted Roots](https://github.com/banisterious/obsidian-charted-roots/blob/main/docs/developer/design-decisions.md)). Son ejemplos, no estadísticas ni vulnerabilidades descubiertas por este proyecto.

El núcleo debe empezar por resultados verificables de archivos y fixtures, declaraciones explícitas de cambios permitidos e informes JSON. Integrar los simuladores y runners de Obsidian existentes antes que reescribirlos. Las pruebas de archivos no acreditan uso real de la aplicación; los mocks no prueban compatibilidad real. Cada informe debe identificar su modo y evidencia. Una bóveda temporal no contiene por sí sola el código malicioso; la ejecución de plugins autorizados exige un entorno desechable y aislado del usuario. No escanear documentos privados ni afirmar seguridad absoluta.

Los indicadores de éxito son fallas reales reproducibles (incluidas fallas provocadas y etiquetadas), instalaciones sencillas, CI y adopción voluntaria por desarrolladores que puedan comprobar los resultados, no una cifra arbitraria de estrellas. La revisión del paisaje se realizó el 26 de diciembre de 2026.
