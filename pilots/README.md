# Pilot projects: evidence, not promises

These pilots use public, owner-authorized repositories pinned to exact commits. No repository has been changed. No real user vault, personal data, certificate or upstream build is required. The optional real desktop runner installs its own pinned dependencies. Project archive contents are intentionally not redistributed. The examples are independent, synthetic fixtures under the NoteInvariant license.

| Project | Pinned version and revision | Evidence |
| --- | --- | --- |
| [PDF Digital Signature](https://github.com/Benhaman9/obsidian-pdf-digital-signature/tree/65811b0899a002428113bfa529e80740eb82987d) | 1.2.5 / 65811b0 | Static manifest and bundle; modeled export writes only the designated output; negative control changes unrelated Markdown. |
| [Unique Suite](https://github.com/Benhaman9/unique-suite/tree/ca4bf9f163d0f82cc8c7901442a8dbd2667b11fd) | 0.2.13 / ca4bf9f | Static manifest; root and release bytes match; two reviewed, digest-pinned cleanup source fragments executed with mocked vault APIs; unrelated same-name note preserved. Negative control deletes that unrelated note. |
| [Obsidian security patches](https://github.com/Benhaman9/obsidian-security-patches/tree/94b96b213bcf8efbab5722aa5f12c57e40f79a60) | 94b96b2 / 7 distributions | Seven manifest/bundle checks and seven immutable vendor bundle hashes match lock. A modeled update changes distribution files while preserving existing settings and the vault. Negative control overwrites settings. |

The PDF export example deliberately uses a text sentinel with a PDF-like filename, **not a valid PDF or signature**. The security patch example uses an invented plugin and invented settings, not third-party code. These tests validate the proposed invariants and NoteInvariant's detection, not that the real plugins already perform these actions correctly. The injected failures demonstrate the detector; they are not discovered bugs in the pilot projects.

The Unique source-only pilot runs exactly the reviewed `removeLinkFromContent` and `handleFileDeletion` fragments. The harness supplies simulated APIs and metadata, checks all four synthetic file states, and rejects a mismatched source/fragment digest before execution. It executes none of the repository's imports, build scripts, packaged plugin code or lifecycle scripts. Node's VM is not represented as a sandbox for untrusted code. This is narrowly scoped, reviewed-source integration, not Obsidian application execution.

## Actual Unique Suite desktop evidence

On December 26, 2026, [the real-app CI run](https://github.com/Benhaman9/noteinvariant/actions/runs/52006021937) executed the checked-in Unique Suite 0.2.13 plugin at the pinned revision in Obsidian 1.16.2 on Ubuntu 24.04 x64. Startup diary metadata was validated without changing the body; the actual deletion event removed the fully qualified target references while preserving the same-basename note, ambiguous link and unrelated canary. The positive contract passed (exit 0); a deliberately modified canary caused the sole unexpected modification and exact assertion failure (exit 1), with no missing expected changes. [Reproduce the pilot](../examples/real-obsidian/UNIQUE-PILOT.md) and inspect the [unchanged JSON report](../evidence/unique-real-obsidian/real-pass-1.16.2.json). The first failed startup remains preserved. The PDF/signature and security-patch pilots below remain static or modeled evidence, not real application execution.

## Reproduce with NoteInvariant

From the repository root in an environment with NoteInvariant installed:

```sh
noteinvariant run pilots/examples/pdf-export-contract.json --json
noteinvariant run pilots/examples/unique-cleanup.json --json
noteinvariant run pilots/examples/security-update-contract.json --json
```

Each corresponding `*-regression.json` case should exit 1 because it deliberately violates the file-change allowlist.

For the following optional static and reviewed-source checks, obtain the three ZIP archives from the pinned codeload URLs below. Save them in a new disposable directory using the exact filenames. The audit reads bounded entries directly from ZIP, without extraction or execution.

- https://codeload.github.com/Benhaman9/obsidian-pdf-digital-signature/zip/65811b0899a002428113bfa529e80740eb82987d → `obsidian-pdf-digital-signature.zip`
- https://codeload.github.com/Benhaman9/unique-suite/zip/ca4bf9f163d0f82cc8c7901442a8dbd2667b11fd → `unique-suite.zip`
- https://codeload.github.com/Benhaman9/obsidian-security-patches/zip/94b96b213bcf8efbab5722aa5f12c57e40f79a60 → `obsidian-security-patches.zip`

```sh
python pilots/audit_snapshots.py /path/to/disposable-archives
python pilots/unique_cleanup_pilot.py /path/to/disposable-archives --fragment-only
# Optional: real reviewed fragments + NoteInvariant external before/after verification.
python pilots/unique_cleanup_pilot.py /path/to/disposable-archives --cli "$(command -v noteinvariant)"
```

The reviewed fragment test needs Node.js 22+ with the permission model enabled. It is a purpose-built harness; it does not grant permission to run arbitrary repository code.

## Next integration gates

- PDF: use the repository's own authorized test harness, synthetic unsigned/signed PDFs and temporary certificate store, and compare vault hashes on success/failure, with independent signature verification. No certificate or secret belongs in a report.
- Unique: extend beyond the now-proven deletion fixture to rename, migration, external-calendar sync with fake data, and isolated device-state persistence in disposable profiles.
- Security patches: run each upstream bundle only in a separately authorized environment with OS isolation, fixed time/memory budgets and no secrets, then verify expected vault and settings changes.
- A static manifest's `minAppVersion` is declaration only. The real Unique result establishes only the single tested scenario/runtime; none of these pilots certifies security or general compatibility.

See `evidence/` for actual completed checks. Do not treat the planned gates as completed.

## Completed checks

The recorded local NoteInvariant run produced exit 0 for each of the three declarative contracts and exit 1 for each of the three deliberately injected regressions. The Unique reviewed-source harness produced one expected deletion, one expected diary modification and no other file changes; external verification passed (exit 0). Deleting the unrelated same-name note afterward failed verification (exit 1).

The optional static inspector can be reproduced via:

```sh
python pilots/inspect_snapshots.py /path/to/disposable-archives --cli "$(command -v noteinvariant)"
```

In the recorded final run, all nine manifests passed static metadata inspection. The seven manually distributed security editions use valid semantic-version build metadata (`+security.N`); the inspector accepts these and reports a warning to verify distribution policy. An earlier numeric-only inspector rejected those labels: the real pilot snapshots led directly to this correction. The inspector separately calculated whether selected app versions meet the declared minimum; that is not a runtime compatibility test.
