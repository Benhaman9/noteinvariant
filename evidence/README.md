# Local verification record — 0.1.0 candidate

Environment: Linux, Python 3.12.16, Node 24.24.0. This is a private pre-release verification snapshot, not a CI badge or application compatibility certificate.

| Evidence | Observed result |
| --- | --- |
| Python unit/integration suite | 37/37 unittest methods, including six pilot case subtests |
| Independent review | 109/109 CLI checks, including unsafe-path and mutation-negative cases; tested source SHA-256 in `local-review/source.sha256` |
| Adapter | 9/9 Node tests using fake app connections and actual installed CLI |
| Clean installation | Offline wheel build, installation into a fresh venv, CLI v0.1.0 executed outside source tree |
| Installed demo and controls | 0 exit for demo/passing scenario, 1 for deliberately failing scenario |
| Pilot projects | See `../pilots/evidence/`; six declarative controls, nine static bundles, seven vendor hash checks, two reviewed source fragments with mock APIs |
| Scaling | 100, 1,000 and 2,000 generated notes passed; measured 74, 704 and 1,398 ms in this single run. This is Python filesystem work, not plugin performance. |

The independent review's temporary absolute paths were replaced by a generic label for public-ready evidence. The functional results were not changed. All notes are synthetic.

Reproduce:

    python -m unittest discover -s tests -v
    python tools/independent_review.py . noteinvariant
    python tools/benchmark.py
    noteinvariant demo --json

Install first (see README) for the installed CLI and adapter. The optional real Obsidian workflow remains **unexecuted**: no app binary/runtime result, no cross-platform GitHub Actions result and no external security certification are claimed. The example runner requires explicit approval and a dedicated isolated CI environment.

## Español

Estas pruebas verifican la lógica y las protecciones del núcleo sobre archivos sintéticos. La ejecución real de Obsidian y la matriz remota de CI aún no se han verificado. Los tiempos corresponden al proceso Python de NoteInvariant, no a Obsidian.
