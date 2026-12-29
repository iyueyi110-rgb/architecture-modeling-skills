# Standalone CLI

The helper runs locally with Python 3.10 or newer. It does not require BPS, a BPS checkout or a running server, and it does not call an image-recognition service over the network. Ordinary black-and-white plans need source-reviewed baselines and hints, or a separately prepared and checked semantic mask.

## Install and locate

Run these PowerShell examples from the directory containing this skill's [SKILL.md](../SKILL.md). In this project it is `.agents/skills/floorplan-to-vector`. Use a Python environment with the required dependencies.

This checkout contains source and a synthetic example. Use [the skill setup instructions](../README.md) to prepare a local environment. The upstream offline installer requires a separate wheel bundle.

```powershell
$skillRoot = (Get-Location).Path
$python = Join-Path $skillRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { $python = (Get-Command python).Source }
$runner = Join-Path $skillRoot 'scripts\vectorize_plan.py'
& $python --version
& $python $runner --help
```

If needed, install dependencies in a dedicated environment with `& $python -m pip install -r (Join-Path $skillRoot 'scripts\requirements.txt')` after selecting that environment's interpreter. Dependency installation may download packages. The vectorization command itself is local. Do not replace an existing project's environment to run this skill.

## Inputs and options

Choose exactly one geometry input:

- `--floorplan JSON`: source-pixel baselines and openings in [schema.md](schema.md).
- `--mask PNG`: an existing strict brown-wall, yellow-door and blue-window semantic mask. It must match the original source canvas and already separate those components. This option is not a general black-and-white plan recognizer; do not pass the ordinary source drawing as a mask.

The mask palette is white background `#FFFFFF`, brown walls `#7A4A24`, yellow door openings `#FFD400`, and blue windows `#006DFF`. Prepare those semantic fills directly; a visually similar arbitrary palette may not pass validation. Small antialiasing deviations are tolerated, but ordinary hatch linework and dark drawing pixels are not a supported mask.

Other options:

| Option | Meaning |
| --- | --- |
| `--source IMAGE` | Original drawing for dimensional consistency and the source overlay. |
| `--hints JSON` | Source-supported door leaves, furniture and optional class/gap controls. |
| `--geometry-options JSON` | Path to a JSON file, not an inline JSON string. Its flat contents become `floorplan.geometry_options`. |
| `--out NEWDIR` | A new directory for this run. Keep prior results; use a different directory for a revision. |
| `--paper A3` | Requested physical sheet size; choose it for the current task. |
| `--scale 100` | Print denominator, meaning 1:100 when the geometry has a usable metric scale. This does not calibrate pixels. |
| `--title TITLE` | Drawing title. |
| `--calibration JSON` | Path to user-confirmed two-point distance evidence. |
| `--estimate-meters-per-pixel NUMBER` | Estimated pixel-to-metre conversion; requires both estimate options below. |
| `--estimate-basis TEXT` | Specific reason for the estimate, including uncertainty where known. |
| `--allow-estimate` | Explicitly enables the estimated-scale route. Only use when the user authorized estimation. |

The geometry-options file is flat:

```json
{"normalize_wall_thickness": true}
```

Use false to preserve unclassified raw widths. Explicit wall classes still take precedence. A normalization override in hints takes priority over `floorplan.geometry_options`; avoid contradictory settings across files. See the schema for class assignments and protected gaps.

## Pixel-unit export without calibration

```powershell
$planRoot = 'C:\Work\MyFloorplan'
& $python $runner --floorplan "$planRoot\floorplan.json" --source "$planRoot\source.png" --hints "$planRoot\hints.json" --geometry-options "$planRoot\geometry-options.json" --out "$planRoot\vector-run-01" --paper A3 --scale 100 --title 'Reviewed floor plan'
```

This deliberately supplies no distance. The output remains pixel-based: the DXF is unitless pixel geometry, and the SVG is NTS. A requested denominator is not evidence of a metric scale. Do not relabel this output as a measured 1:100 drawing.

## Calibrated drawing

