<p align="center"><img src="assets/wordmark.svg" alt="NoteInvariant" width="440"></p>

# Detecta los cambios inesperados antes de que lleguen a tus usuarios.

**NoteInvariant es una infraestructura de pruebas de regresión local e independiente para desarrolladores de plugins de Obsidian.** Define una bóveda sintética, declara los cambios esperados y compara los estados por hashes. La prueba falla ante archivos ausentes, modificados o creados sin esperar ese cambio.

[English](README.md) · [Formato de escenarios](docs/scenarios.es.md) · [Seguridad](SECURITY.md) · [Hoja de ruta](ROADMAP.md)

## Qué resuelve

Una prueba unitaria puede confirmar el resultado de una función. Una prueba de interfaz puede confirmar que un comando aparece correctamente. Aun así, una migración podría reescribir una nota fuera de su carpeta. NoteInvariant convierte el **conjunto esperado de cambios** en un contrato verificable.

- Bóvedas sintéticas reproducibles y operaciones declarativas acotadas.
- Comparación del estado de archivos por ruta y hash SHA-256.
- Informes humanos y JSON para integración continua (CI).
- Inspección estática de metadatos sin cargar el plugin.
- Preparación de una bóveda desechable para un ejecutor externo aislado y posterior verificación del estado.

**No es un emulador de Obsidian ni un sandbox de seguridad.** Los escenarios declarativos operan sobre archivos, no sobre la API de Obsidian. La inspección estática no prueba compatibilidad en ejecución. La verificación externa observa el estado de archivos, pero no demuestra qué programa corrió ni si quedó aislado.

**Comprueba cómo se detecta una regresión:** esta imagen viene de resultados reales de la CLI, no es una maqueta. [Reproduce la demo](docs/demo/README.md).

![Actual synthetic passing and failing regression results](assets/regression-demo.svg)

## Comienza en menos de cinco minutos

Requisitos: Python 3.10 o superior, una copia de desarrollo de este proyecto y pip.

```sh
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell (en su lugar):
# .venv\Scripts\Activate.ps1
python -m pip install .
noteinvariant demo
```

La demostración utiliza únicamente datos sintéticos. No requiere una cuenta de Obsidian, notas reales ni claves de API.

```sh
noteinvariant run ruta/al/escenario.json
noteinvariant run ruta/al/escenario.json --json
noteinvariant inspect ruta/al/plugin --app-version 1.8.10 --json
```

## Interpreta la evidencia

| Modo | Demuestra | No demuestra |
| --- | --- | --- |
| Declarativo | Cambios exactos y aserciones del modelo sobre un sistema de archivos sintético | Comportamiento real de la API o del plugin |
| Inspección estática | Metadatos de manifiesto, correspondencia de versiones y presencia de main.js | Compatibilidad real, ausencia de vulnerabilidades o criptografía correcta |
| Verificación externa | Estado de los archivos tras trabajo ejecutado externamente | Qué se ejecutó, versión de la app, efectos fuera de la bóveda o aislamiento |
| Ejecución real de Obsidian | Plugin sintético superado en 1.8.10 y 1.16.2; contrato de borrado de Unique 0.2.13 superado en 1.16.2 (Linux x64, ejecutor separado) | Otros plugins, plataformas o escenarios no ejecutados |

Usa las mismas entradas, semilla, versión y entorno al comparar rendimiento. Los informes miden tiempo transcurrido, CPU de Python y pico de asignaciones de memoria Python; no miden tiempo, CPU o RSS nativos de Obsidian. La inspección compara una versión indicada con el mínimo declarado; cumplirlo no confirma compatibilidad, y no cumplirlo se clasifica explícitamente sin constituir por sí solo un error de validación de metadatos.

## Integración y comunidad

Consulta la [guía de CI](docs/ci.es.md), la [guía del ejecutor externo](docs/external-runners.es.md), la [guía de contribución](CONTRIBUTING.md), la [política de seguridad](SECURITY.md) y la [hoja de ruta](ROADMAP.md).

Consulta también la [investigación del ecosistema](docs/research.md) y el [plan de comunidad](docs/community-plan.md).

Licencia MIT. Proyecto independiente, no afiliado ni respaldado por Obsidian. No constituye certificación oficial de compatibilidad.

Consulta los [tres pilotos autorizados](pilots/README.es.md) y el [ejemplo optativo de aplicación](examples/real-obsidian/README.md). [La ejecución CI del 26 de diciembre de 2026](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) superó ambas pruebas, con Obsidian 1.8.10 y 1.16.2 en Linux x64 (Ubuntu 24.04), utilizando un plugin sintético propio y el sandbox de Chromium habilitado. Por separado, el [piloto real de Unique Suite](https://github.com/Benhaman9/noteinvariant/actions/runs/52006021937) superó un escenario de borrado e integridad del diario con el plugin de producción 0.2.13 fijado en Obsidian 1.16.2 sobre Linux x64, incluyendo la detección de una mutación intencional del canario. Este resultado acotado no acredita otros plugins piloto, escenarios ni sistemas operativos.
