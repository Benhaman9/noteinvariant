# Adopt NoteInvariant in continuous integration

The tool itself requires no runtime dependencies beyond Python >=3.10. Installation still uses the Python packaging toolchain. Build in a new environment and pin a verified version when adopting it in any other repository. A candidate checkout can be installed directly without a registry.

## GitHub Actions consumer recipe

Use a trusted, reviewed NoteInvariant source tree in `tools/noteinvariant` (for example a submodule at a verified commit) and add your own synthetic scenario at `tests/vault/migration.json`. The repository path and future package publication are not assumed here.

```yaml
name: Vault regression
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  vault-contract:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
        with:
          submodules: true
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install reviewed tool
        run: python -m pip install ./tools/noteinvariant
      - name: Run fixture regression
        run: noteinvariant run tests/vault/migration.json --json > vault-report.json
      - name: Preserve synthetic result
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: vault-contract
          path: vault-report.json
          if-no-files-found: warn
```

This basic recipe verifies **declarative** behavior; it does not invoke your plugin. For a real application test, use a separate isolated runner and follow the [external guide](external-runners.md). Pin action revisions to reviewed full commits in security-sensitive workflows. Do not pass production secrets or use a privileged trigger for untrusted contributions. Never upload a personal vault, application credential store or entire runner directory.

## Reproduce failures

Clone the exact tested commit, use the same Python version, install NoteInvariant and run the failing scenario locally with synthetic inputs. The JSON report preserves path-level evidence suitable for reviewing differences, not source contents or history. Timing thresholds need similar hardware and load for meaningful comparisons.
