# Actual synthetic regression demo

These two synthetic scenarios exercise the same migration. The second intentionally introduces a collateral overwrite to prove that the checker flags a regression. No Obsidian application or actual plugin was executed. All file names and contents here are invented test material.

Reproduce from the repository root after installation:

```sh
noteinvariant run docs/demo/passing.json --json > passing-result.json
noteinvariant run docs/demo/failing.json --json > failing-result.json
# First command should exit 0, second should exit 1.
python tools/render_demo.py passing-result.json failing-result.json demo.svg
```

The SVG in [assets/regression-demo.svg](../../assets/regression-demo.svg) was generated from the included exact `passing-result.json` and `failing-result.json`, not a mock screenshot. Expect timing and CPU metrics to vary at each rerun. The abbreviated SHA-256 in each card identifies the exact recorded JSON; the source reports contain the full details. All timings measure Python filesystem operations rather than Obsidian's runtime.

**Español:** los dos casos sintéticos comparten una migración; el segundo añade una sobreescritura accidental deliberada para comprobar que se detecta. Los resultados JSON incluidos produjeron el SVG. No se ejecutó Obsidian ni un plugin real. Espera códigos de salida 0 y 1, respectivamente. Los tiempos pueden variar según el entorno.
