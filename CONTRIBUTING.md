# Contributing / Contribuir

Contributions are welcome in English or Spanish. Start by checking existing issues: duplicated work is expensive. Good contributions include a minimal reproducible synthetic fixture, documentation corrections, test cases and thoughtful adapter design.

## Workflow

1. Create a branch in your fork; do not work directly on the original project's default branch.
2. Use an isolated development environment: Python 3.10+, virtual environment, then `python -m pip install .`.
3. Run `python -m unittest discover -s tests -v` and `noteinvariant demo`. Run the specific relevant example in JSON mode too. Report platform and exact Python version.
4. Include tests for success, failure and malformed input. For filesystem changes, include traversal/link/overwrite boundary regressions.
5. Keep report labels truthful: model operations, static inspection, external verification and actual app execution are distinct.
6. Submit a focused pull request with a short explanation and test commands. Keep unrelated formatting/dependency changes separate. Update docs in both languages when changing behavior.
7. Disclose if AI assistance was material; maintainers must be able to review and explain what changed. Never fabricate provenance, results or adoption.

## Review standards

- Prefer auditable, dependency-light standard library code.
- Explicitly bound path handling, resource use and the trust model. Reject ambiguous schema and unsafe inputs.
- Preserve deterministic data and output structure; tests must not need personal notes, network accounts or user credentials.
- No personal vaults in examples, screenshots or attachments. Use a synthetic reproduction.
- If adding an external runner, keep executable permissions and isolation separate, document supported environments, and distinguish unsupported from failed/skipped.
- Avoid security guarantees unsupported by tests.

All contributions are licensed under MIT; submit code only if you have the right to license it.

---

Las contribuciones en español o inglés son bienvenidas. Revisa incidencias existentes, crea una rama en tu fork, usa un entorno virtual, ejecuta las pruebas unitarias y la demostración, añade casos negativos y actualiza ambas guías. Describe qué se probó realmente. No incluyas bóvedas privadas, tokens o documentos con datos personales. El repositorio no es un canal para publicar vulnerabilidades explotables; lee [la política de seguridad](SECURITY.md). Las contribuciones se reciben bajo MIT.
