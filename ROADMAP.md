# Roadmap / Hoja de ruta

Milestones describe goals, not delivery promises. Nothing is called supported until it passes the applicable acceptance gate. See release notes for what has actually shipped.

| Phase | Scope | Acceptance gate |
| --- | --- | --- |
| 0.1 | Synthetic workspace + declarative regression contracts + snapshots/diffs + static manifest inspection | Reproducible passing and intentionally failing runs; path and link boundary regression tests; readable JSON; install from source; documentation |
| 0.2 | Versioned contract schema, improved templates, real pilot feedback | At least one independently reproducible workflow; migration support; explicit breaking changes and baseline provenance |
| 0.3 | Generalize the experimental integration adapter for an existing desktop test runner | The bundled synthetic fixture passed in two Linux application versions and one pinned Unique Suite real deletion scenario with controlled negative; extend to additional reproducible real-plugin scenarios, independent reproduction, documented isolation, and clear skipped/unsupported cases |
| 0.4 | Performance budgets and larger fixtures | Repeated measurements per environment, warm-up documented, CPU/RSS separately measured only by suitable process monitor |
| 0.5 | Cross-platform/version matrix, more plugin workflows | Tested versions explicitly recorded; no unsupported mobile or desktop claims; failures independently reproducible |
| 1.0 | Stable CLI/API and maintenance commitment | Community feedback acted upon, upgrade/migration guidance, defined compatibility policy, independent security review where possible |

### Deferred intentionally

- Executing arbitrary plugin code with host access.
- Scraping real vaults, telemetry, credential collection, public ranking of plugins.
- Claiming compatibility from metadata alone, or replacing Obsidian's own plugin review.
- A universal plugin adapter before the Obsidian workflow proves useful.

### What success means

Maintainers can run a minimal example quickly, explain the expected change set, reproduce a failing regression locally and integrate it into their CI. Real external adoption, bug reports and improvements matter more than star counts.

---

Las etapas son objetivos condicionados a evidencia: contratos de archivos, escenarios piloto, adaptador real aislado, mediciones de rendimiento y matriz de plataformas. La versión 1.0 requiere estabilidad, migraciones documentadas y feedback real. No prometemos ejecución de plugins con acceso al host, telemetría ni certificación.
