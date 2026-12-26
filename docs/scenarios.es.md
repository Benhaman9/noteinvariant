# Contratos de escenarios (esquema 1)

Los escenarios son documentos JSON que describen material sintético y el conjunto exacto de cambios que una prueba puede producir. Usa rutas relativas portables con separador `/` y no copies datos de bóvedas reales.

Guarda este ejemplo como `migration.json`:

```json
{
  "schemaVersion": 1,
  "name": "Migrar una nota y actualizar el índice",
  "seed": 42,
  "fixtures": [
    {"path": "old.md", "content": "# Título antiguo\n"},
    {"path": "index.md", "content": "[[old]]\n"},
    {"path": "untouched.md", "content": "Debe quedar intacto.\n"}
  ],
  "steps": [
    {"op": "rename", "path": "old.md", "to": "new.md"},
    {"op": "write", "path": "index.md", "content": "[[new]]\n"}
  ],
  "assertions": [
    {"op": "assert_text", "path": "new.md", "content": "# Título antiguo\n"}
  ],
  "expectedChanges": {
    "added": ["new.md"],
    "modified": ["index.md"],
    "deleted": ["old.md"]
  },
  "limits": {"maxFiles": 10, "maxBytes": 16384}
}
```

Ejecuta `noteinvariant run migration.json` (añade `--json` para CI). Renombrar equivale a eliminar la ruta anterior y añadir la nueva en el cambio neto por rutas. Si un archivo vuelve al contenido original, el cambio intermedio no se refleja en el estado final.

### Rutas portables y renombres que solo cambian mayúsculas

Cada ruta esperada debe ser única dentro y entre las listas de añadidos, modificados y eliminados, incluso al comparar con el plegado Unicode de mayúsculas y minúsculas. Por ejemplo, no se admite añadir `Old.md` y eliminar `old.md` en un contrato: los sistemas de archivos difieren en sensibilidad a mayúsculas, por lo que ese renombre no es portable. Usa un nombre realmente distinto. Al comparar dos manifiestos válidos e independientes, `compare` informa la ortografía exacta como una adición y eliminación observadas, no como un renombre portable.

| Campo | Significado |
| --- | --- |
| `schemaVersion` | Entero obligatorio 1; otras versiones se rechazan. |
| `name` | Título legible. |
| `seed` | Semilla opcional; por defecto 1. |
| `generatedNotes` | Cantidad opcional de notas Markdown sintéticas enlazadas. |
| `fixtures` | Archivos adicionales con `path` y `content` de texto. |
| `steps` | Operaciones declarativas ordenadas; ningún script arbitrario. |
| `assertions` | Aserciones finales opcionales: texto exacto UTF-8, existencia o ausencia; se evalúan también en verificación externa. |
| `allowedRuntimeChanges` | Lista opcional de rutas exactas `.obsidian/workspace.json` o `.obsidian/workspace-mobile.json`; los cambios permitidos siguen registrados. |
| `expectedChanges` | Objeto obligatorio con listas `added`, `modified`, `deleted`. |
| `limits` | Límites opcionales. |

Operaciones: `create` crea un archivo nuevo; `write` reemplaza contenido; `append` añade texto; `rename` renombra (`to` indica destino); `delete` elimina; `assert_text` comprueba texto; `assert_exists` comprueba existencia y `assert_missing` ausencia. Cada una necesita `op` y `path`; las que manejan texto necesitan `content`.

Límites por defecto: 2.000 archivos, 32 MiB de contenido, 3.000 ms por paso y 60.000 ms totales (`maxFiles`, `maxBytes`, `maxStepMs`, `maxElapsedMs`). Topes absolutos: 20.000 archivos, 128 MiB, 10.000 pasos y aserciones combinados. No rigen procesos externos. El tiempo medido depende de la máquina.

```sh
noteinvariant compare before.json after.json --json
```

Los directorios vacíos y tiempos de modificación no se comparan. Códigos de salida: 0 aprobado/comparación sin cambios, 1 aserciones fallidas o comparación con cambios, 2 entrada o uso inválido o inseguro. Con un comando sintácticamente válido y `--json`, los informes y errores de entrada se emiten como JSON en stdout; `snapshot` también usa JSON por defecto. Si faltan argumentos o la sintaxis no es válida (por ejemplo `run --json` sin archivo de configuración), el analizador rechaza el comando antes del informe: código 2, mensaje de uso/error en stderr y stdout vacío. `--help` y `--version` son legibles para humanos. En automatización, comprueba el código de salida y analiza stdout solo si contiene un informe. Las instantáneas no son copias de seguridad, no demuestran quién cambió un archivo y no constituyen historial completo. Consulta la [seguridad](../SECURITY.md).


Editor schema / Esquema para editores: [contract.schema.json](contract.schema.json). La validación del CLI incluye restricciones adicionales de rutas, colisiones y límites. CLI validation includes additional path, collision and resource checks.

For CLI file arguments outside the current directory, use an absolute path rather than parent components (`..`), which are refused. Para argumentos fuera de la carpeta actual, usa una ruta absoluta.
