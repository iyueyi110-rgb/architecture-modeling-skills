"""Offline, non-overwriting baseline reconstruction and CAD export.

Inputs are a reviewed baseline JSON or a strict semantic mask, never an ordinary
photograph passed off as a recognized plan. Ordinary rasters provide evidence.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import sys

from PIL import Image, ImageDraw
import numpy as np

from vector_engine.geometry import build_vector_model
from vector_engine.exporters import export_artifacts
from vector_engine.scaling import apply_estimated_scale
from vector_engine.source_evidence import extract_source_hints

MAX_PIXELS = 25_000_000


def read_json(path):
    path = Path(path)
    if path.stat().st_size > 20_000_000:
        raise ValueError(f'JSON is too large: {path.name}')
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'Expected a JSON object: {path.name}')
    return value


def inspect_image(path):
    with Image.open(path) as img:
        if img.width * img.height > MAX_PIXELS:
            raise ValueError('Image exceeds 25 million pixels; prepare a smaller same-canvas source and annotations.')
        if img.getexif().get(274, 1) != 1:
            raise ValueError('Apply EXIF orientation before preparing source coordinates or masks.')
        if getattr(img, 'n_frames', 1) != 1:
            raise ValueError('Use one static plan image per run.')
        return list(img.size)


def validate_mask(path):
    size = inspect_image(path)
    with Image.open(path) as img:
        arr = np.array(img.convert('RGB'), dtype=np.int16)
    palette = ((255, 255, 255), (122, 74, 36), (0, 109, 255), (255, 212, 0))
    known = np.zeros(arr.shape[:2], dtype=bool)
    wall_count = 0
    for index, color in enumerate(palette):
        # Cast before squaring: RGB differences exceed int16 when squared.
        delta = arr.astype(np.float32) - np.array(color, dtype=np.float32)
        hits = np.sum(delta * delta, axis=2) <= 48 ** 2
        known |= hits
        if index == 1:
            wall_count = int(hits.sum())
    if wall_count < 50 or float(known.mean()) < .97:
        raise ValueError('Not a strict semantic mask: use white background, brown walls, yellow door openings and blue windows. Ordinary raster plans require reviewed baselines first.')
    return size


def merge_hints(local, supplied):
    result = deepcopy(local)
    # A reviewed hint replaces the automatically sampled hint for that opening.
    supplied_doors = supplied.get('doors', [])
    ids = {str(item.get('opening_id', item.get('id'))) for item in supplied_doors if isinstance(item, dict)}
    result['doors'] = [item for item in result.get('doors', [])
                       if str(item.get('opening_id', item.get('id'))) not in ids] + supplied_doors
    for key, value in supplied.items():
        if key != 'doors':
            result[key] = deepcopy(value)
    return result


def calibrate(floorplan, calibration):
    a, b, distance = calibration.get('start_px'), calibration.get('end_px'), calibration.get('distance_mm')
    width, height = floorplan['image_size_px']
    def valid(point):
        return (isinstance(point, list) and len(point) == 2 and
                all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in point) and
                0 <= point[0] < width and 0 <= point[1] < height)
    if not valid(a) or not valid(b) or math.dist(a, b) <= .01:
        raise ValueError('Calibration needs two distinct points within the source image.')
    if isinstance(distance, bool) or not isinstance(distance, (int, float)) or not math.isfinite(distance) or distance <= 0:
        raise ValueError('Calibration distance_mm must be finite and positive.')
    factor = distance / 1000 / math.dist(a, b)
    floorplan['scale'] = {'method': 'user_two_points', 'meters_per_px': factor,
                         'calibration': {'start_px': a, 'end_px': b, 'distance_mm': distance,
                                         'source': 'user_confirmed'}}


def overlay(source, model, destination):
    with Image.open(source) as original:
        base = original.convert('RGBA')
    shapes = Image.new('RGBA', base.size)
    draw = ImageDraw.Draw(shapes)
    factor = model['meters_per_px'] if model['units'] == 'm' else 1
    def pixel(point):
        return (point[0] / factor, base.height - point[1] / factor)
    for polygon in model['wall_polygons']:
        draw.line([pixel(p) for p in polygon['exterior']], fill=(200, 30, 80, 230), width=2)
        for ring in polygon.get('holes', []):
            draw.line([pixel(p) for p in ring], fill=(200, 30, 80, 230), width=2)
    for wall in model['wall_axes']:
        draw.line([pixel(p) for p in wall['points']], fill=(220, 20, 150, 200), width=1)
    for opening in model['openings']:
        color = (20, 140, 230, 255) if opening['type'] == 'window' else (20, 160, 70, 255)
        draw.line([pixel(opening['start']), pixel(opening['end'])], fill=color, width=3)
        if opening.get('hinge') and opening.get('leaf_tip'):
            draw.line([pixel(opening['hinge']), pixel(opening['leaf_tip'])], fill=color, width=2)
    Image.alpha_composite(base, shapes).convert('RGB').save(destination)


def run(args):
    out = Path(args.out).resolve()
    if out.exists():
        raise ValueError('Output directory already exists. Choose a new directory to preserve previous results.')
    source = Path(args.source).resolve() if args.source else None
    source_size = inspect_image(source) if source else None
    hints = read_json(args.hints) if args.hints else {}
    options = read_json(args.geometry_options) if args.geometry_options else None
    calibration = read_json(args.calibration) if args.calibration else None
    estimating = args.estimate_meters_per_pixel is not None
    if estimating and (not args.allow_estimate or not args.estimate_basis or not args.estimate_basis.strip()):
        raise ValueError('An estimate requires --allow-estimate and --estimate-basis after the user explicitly requests estimation.')
    if not estimating and (args.allow_estimate or args.estimate_basis):
        raise ValueError('Estimate flags require --estimate-meters-per-pixel.')
    if calibration and estimating:
        raise ValueError('Use measured calibration or explicit estimation, not both.')
    if estimating and (not math.isfinite(args.estimate_meters_per_pixel) or args.estimate_meters_per_pixel <= 0):
        raise ValueError('Estimated meters per pixel must be finite and positive.')
    if not math.isfinite(args.scale) or args.scale <= 0:
        raise ValueError('Print scale denominator must be finite and positive.')
    if args.mask:
        mask_size = validate_mask(args.mask)
        if source_size and mask_size != source_size:
            raise ValueError('Mask and source must share exactly the same canvas dimensions.')
        # The extractor writes only here, after input checks and exclusive creation.
        out.mkdir(parents=True, exist_ok=False)
        from vector_engine.mask_extraction import extract_geometry
        floorplan = extract_geometry(Path(args.mask), out / 'floorplan.json', None, 48)
    else:
        floorplan = read_json(args.floorplan)
    size = floorplan.get('image_size_px')
    if not isinstance(size, list) or len(size) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in size):
        raise ValueError('floorplan.image_size_px must contain positive finite width and height.')
    if size[0] * size[1] > MAX_PIXELS:
        raise ValueError('Source canvas exceeds 25 million pixels.')
    if source_size and source_size != size:
        raise ValueError('Source image and baseline JSON must use exactly the same canvas dimensions.')
    if hints.get('image_size_px') and hints['image_size_px'] != size:
        raise ValueError('Hints and floorplan must share the same canvas dimensions.')
    if options is not None:
        floorplan['geometry_options'] = options
    if calibration:
        calibrate(floorplan, calibration)
    local = extract_source_hints(source, floorplan, enable_vision=False) if source else {}
    hints = merge_hints(local, hints)
    if hints.get('furniture'):
        hints['warnings'] = [('Automatic furniture recognition is disabled; supplied reviewed furniture linework is included.'
                              if warning.startswith('Furniture semantic recognition is disabled;') else warning)
                             for warning in hints.get('warnings', [])]
    model = build_vector_model(floorplan, hints)
    model['qa']['warnings'] = list(dict.fromkeys(model['qa']['warnings'] +
                                                floorplan.get('warnings', []) + hints.get('warnings', [])))
    if not model['wall_axes']:
        raise ValueError('No usable wall baselines were produced. Inspect the source and revise the annotations.')
    if estimating:
        model = apply_estimated_scale(model, args.estimate_meters_per_pixel,
                                      basis=args.estimate_basis, user_authorized=True)
    # Mask extraction already claimed its output directory. JSON runs must
    # acquire theirs exclusively even if a competing run created it meanwhile.
    if not args.mask:
        out.mkdir(parents=True, exist_ok=False)
    def save(name, value):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    save('floorplan.json', floorplan)
    save('source_hints.json', hints)
    save('vector_model.json', model)
    report = export_artifacts(model, out, paper=args.paper, scale_denominator=args.scale, title=args.title)
    if source:
        overlay(source, model, out / 'source_overlay.png')
    import ezdxf
    document = ezdxf.readfile(report['artifacts']['dxf'])
    audit = document.audit()
    qa = {'geometry': model['qa'], 'scale': model['scale'], 'units': model['units'],
          'dxf': {'errors': len(audit.errors), 'fixes': len(audit.fixes),
                  'insunits': document.header['$INSUNITS'],
                  'baseline_count': len(document.modelspace().query('*[layer=="WALL_BASELINE"]')),
                  'native_arc_count': len(document.modelspace().query('ARC'))},
          'review_required': ['Compare source overlay and wall junctions.',
                              'Verify every door jamb and swing against the original.',
                              'Render print PDF and verify physical scale if generated.'],
          'export_report': report}
    save('qa_report.json', qa)
    if audit.errors or audit.fixes:
        raise ValueError('Exported DXF required audit repairs; inspect qa_report.json before delivery.')
    print(json.dumps({'output': str(out), 'units': model['units'], 'scale': model['scale']['status'],
                      'walls': len(model['wall_axes']), 'openings': len(model['openings']),
                      'dxf': report['artifacts']['dxf'], 'pdf_generated': report['pdf_generated'],
                      'warnings': model['qa']['warnings']}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--floorplan', help='Reviewed baseline JSON in source pixel coordinates.')
    inputs.add_argument('--mask', help='Existing strict semantic color mask PNG.')
    parser.add_argument('--source', help='Unmodified original image for local evidence and overlay.')
    parser.add_argument('--hints', help='Reviewed door/furniture/wall-class hints JSON.')
    parser.add_argument('--geometry-options', metavar='FILE', help='Path to a JSON file containing a flat object of geometry options, e.g. geometry-options.json.')
    parser.add_argument('--calibration', help='JSON with start_px, end_px and confirmed distance_mm.')
    parser.add_argument('--estimate-meters-per-pixel', type=float)
    parser.add_argument('--estimate-basis')
    parser.add_argument('--allow-estimate', action='store_true')
    parser.add_argument('--out', required=True, help='A new output directory; existing paths are never overwritten.')
    parser.add_argument('--paper', default='A3', choices=['A4', 'A3', 'A2', 'A1', 'A0'])
    parser.add_argument('--scale', type=float, default=100, help='Print scale denominator; ignored for NTS geometry.')
    parser.add_argument('--title', default='Floor plan')
    try:
        run(parser.parse_args())
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
