# Floorplan to Vector · 平面图矢量重建

此目录是建筑建模技能库的二维转换工具，基于 [YImingZHANG615/floorplan-to-vector](https://github.com/YImingZHANG615/floorplan-to-vector) 适配。请在本目录运行下列命令。上游独立发行版的安装器与离线依赖包另行提供，使用本仓库无需全局安装。

## 准备环境

需要 Python 3.10 或更新版本，以下为 Windows PowerShell 与 Python 3.12 示例。

```powershell
py -3.12 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

在 Codex 中用 $floorplan-to-vector 说明你的图纸、已知尺寸和交付格式。工具读取核对过的墙基线或语义蒙版，见 [SKILL.md](SKILL.md)。

## Run the included example

```powershell
.venv/Scripts/python.exe scripts/vectorize_plan.py --floorplan examples/synthetic/floorplan.json --source examples/synthetic/source.png --hints examples/synthetic/hints.json --calibration examples/synthetic/calibration.json --out outputs/example-reviewed --paper A3 --scale 100

.venv/Scripts/python.exe scripts/vectorize_plan.py --mask examples/synthetic/semantic.png --source examples/synthetic/source.png --calibration examples/synthetic/calibration.json --out outputs/example-mask --paper A3 --scale 100
```

On Linux/macOS, use `.venv/bin/python`. Each `--out` must be a new directory. The semantic-mask run is a candidate-extraction route: inspect its QA and source overlay before using the result. See [examples/README.md](examples/README.md) for the synthetic drawing and reviewed hints.

| Output | Description |
| --- | --- |
| `plan.dxf` | Native CAD polylines, lines, hatches and evidenced door arcs; editable `WALL_BASELINE` layer is initially off. |
| `plan.svg` | Clean editable vector presentation. |
| `plan.pdf` | True-scale vector PDF when measured calibration or an explicitly authorized estimate is available. |
| `floorplan.json`, `source_hints.json` | Source-coordinate baselines and evidence. |
| `vector_model.json`, `qa_report.json`, `export_report.json` | Reconstructed geometry, issues and layout records. |
| `source_overlay.png` | Geometry over the unchanged original, when `--source` is supplied. |

## How it works / 工作方式

1. Obtain a reviewed same-canvas semantic mask, or annotate wall baselines and openings from the original image.
2. Sample local continuous wall cross-sections. Nearby parallel walls and their empty gaps are not measured as one wall thickness.
3. Preserve source widths or assign source-supported width classes. Rebuild wall faces around baselines, join supported junctions and cut openings.
4. Align a supported door's hinge, leaf and arc to the same opening datum. Ambiguous door direction remains unresolved instead of generating a guessed swing.
5. Export the same model into CAD and print formats, preserving original input and earlier runs.

**This is not a universal one-click AI recognizer for arbitrary plan photographs.** The CLI accepts a strict colored semantic mask or reviewed geometry JSON. It can inspect local raster evidence, but difficult doors, furniture and unclear structures still need visual review. The CLI makes no network calls. A lower-level optional vision hook exists in the source-evidence module; it is disabled by the CLI and has no stored credentials.

普通黑白图不能直接当作语义蒙版输入。可以让 Agent 对照原图准备基线与构件提示，也可以先用独立工具生成并核对墙门窗蒙版。所有示例都是合成图，不包含真实项目图纸。

## Scale and CAD behavior

- Measured scale uses two identified image points and their confirmed physical distance. A requested print denominator alone does not establish real dimensions.
- Without calibration, geometry remains pixel-based and the SVG is NTS; no metric PDF is generated.
- An estimate requires `--estimate-meters-per-pixel`, `--estimate-basis` and `--allow-estimate`. It stays marked **estimated**, with `calibrated=false`.
- Metric DXF coordinates are in **metres** (`INSUNITS=6`); displayed dimensions are millimetres. Pixel DXF is unitless (`INSUNITS=0`).
- CAD dimensions are editable lines and text, not associative `DIMENSION` entities. Re-export after geometry changes.
- DXF paper size is recorded, but no model printing viewport is created. Use the PDF for verified printing at **100% actual size**, or configure a CAD viewport explicitly.
- Wall baselines are preserved in DXF and JSON; the clean SVG contains wall faces rather than a separate baseline layer.
- If the drawing does not fit the chosen sheet at the requested scale, choose a larger sheet or a different scale. The exporter does not silently fit-to-page.
- PDF uses an available local font, with a built-in Latin fallback. Chinese titles need an installed compatible CJK font. No Windows font files are redistributed.

Full input fields: [schema](references/schema.md). Commands and limitations: [CLI reference](references/cli.md). Optional host integration: [BPS notes](references/bps-integration.md).

## Development and verification

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m pytest tests -q
```

Tests exercise local wall-width sampling, real-gap preservation, door attachment, editable exports, scale handling and the CLI. Synthetic results are not an accuracy benchmark for every architectural drawing.

Optional upstream packaging workflow for CPython 3.12 on Windows (use a separate build checkout):

```powershell
python -m pip download --index-url https://pypi.org/simple --only-binary=:all: --dest wheelhouse -r requirements-win-py312-pins.txt
python scripts/build_release.py --metadata-only
python scripts/build_release.py --fetch-sources
```

The builder verifies wheel SHA256 hashes against official PyPI metadata and includes applicable third-party notices and source archives. Consult its `--help` for preparation requirements. Review generated files before publishing a new release.

## License and provenance

Project code, skill instructions and synthetic examples are published under the [MIT License](LICENSE). The initial geometry/export/local-evidence implementation was extracted from the author's BPS workbench and made independently runnable; BPS servers, user data and application environments are not part of this repository.

Third-party packages retain their original licenses, including bundled native libraries and fonts inside their upstream wheels. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [DEPENDENCIES.json](DEPENDENCIES.json). Their license texts and corresponding source information are preserved in the offline release. No API keys, local account configuration, real building images or proprietary font files are included.
