# Integración continua

La herramienta necesita Python 3.10 o superior; la instalación utiliza herramientas de empaquetado de Python. Desde una copia confiable y revisada, instala `python -m pip install .`.

Para añadirla a tu proyecto, coloca una copia fijada a un commit revisado en `tools/noteinvariant`, crea tu escenario sintético `tests/vault/migration.json` y utiliza la [receta de GitHub Actions](ci.md). La receta necesita una copia existente; no presupone que haya sido publicado un paquete. El comando de prueba es:

```sh
noteinvariant run tests/vault/migration.json --json > vault-report.json
```

Un resultado no aprobado debe fallar la tarea; el JSON sintético puede conservarse como artefacto incluso si falla. No subas una bóveda personal ni carpetas con secretos. Conviene fijar las acciones a los commits completos que hayas revisado, con permisos de lectura y sin credenciales persistentes. No uses eventos privilegiados para ejecutar código de contribuciones no confiables.

Esta receta prueba operaciones declarativas, no ejecuta el plugin. Para probar la app real, sigue la [guía de integración externa](external-runners.es.md) y su aislamiento independiente.

Para reproducir un fallo: utiliza el mismo commit, versión de Python y escenario sintético. Compara los cambios por ruta y hash. Los tiempos dependen del equipo y carga.
