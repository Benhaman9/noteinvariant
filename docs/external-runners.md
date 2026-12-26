# Integrating with an independent test runner

NoteInvariant's external verification mode makes no claim about which application executed. To test real Obsidian, keep your existing runner and independently prove the actual application version, invocation, isolation and assertions.

## Suggested sequence

1. In a dedicated, nonprivileged, isolated test environment, prepare a **new** workspace:

   ```sh
   noteinvariant prepare migration.json disposable-test
   ```

2. Point your trusted, authorized runner to `disposable-test/vault`. Install dependencies and plugins only inside that separate environment, with no mount of your home directory, personal vaults, account tokens or SSH credentials. Restrict network, disk and process budgets at the OS/container/VM layer. Do not use this tool as an isolation mechanism.
3. If application startup seeds configuration or other files, capture a baseline after intentional setup and before the target action. Keep the before manifest outside the vault.

   ```sh
   noteinvariant snapshot disposable-test --output before.json
   ```

4. Run the intended plugin command using the runner's real API/UI. Record precise Obsidian app version, operating system, runner version, plugin commit/build and assertions. Quiesce the application, stop all writing processes, then verify:

   ```sh
   noteinvariant verify migration.json disposable-test --before before.json --json
   ```

5. Treat a missing or unexpected net change as a regression in the scenario contract, not proof of cause. Save the synthetic report separately. Investigate and rerun when the app-specific assertions fail, even if filesystem verification passes.

If the selected runner copies or replaces the vault, follow its documented fixture lifecycle and snapshot the **actual** disposable directory that was modified. Do not pass arbitrary vault folders to NoteInvariant. The marker, contract digest and baseline are intended to detect obvious mix-ups, not authenticate an untrusted runner.

Only documented runtime noise may be explicitly allowed in the contract; avoid broad `.obsidian/**` exclusions because settings are valuable data. Verify real plugin behavior, expected non-file side effects and UI interactions in your application's runner, not on the basis of this report.

## Supported version claims

Static inspection can flag a dependency on a minimum app version. Only an execution result from that actual version proves that the tested scenario ran on it. Keep a matrix of app version, installer/runtime version, OS, plugin commit, test type, outcome and report path. Do not equate desktop mobile-layout emulation with native Android/iOS.

## Existing tools to consider

- [WDIO Obsidian Service](https://github.com/jesse-r-s-hines/wdio-obsidian-service), with [its documentation](https://jesse-r-s-hines.github.io/wdio-obsidian-service/wdio-obsidian-service/README.html).
- [Obsidian Integration Testing](https://mnaoumov.dev/obsidian-integration-testing/).
- [obsidian-test](https://github.com/b-camphart/obsidian-test).
- [obsidian-e2e](https://github.com/chhoumann/obsidian-e2e).

These tools have different workspace lifecycle and runtime isolation mechanisms. The [bundled Obsidian Integration Testing fixture](../examples/real-obsidian/README.md) now has a narrow end-to-end proof: [The December 26, 2026 CI run](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) passed both real-application fixture tests in Obsidian 1.8.10 and 1.16.2 on Linux x64 (Ubuntu 24.04), with the Chromium sandbox enabled. Do not assume drop-in compatibility with other frameworks or arbitrary plugins.
