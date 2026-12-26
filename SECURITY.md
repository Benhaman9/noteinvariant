# Security policy / Política de seguridad

## Supported versions

The initial 0.x line is pre-1.0. Security fixes target the latest supported release; version-specific support begins with the first authorized release. Do not interpret this initial security policy as a promise of a formal security audit or response-time SLA.

## Trust model

NoteInvariant is built to work on **synthetic/test vaults** and code that you own or have explicit permission to inspect. It is not a general-purpose sandbox for arbitrary code.

- A scenario is declarative JSON, not a shell command. The initial core does not run JavaScript plugins or start Obsidian.
- The built-in operations should stay in a disposable test workspace, reject unsafe paths and links, and check configured resource limits.
- Limits apply to operations observed by NoteInvariant. They cannot limit an external process. Timing thresholds are measurements of these operations, not necessarily CPU/memory or OS-enforced kill limits.
- The workspace marker and local device/inode identity help catch accidental replacement or mixing of disposable workspaces. They are not signatures or authentication; do not edit or copy markers. Scan and mutate only quiescent workspaces: path checks cannot guarantee protection against concurrent hostile directory replacement or mount changes. Do not copy a marked workspace to another filesystem as if it were an authentic baseline.
- External execution is a separate trust boundary. Use a newly provisioned dedicated VM/container, a nonprivileged account, deny access to host/personal directories and credentials, restrict network, and enforce process/disk limits independently. Do not rely solely on a copied directory or use an actual personal vault.
- Snapshots and reports may reveal file names, sizes and hashes. Never send a report from a private vault or publish secrets. Only share synthetic reports after review.
- A static inspection does not establish that a plugin is secure, reviewed by Obsidian, cryptographically sound or compatible at runtime.

## Report a vulnerability

For security vulnerabilities, use the repository's private vulnerability reporting form (GitHub Security tab, when enabled). If unavailable, request a private channel without disclosing vulnerable details in public issues. Include:

- tool version and operating system;
- minimum synthetic reproduction and expected/actual outcome;
- whether an external process was involved;
- potential impact, without real user data or credentials.

Please do not attack systems you do not own, access personal vaults, share exploit payloads publicly before coordination, or create tests that damage external data. The maintainer will acknowledge reports when possible and coordinate a fix and disclosure. No bounty is promised.

---

La rama inicial 0.x es previa a 1.0. Las correcciones se concentrarán en la última versión soportada. La herramienta trabaja sobre datos sintéticos; no es un aislamiento de procesos ni una auditoría certificada. Las pruebas externas exigen una máquina o contenedor independiente y límites impuestos por el sistema operativo. No compartas reportes de bóvedas reales: nombres, tamaños y hashes también pueden revelar información.

Reporta vulnerabilidades mediante el canal privado de GitHub (cuando esté habilitado). Si no está disponible, solicita un canal privado sin publicar los detalles. Incluye una reproducción sintética, versión, entorno, resultado esperado y observado. No se promete plazo de respuesta ni recompensa.
