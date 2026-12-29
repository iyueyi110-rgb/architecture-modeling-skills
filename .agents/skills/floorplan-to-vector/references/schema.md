# Geometry and evidence schema

Use this reference to prepare source-coordinate JSON or review recognition results. These are geometry-engine inputs, not a raster-outline format. All numeric examples below are synthetic; choose coordinates, widths and scale from the current source.

## Coordinate frame and input files

`floorplan.json` and `hints.json` are JSON objects. Input points are `[x, y]` in the original image's pixels: x increases rightward, y increases downward. Fractional pixels are allowed. Keep the original canvas, crop offset and image resolution; never silently rescale one input to match another.

- `floorplan.image_size_px: [width, height]` is required and must contain finite positive dimensions.
- `hints.image_size_px` is optional but, when supplied, must match exactly.
- Input values must be finite JSON numbers. `NaN` and infinity are invalid geometry.
- A source image passed to the CLI must use this same canvas. A semantic mask must also have the source's dimensions and alignment.

The engine entry point is `build_vector_model(floorplan, hints=None, *, snap_tolerance_px=None)`. It returns a new model without mutating either input. A direct Python caller may set the snap tolerance; the accepted range is zero through 2% of the shorter image side. This keyword is not a field in the CLI's geometry-options file.

## Wall baselines

`floorplan.walls` is an array of records:

| Field | Meaning |
| --- | --- |
| `id` | Stable string ID; use unique values so openings can refer to their host. |
| `start_px`, `end_px` | Two endpoints of a straight wall centreline. |
| `polyline_px` | Optional ordered point array for a bent or curved centreline; takes precedence over start/end. Preserve supported non-orthogonal geometry. |
| `thickness_px` | Positive source width, measured across the wall. Required unless an explicit class supplies a valid width. |
| `wall_class` | Optional key into `wall_classes`; no exterior/interior class is inferred from its position. |

Do not trace every hatch stroke, cabinet front or both faces of one solid wall as independent wall axes. A baseline can extend across a known doorway or window: the opening is subtracted after the wall is built. The engine expects an opening's assigned baseline to span its width; a short jamb return is not a suitable host for a full doorway.

### Explicit classes and conservative thickness families

`floorplan.wall_classes` maps class IDs to records with `thickness_px`, optional `evidence`, and optional `estimated` (defaults to true). `hints.wall_classes` may replace individual class records. The standard width overrides each assigned segment's source width while preserving the latter in the output.

```json
{
  "wall_classes": {
    "sampled_partition": {
      "thickness_px": 7.5,
      "evidence": "Repeated wall-face measurements in this source image",
      "estimated": true
    }
  },
  "walls": [
    {"id": "wa", "start_px": [60, 120], "end_px": [420, 120], "thickness_px": 7.4, "wall_class": "sampled_partition"},
    {"id": "wb", "start_px": [420, 120], "end_px": [420, 360], "thickness_px": 7.7, "wall_class": "sampled_partition"}
  ]
}
```

This fragment needs `image_size_px` in the complete floorplan. Class `estimated` describes confidence in that width; it does **not** establish a metric scale.

`hints.wall_assignments` maps wall IDs to class IDs and overrides individual `wall_class` fields. It belongs in hints, not at the top level of the floorplan. A declared but unknown class produces a warning and retains the segment's source width. An invalid class width raises an error.

Without an explicit class, the default engine groups nearby sampled widths into non-semantic thickness families. Each family's complete range is at most `max(1 px, 0.1 × family median)`; its representative width is the median. This bounds the whole group rather than chaining progressively different widths together. Distinct widths remain distinct. The operation changes widths, not centreline locations, and does not label families as structural categories.

To preserve all unclassified source widths, set `normalize_wall_thickness` to false. Precedence, highest first:

1. `hints.normalize_wall_thickness`
2. `hints.geometry_options.normalize_wall_thickness`
3. `floorplan.geometry_options.normalize_wall_thickness`
4. Default true

The value must be a JSON boolean. Explicit class widths still apply when automatic normalization is disabled.