Prepare a calibration JSON file containing two source-image points and their known distance in millimetres. Confirm that the measured line and stated distance refer to the same feature. Its shape is:

```json
{"start_px": [60, 120], "end_px": [260, 120], "distance_mm": 4000}
```

The numbers illustrate the format only; replace them with this plan's evidence.

```powershell
& $python $runner --floorplan "$planRoot\floorplan.json" --source "$planRoot\source.png" --hints "$planRoot\hints.json" --calibration "$planRoot\calibration.json" --out "$planRoot\vector-run-02-calibrated" --paper A3 --scale 100 --title 'Calibrated floor plan'
```

An already valid source calibration in `floorplan.json` can be used without another calibration file. Do not provide incompatible calibration and estimate arguments for the same run.

## Existing semantic mask

```powershell
& $python $runner --mask "$planRoot\semantic-mask.png" --source "$planRoot\source.png" --hints "$planRoot\hints.json" --calibration "$planRoot\calibration.json" --out "$planRoot\vector-run-03-mask" --paper A3 --scale 100 --title 'Floor plan from reviewed mask'
```

Inspect the mask first: walls must be a consistent filled semantic component, doors and windows their own agreed colors, and furniture/text/background excluded from wall pixels. Compare dimensions and positions with the source, including disconnected building portions and exterior steps. Mask extraction yields initial baselines; it does not establish correct door handing or prove every component was recognized.

## Explicitly authorized estimate

Only use this route after the user permits an estimated scale. Set `$estimatedMpp` from the stated current-plan basis, not a default or a previous project. The example below expects that variable to have already been calculated and reviewed.

```powershell
& $python $runner --floorplan "$planRoot\floorplan.json" --source "$planRoot\source.png" --hints "$planRoot\hints.json" --estimate-meters-per-pixel $estimatedMpp --estimate-basis 'User-authorized estimate from the identified source feature; uncertainty recorded in the report' --allow-estimate --out "$planRoot\vector-run-04-estimated" --paper A3 --scale 100 --title 'Estimated floor plan'
```

The resulting metric geometry and print dimensions remain estimates, with `calibrated=false` and explicit estimated-scale labeling. Do not represent this route as two-point calibration or as measured construction dimensions.

## Outputs and acceptance

Each new run writes:

| File | Purpose |
| --- | --- |
| `floorplan.json` | Source-coordinate baseline/opening input used for the run. |
| `source_hints.json` | Preserved source evidence and supplied hints. |
| `vector_model.json` | Validated common geometry for all exports. |
| `qa_report.json` | Rejections, unresolved components, thickness and connection checks. |
| `plan.dxf` | Editable native CAD entities and an initially disabled `WALL_BASELINE` inspection layer. |
| `plan.svg` | Editable vector drawing. |
| `export_report.json` | Export and layout results. |
| `plan.pdf` | Produced when calibrated or explicitly authorized estimated scale permits metric printing. |
| `source_overlay.png` | Produced when the source image is supplied. |

Inspect the overlay at wall corners, stair offsets, cabinet recesses and every supported door. Reopen the DXF: check units, native entities, hidden baseline layer and door arc/leaf joins. Pixel DXF coordinates are not millimetres. When producing a PDF, apply the PDF skill's render-and-inspect workflow, then check page size and an independent length against the stated denominator. Print at 100% actual size.

The DXF stores full-size model geometry (metres for calibrated/estimated models, pixels otherwise). Dimensions are editable lines and text, not associative CAD DIMENSION entities; rerun export after changing geometry. Its paper setup is recorded, but the helper does not create a model-to-paper printing viewport. Use the verified PDF for printing, or configure the appropriate CAD viewport explicitly. Wall baselines remain editable in DXF and JSON; the clean presentation SVG contains wall faces rather than an additional baseline group.

If the plan does not fit, change the sheet or explicitly select another denominator and generate a new run; do not shrink the content silently while retaining the old scale label. If QA reports an unresolved door or missing jamb, review source geometry rather than drawing a guessed swing or stretching an unrelated wall. Keep earlier runs so changes remain reviewable.
