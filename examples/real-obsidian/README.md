# Optional real-desktop Obsidian integration

This is a **manual, opt-in example**, not a requirement for the core CLI. It complements the existing open-source [Obsidian Integration Testing](https://mnaoumov.dev/obsidian-integration-testing/) runner rather than implementing its own desktop launcher. The self-authored fixture plugin migrates two synthetic notes, creates an audit note, deletes a disposable old index and leaves a canary unchanged. No real user vault is accepted.

The wrapper prepares a fresh disposable vault using NoteInvariant, validates the exact runtime version and vault path, checks startup changes before running plugin code, calls the fixture's method inside the running Obsidian renderer, disposes the app, then verifies the resulting filesystem and exact note contents against a separate post-startup snapshot. Only a small explicit set of generated Obsidian configuration files is accepted during startup, and the full startup diff remains recorded. During the action, the core contract permits only exact `workspace.json` and `workspace-mobile.json` runtime changes. A new unexpected metadata file or a deleted fixture fails closed.

## Status and evidence boundaries

The included offline adapter tests execute the fixture using a deliberately fake Obsidian API against the real NoteInvariant filesystem CLI. Reports have `evidenceMode: adapter-test`; they are **not** proof that Obsidian works. The optional real runner produces `evidenceMode: real-obsidian-runner` and validates `obsidianModule.apiVersion`; its nested NoteInvariant verification remains `external-unverified` because the core does not attest the external application. The requested installer version is independently pinned and checked by installer archive SHA-256 on hosted CI; the application validates its reported API version. [The December 26, 2026 CI run](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) passed both real-application fixture tests in Obsidian 1.8.10 and 1.16.2 on Linux x64 (Ubuntu 24.04), with the Chromium sandbox enabled. Both jobs report `Real Obsidian fixture contract passed.`, and both completed helper cleanup. The result applies only to this synthetic fixture, these versions and this Linux environment; it is not a security or plugin compatibility certification. The run includes JSON report artifacts (retained seven days), and the job logs are separate evidence. Timings are observed elapsed times, not controlled benchmark or memory measurements.

## Run in a dedicated disposable CI worker

- Node.js 22+; Python 3.10+; NoteInvariant installed from the checked-out source.
- Linux desktop libraries and a real X display or Xvfb. Use a **fresh, dedicated runner with no credentials, no personal vaults, no mounted private data**, no secret tokens, and a restrictive external environment. An isolated app profile is not an OS security sandbox. Do not run arbitrary plugin code; the bundled fixture is the only plugin this example requests.
- Review the exact package lock and dependency supply chain. Obsidian is proprietary; the runner downloads the public release separately; no Obsidian binary or source is distributed by NoteInvariant. Review applicable Obsidian terms before running.

```sh
# from the NoteInvariant repository root
python3 -m pip install .
cd examples/real-obsidian
npm ci --ignore-scripts --no-audit --no-fund
NOTEINVARIANT_TEST_CLI=1 npm test
# on the disposable runner only; choose a fresh report filename
CI=true NOTEINVARIANT_ENABLE_REAL_OBSIDIAN=1 xvfb-run -a npm run test:obsidian -- 1.8.10 1.8.10 report-1.8.10.json
```

The accompanying workflow is manual-only on the default branch, with exact public app and installer versions and commit-pinned GitHub actions. Electron sandbox disabling and installer/ASAR fallbacks are explicitly disallowed in the example. The example does not use beta releases, accounts, or attach to an existing app. A real runtime failure is not suppressed or relabeled as a pass.

### Linux hosted CI installer provenance

The manual GitHub-hosted job independently downloads and verifies the exact official x64 Linux tarballs (size and SHA-256), rejects unsafe archive members and extracts without elevated permissions. The older 1.8.10 release predates GitHub asset digests; its pinned SHA-256 comes from [Nixpkgs' historical release package](https://github.com/NixOS/nixpkgs/blob/ed1f41e7ddd65e3ff28028176dd4d3fd243347f1/pkgs/by-name/ob/obsidian/package.nix). The 1.16.2 hash comes from [official release metadata](https://api.github.com/repos/obsidianmd/obsidian-releases/releases/tags/v1.16.2). Both downloads were independently matched to those pins before adding the workflow. The hosted job gives only the verified Chromium sandbox helper root ownership and mode 4755, as required by [Chromium's Linux SUID sandbox documentation](https://chromium.googlesource.com/chromium/src.git/%2Bshow/51ee9a36abe15aec3ce100263f4f412d1e4d3099/docs/linux/suid_sandbox_development.md); the app runs unprivileged, no global sandbox settings are modified, and cleanup removes the helper. Do not copy this privileged setup to a personal or persistent machine. A sandbox initialization failure remains a real failure.

See the runner's [manual CDP connection guide](https://mnaoumov.dev/obsidian-integration-testing/guides/debugging/), [transport options](https://mnaoumov.dev/obsidian-integration-testing/guides/transports/), [version matrix](https://mnaoumov.dev/obsidian-integration-testing/guides/version-matrix/), [Obsidian public releases](https://github.com/obsidianmd/obsidian-releases/releases), and [developer guidelines](https://docs.obsidian.md/plugins/releasing/guidelines).

## Español

Ejemplo de integración **manual y optativo** con Obsidian de escritorio real. Usa un plugin propio diminuto y una bóveda sintética descartable. Verifica que Obsidian haya abierto la versión y ruta pedidas, compara los archivos antes y después del arranque, ejecuta una migración mediante la API del plugin y verifica el contrato una vez cerrada la aplicación. No acepta bóvedas personales ni plugins arbitrarios. El perfil independiente no equivale a un sandbox del sistema operativo; ejecutar solo en un runner dedicado, limpio, sin secretos ni archivos privados. Las pruebas locales del adaptador imitan la API y prueban la CLI de verdad; **no acreditan compatibilidad real con Obsidian**. [La ejecución CI del 26 de diciembre de 2026](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) superó ambas pruebas, con Obsidian 1.8.10 y 1.16.2 en Linux x64 (Ubuntu 24.04), utilizando un plugin sintético propio y el sandbox de Chromium habilitado. Ambos trabajos verificaron los archivos oficiales por SHA-256, ejecutaron el contrato y eliminaron el privilegio del auxiliar de Chromium. El resultado solo ampara ese escenario, no otros sistemas operativos, dispositivos o plugins. Los informes JSON se conservan siete días en la ejecución.
