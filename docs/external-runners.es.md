# Integración con un ejecutor externo

La verificación externa observa cambios de archivos, no demuestra por sí misma que Obsidian o un plugin se ejecutó. Para probar la aplicación real, conserva un ejecutor independiente, verifica la versión real y documenta el aislamiento.

1. En una máquina o contenedor dedicado, no privilegiado y sin acceso a notas personales ni credenciales:

   ```sh
   noteinvariant prepare migration.json disposable-test
   ```

2. Configura tu ejecutor de confianza y autorización expresa para usar `disposable-test/vault`. Restringe red, disco y procesos por mecanismos propios del sistema operativo. NoteInvariant no sustituye ese aislamiento.
3. Una vez terminada la preparación de la aplicación, inmoviliza los archivos y captura el estado antes de la acción objetivo:

   ```sh
   noteinvariant snapshot disposable-test --output before.json
   ```

4. Ejecuta el comando del plugin mediante las APIs reales o la interfaz de tu ejecutor. Registra versión de Obsidian, versión del instalador/runtime, sistema operativo, versión del ejecutor, commit/build del plugin y aserciones.
5. Detén las escrituras antes de verificar:

   ```sh
   noteinvariant verify migration.json disposable-test --before before.json --json
   ```

6. Investiga resultados inesperados. Un conjunto correcto de cambios no prueba todos los efectos ni los pasos intermedios; las aserciones de aplicación siguen siendo necesarias.

Si el ejecutor crea una copia de la bóveda, verifica que estás midiendo el directorio desechable modificado y no el original. No uses rutas de bóvedas arbitrarias. La marca del directorio, su contrato y su estado inicial ayudan a evitar confusiones, pero no autentican un ejecutor malicioso. No excluyas todas las configuraciones de Obsidian, porque también son datos valiosos.

Consulta las alternativas y documentación oficial de cada ejecutor en la [guía inglesa](external-runners.md). El [ejemplo con Obsidian Integration Testing](../examples/real-obsidian/README.md) ya posee una prueba acotada de extremo a extremo. [La ejecución CI del 26 de diciembre de 2026](https://github.com/Benhaman9/noteinvariant/actions/runs/51977344285) superó ambas pruebas, con Obsidian 1.8.10 y 1.16.2 en Linux x64 (Ubuntu 24.04), utilizando un plugin sintético propio y el sandbox de Chromium habilitado. No garantiza compatibilidad con otros plugins, ejecutores o plataformas. Emular el diseño móvil de escritorio tampoco equivale a ejecutar la aplicación móvil real.