## Openings and source-supported door geometry

`floorplan.doors` and `floorplan.windows` contain opening records:

| Field | Meaning |
| --- | --- |
| `id` | Unique opening ID. |
| `wall_id` | Host wall ID; strongly recommended. Otherwise a nearby wall is sought conservatively. |
| `center_px` | Opening centre in the source image, projected onto the host baseline. |
| `width_px` | Actual interval along the wall, not the swing-arc or window-frame bounding-box size. |
| `bbox_px` | Optional `[xmin, ymin, xmax, ymax]`; can supply a missing centre and a projected width. Prefer a reviewed width when the box includes symbols. |
| `confidence`, `evidence` | Optional source confidence and evidence metadata. |

An opening needs a valid centre or box, a usable width, and a supporting wall. If the source gives a straight opening interval, convert it to midpoint plus endpoint distance; raw `start_px`/`end_px` on an opening are not consumed by this engine. Openings far from their host, wider than their host, or crossing a wall corner/curve are rejected with QA warnings. A door opening alone does not supply a swing direction.

Door hints belong in `hints.doors`:

```json
{
  "image_size_px": [640, 480],
  "doors": [
    {
      "opening_id": "da",
      "door_type": "single",
      "hinge_px": [180, 120],
      "closed_tip_px": [220, 120],
      "leaf_tip_px": [180, 80],
      "confidence": 0.95,
      "evidence": "Visible source hinge, door leaf and quarter-circle swing"
    }
  ]
}
```

Use this hint with opening `da` at `[200,120]`, width 40, hosted by `wa` in the example above. Do not substitute these illustrative coordinates for source measurements.

- `opening_id` explicitly matches a floorplan opening. If absent, `id` can match its ID; an optional `center_px` permits a bounded proximity match. Explicit IDs avoid ambiguity.
- `door_type` accepts `single`, `double`, `sliding`, or `unknown`.
- `hinge_px` and `leaf_tip_px` describe the visible source leaf. `closed_tip_px` is optional; if provided, it must be a valid point consistent with the closed position. Omit an unknown closed tip rather than providing null with an otherwise asserted supported leaf.
- A supported leaf requires confidence of at least 0.75, nonempty evidence, and plausible geometry. Confidence alone does not establish a door.
- For a single door, the output hinge becomes one opening endpoint and `closed_tip` the other. The observed leaf direction is preserved; bounded tracing offsets are reconciled so leaf length, swing radius and opening width agree. Both jambs must meet reconstructed walls. Larger inconsistencies or missing wall ends remain unresolved; the engine does not invent a tiny return to hide them.
- A double door can retain the one evidenced leaf at half the total opening width. The other leaf and a complete double-door swing are not inferred. Sliding doors retain supported leaf linework without an invented swing arc.
- Render from the final model's `hinge`, `closed_tip` and `leaf_tip`, never from the original hint after a wall or opening adjustment.

## Protected gaps and cabinet fronts

Explicit `protected_gaps` may appear in either floorplan or hints; both lists are used:

```json
{
  "protected_gaps": [
    {
      "start_px": [300, 240],
      "end_px": [300, 270],
      "evidence": "Visible open cupboard front; only its top and side are hatched walls"
    }
  ]
}
```

Each gap requires two distinct finite endpoints and nonempty evidence. It prevents endpoint repair from crossing the gap or shortening a protected jamb into a nearby junction. Door/window records with valid `center_px`, `width_px` and a nearby host also receive automatic boundary protection. A protected gap is **not** a wall-cut command: omit the absent wall segment in the baseline data, or represent an actual door/window through the opening arrays. Do not close a source-verified cabinet mouth merely to obtain fewer polygon components.

## Furniture and fixtures

Use `hints.furniture` for simplified, source-supported linework:

```json
{
  "furniture": [
    {
      "id": "f1",
      "label": "Table outline",
      "polylines_px": [[[290, 250], [330, 250], [330, 275], [290, 275], [290, 250]]],
      "confidence": 0.9,
      "evidence": "Four visible sides of the source table"
    }
  ]
}
```

