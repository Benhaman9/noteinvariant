# Scenario contracts (schema 1)

A scenario is a JSON document describing test material and the precise changes a run may make. Use relative portable paths with `/` separators. Use synthetic content, never notes copied from a real vault.

## Minimal example

Save as `migration.json`:

```json
{
  "schemaVersion": 1,
  "name": "Migrate an old note and update an index",
  "seed": 42,
  "fixtures": [
    {"path": "old.md", "content": "# Old title\n"},
    {"path": "index.md", "content": "[[old]]\n"},
    {"path": "untouched.md", "content": "Must remain unchanged.\n"}
  ],
  "steps": [
    {"op": "rename", "path": "old.md", "to": "new.md"},
    {"op": "write", "path": "index.md", "content": "[[new]]\n"}
  ],
  "assertions": [
    {"op": "assert_text", "path": "new.md", "content": "# Old title\n"}
  ],
  "expectedChanges": {
    "added": ["new.md"],
    "modified": ["index.md"],
    "deleted": ["old.md"]
  },
  "limits": {"maxFiles": 10, "maxBytes": 16384}
}
```

Run `noteinvariant run migration.json` (or add `--json` for automation). The rename should count as delete plus add because the contract records paths, not inferred intentions. If the file contents return to their original state, the net change is not reported: snapshots are not a complete history of intermediate operations.

### Portable paths and case-only renames

Every expected path must be distinct across and within the added, modified and deleted lists when compared using Unicode case-folding. For example, a contract cannot expect adding `Old.md` and deleting `old.md`: filesystems differ in case sensitivity, so a case-only rename is not a supported portable scenario. Use a genuinely different filename for a portable rename. Independent valid manifests may contain different casing; `compare` reports the observed spelling exactly as an addition and deletion, without claiming a portable rename.

## Fields

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Required integer 1. Unsupported versions fail closed. |
| `name` | Human-readable contract title. |
| `seed` | Optional deterministic generation seed; default 1. |
| `generatedNotes` | Optional number of synthetic, linked Markdown notes. |
| `fixtures` | Additional files specified as objects with `path` and text `content`. |
| `steps` | Ordered declarative operations. No arbitrary scripts or JavaScript. |
| `assertions` | Optional final assertions (`assert_text`, `assert_exists`, `assert_missing`). Evaluated in both declarative and external verification modes. |
| `allowedRuntimeChanges` | Optional array of exact workspace metadata paths from `.obsidian/workspace.json` and `.obsidian/workspace-mobile.json`; allowed incidental changes remain visible. |
| `expectedChanges` | Required object with `added`, `modified`, `deleted` lists. Use explicit paths. |
| `limits` | Optional scenario bounds, defined below. |

## Operations

| Operation | Additional field | Intent |
| --- | --- | --- |
| `create` | `content` | Make a new file. |
| `write` | `content` | Replace the specified file content. |
| `append` | `content` | Append text. |
| `rename` | `to` | Move a file to another relative path. |
| `delete` | None | Delete only the specified file. |
| `assert_text` | `content` | Check exact UTF-8 file text. |
| `assert_exists` | None | Check existence. |
| `assert_missing` | None | Verify absence. |

Each operation also needs `op` and `path`.

## Limits

Defaults: 2,000 files, 32 MiB total content, 3,000 ms per step, and 60,000 ms elapsed. Overrides cannot exceed the built-in bounds. Hard ceilings: 20,000 files, 128 MiB content, 10,000 steps and assertions combined. Measured elapsed time is affected by the machine and should be calibrated locally. No limit here constrains an external process.

## Compare

```sh
noteinvariant compare before.json after.json --json
```

A comparison describes observed additions, modifications and deletions. Empty directories and modification times do not participate. CLI status codes: 0 passing/comparison unchanged, 1 failed expectations or nonempty comparison change set, 2 invalid/unsafe input or usage. With a syntactically valid command and `--json`, operation reports and invalid-input errors are structured JSON on stdout; `snapshot` also uses JSON by default. A malformed command line (such as `run --json` without a config argument) is rejected by the argument parser before a report can be produced: exit 2, usage/error text on stderr, empty stdout. `--help` and `--version` are human-readable. In automation, check the exit code and parse stdout only if a report is present. A snapshot is an inventory at a point in time, not a copy of source files, a proof of who wrote them, or a backup. See [security](../SECURITY.md).


Editor schema / Esquema para editores: [contract.schema.json](contract.schema.json). La validación del CLI incluye restricciones adicionales de rutas, colisiones y límites. CLI validation includes additional path, collision and resource checks.

For CLI file arguments outside the current directory, use an absolute path rather than parent components (`..`), which are refused. Para argumentos fuera de la carpeta actual, usa una ruta absoluta.
