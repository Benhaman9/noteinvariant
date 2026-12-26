# Proyectos piloto: pruebas, no promesas

Se inspeccionaron tres repositorios públicos autorizados por su propietario, fijados por commit y sin modificarlos. Las bóvedas y datos de prueba son inventados. No se redistribuyen los archivos de los proyectos originales.

- **PDF Digital Signature (1.2.5, 65811b0):** inspección estática de manifiesto y paquete. El escenario sintético permite crear solo el archivo de salida, sin modificar la nota Markdown ni las exportaciones previas. El control negativo inyecta una modificación indebida. Los archivos llamados PDF son marcadores de texto: no prueban exportación, firma ni PDF válido.
- **Unique Suite (0.2.13, ca4bf9f):** inspección estática, coincidencia entre paquete raíz y release y ejecución de dos fragmentos revisados de código fuente con API de bóveda simulada. La eliminación de una nota conserva el diario, su prosa y otra nota homónima. El control negativo elimina deliberadamente la otra nota para probar el detector. No se ejecutó Obsidian.
- **Obsidian security patches (94b96b2):** siete distribuciones, siete hashes de bundles de referencia verificados contra su lock. El escenario inventado prueba que una actualización modifica exclusivamente archivos de distribución y conserva los ajustes y notas. El control negativo sobrescribe los ajustes. No es una auditoría de seguridad ni una ejecución de los plugins parchados.

Consulta [las instrucciones de reproducción](README.md), con URLs exactas, comandos y límites. Los controles negativos son regresiones **introducidas para probar el detector**, no defectos descubiertos en los proyectos.

El arnés Unique solo ejecuta los dos fragmentos revisados y fijados por SHA-256. No ejecuta imports, scripts de compilación, plugins compilados ni scripts de instalación. Node VM no es una barrera de seguridad para código desconocido.

Las pruebas sobre la aplicación Obsidian real, incluyendo la firma digital, las versiones de Obsidian admitidas y la ejecución aislada de parches, son etapas posteriores. El valor actual es la capa de invariantes y la verificación reproducible de archivos.

## Resultados ejecutados

Los tres escenarios positivos de NoteInvariant terminaron con código 0; los tres controles negativos inyectados, con código 1. Al verificar el resultado de los dos fragmentos reales de Unique, con la API simulada, pasó la comparación completa. Después se borró intencionalmente la nota homónima y esa misma verificación detectó la eliminación indebida.

Los nueve manifiestos pasaron el inspector final. Las siete distribuciones de seguridad usan metadatos SemVer válidos (`+security.N`) y el inspector las acepta, con una advertencia para comprobar la política de distribución. La primera implementación, demasiado restrictiva, los rechazaba; los pilotos reales permitieron corregirla. La evidencia se encuentra en `evidence/`.