Each polyline needs at least two distinct valid points. Reversed duplicate lines are removed. No rectangle, fixture detail or missing furniture side is generated automatically. Exclude people, annotation marks, trees and hatch strokes unless the requested deliverable explicitly needs those separate categories.

## Scale semantics

Calibration must come from the current source or a user-confirmed dimension. A status label, conventional door width, desired building width or a previous drawing's scale is insufficient.

For two-point calibration, the CLI's separate calibration file has `start_px`, `end_px`, and positive `distance_mm`. The corresponding engine scale record is:

```json
{
  "scale": {
    "method": "user_two_points",
    "meters_per_px": 0.02,
    "px_per_meter": 50,
    "calibration": {
      "start_px": [60, 120],
      "end_px": [260, 120],
      "distance_mm": 4000,
      "source": "user_confirmed"
    }
  }
}
```

Here `meters_per_px = distance_mm / 1000 / pixel_distance`. The engine checks this evidence and consistency. A known, documented numerical scale can instead use `method: "explicit_meters_per_px"` with `meters_per_px`, or `method: "px_per_meter"` with its reciprocal. Do not choose those methods for an estimate. Two-color-marker metadata requires positive `distance_mm` and `distance_px` consistent with the proposed factor. Conflicting reciprocal factors invalidate calibration.

Core-engine output has `scale.status: "calibrated"`, `units: "m"` and a non-null `meters_per_px` only for accepted calibration. Otherwise it stays in pixels with status `uncalibrated` or `assumed` and null `meters_per_px`; fallback target-width scales do not become measured dimensions.

The standalone CLI has a separate explicitly authorized estimate route described in [cli.md](cli.md). An estimated metric export must remain marked estimated with `calibrated=false`; it must not rewrite the source into a trusted calibration method. The estimate basis and uncertainty belong in the report and the drawing's scale qualification.

## Output model and review fields

The model uses `schema_version: "floorplan-vector-v1"`. Geometry coordinates are reflected into a bottom-left origin:

`X = source_x × factor`, `Y = (image_height − source_y) × factor`

The factor is accepted metres per pixel, or 1 for uncalibrated pixel geometry. Use `image_height`, not `image_height - 1`. All geometry coordinates and lengths share these output units. Metadata whose names end in `_px` stays in original source pixels.

| Output | Review use |
| --- | --- |
| `wall_axes[]` | Editable `id`, `points`, `thickness`, `wall_class`, `source_thickness_px`, `standard_thickness_px`, `thickness_family`. Preserve these separately from filled wall faces. |
| `wall_classes` | Standard `thickness` in output units, original `thickness_px`, evidence and estimated flag. |
| `wall_polygons[]` | Unioned wall faces: `exterior` ring and `holes` rings, after opening cuts. |
| `openings[]` | Final `start`, `end`, `width`, `thickness`, `wall_id`, door geometry, confidence and evidence. |
| `swing_status` | `source_supported` or `unresolved`; unresolved door points are null. |
| `jamb_status`, `jamb_distances` | Whether both opening ends meet wall geometry; distances use output units. A clear cut does not alone prove jamb connection. |
| `source_geometry_px` | Retained source door points, before bounded alignment. |
| `alignment` | `hinge_shift_px`, `leaf_length_adjustment_px`, `max_adjustment_px`; inspect nonzero adjustments against the source. |
| `furniture[]` | Validated source polylines in output units. |
| `wall_bounds` | Wall-only extent `[minx,miny,maxx,maxy]` for overall wall dimensions. |
| `bounds` | Full drawing extent including furniture and supported door leaves, for sheet layout. |
| `qa` | Warnings, rejected/duplicate counts, normalization families, `normalized_wall_thicknesses`, `aligned_door_geometries`, `jamb_connection_failures`, `protected_gap_count`, snap/node counts. |

Review QA together with source overlays and native CAD entities. Multiple wall components are expected after doors and windows are cut; connectivity counts alone are not a reason to fill openings.
