"""Conservative raster-coordinate topology repair and source-grounded mesh export.

The module never infers a door handing, a furniture outline, or a real-world
scale from a typical building size.  Coordinates in the public vector model
use an image-bottom-left origin (x right, y up), in calibrated metres or pixels.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from shapely import set_precision
from shapely.errors import GEOSException
from shapely.geometry import GeometryCollection, LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, polygonize, substring, triangulate, unary_union
from shapely.strtree import STRtree

try:
    from shapely import constrained_delaunay_triangles
except ImportError:  # Shapely 2.0; the checked fallback below is also supported.
    constrained_delaunay_triangles = None


_MAX_WALLS = 10000
_MAX_POINTS = 150000
_EPS = 1e-8
_TRUSTED_SCALE_METHODS = {
    "two_color_markers", "user_confirmed", "explicit_meters_per_px",
    "meters_per_px", "manual_meters_per_px", "explicit_px_per_meter",
    "px_per_meter", "dimension_calibration", "known_distance", "user_calibrated", "user_two_points",
}


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _point(value: Any, size: tuple[float, float] | None = None) -> tuple[float, float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    x, y = _number(value[0]), _number(value[1])
    if x is None or y is None:
        return None
    if size:
        margin = max(2.0, min(size) * 0.01)
        if not (-margin <= x <= size[0] + margin and -margin <= y <= size[1] + margin):
            return None
    return (x, y)


def _coords(value: Any, size: tuple[float, float]) -> list[tuple[float, float]] | None:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    result = []
    for raw in value:
        point = _point(raw, size)
        if point is None:
            return None
        if not result or math.dist(point, result[-1]) > _EPS:
            result.append(point)
    return result if len(result) >= 2 else None


def _polygons(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _polygons(part)


def _intersection_points(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == "Point":
        yield tuple(geometry.coords[0])
    elif geometry.geom_type in ("LineString", "LinearRing"):
        yield tuple(geometry.coords[0])
        yield tuple(geometry.coords[-1])
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _intersection_points(part)


def _all_line_coords(geometry):
    if geometry.geom_type in ("LineString", "LinearRing"):
        yield from geometry.coords
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _all_line_coords(part)


def _scale_metadata(floorplan: dict, warnings: list[str]) -> tuple[dict, float | None]:
    raw = floorplan.get("scale") or {}
    if not isinstance(raw, dict):
        raw = {}
    scale = _json_safe(raw)
    factor = _number(raw.get("meters_per_px"))
    inverse = _number(raw.get("px_per_meter"))
    if factor is None and inverse is not None and inverse > 0:
        factor = 1.0 / inverse
    method = str(raw.get("method") or "").lower().strip()
    calibration = raw.get("calibration") or {}
    assumed = any(word in method for word in ("target_width", "fallback", "default", "assumed"))
    explicitly_trusted = method in _TRUSTED_SCALE_METHODS or raw.get("user_confirmed") is True
    if method == "two_color_markers":
        evidence = calibration if isinstance(calibration, dict) and calibration else raw
        distance_mm = _number(evidence.get("distance_mm"))
        distance_px = _number(evidence.get("distance_px"))
        explicitly_trusted = bool(distance_mm and distance_mm > 0 and distance_px and distance_px > 0 and
                                  factor and math.isclose(factor, distance_mm / 1000 / distance_px, rel_tol=0.01))
        if not explicitly_trusted:
            warnings.append("Colour-marker calibration is missing consistent source distance evidence.")
    if method == "user_two_points":
        a = _point(calibration.get("start_px")) if isinstance(calibration, dict) else None
        b = _point(calibration.get("end_px")) if isinstance(calibration, dict) else None
        distance_mm = _number(calibration.get("distance_mm")) if isinstance(calibration, dict) else None
        explicitly_trusted = bool(a and b and distance_mm and distance_mm > 0 and
                                  math.dist(a, b) > _EPS and calibration.get("source") == "user_confirmed" and
                                  factor and math.isclose(factor, distance_mm / 1000 / math.dist(a, b), rel_tol=0.01))
        if not explicitly_trusted:
            warnings.append("Two-point calibration is missing consistent user-confirmed distance evidence.")
    # A status alone is not evidence: legacy files labeled assumed scales as calibrated.
    if factor is not None and factor > 0 and factor < 100 and explicitly_trusted and not assumed:
        if inverse is not None and inverse > 0 and not math.isclose(factor * inverse, 1.0, rel_tol=0.01):
            warnings.append("Scale metadata contains inconsistent metres/pixel and pixels/metre values; dimensions remain uncalibrated.")
        else:
            scale.update(status="calibrated", meters_per_px=factor, px_per_meter=1.0 / factor)
            return scale, factor
    scale["status"] = "assumed" if assumed else "uncalibrated"
    warnings.append("Scale is not source-calibrated; geometry remains in pixels and real dimensions/print scale require calibration.")
    return scale, None


def _extended(points: list[tuple[float, float]], tolerance: float) -> LineString:
    result = list(points)
    for index, neighbour in ((0, 1), (-1, -2)):
        p, q = result[index], points[neighbour]
        length = math.dist(p, q)
        if length > _EPS:
            result[index] = (p[0] + (p[0] - q[0]) * tolerance / length,
                             p[1] + (p[1] - q[1]) * tolerance / length)
    return LineString(result)


def _snap_walls(walls: list[dict], tolerance: float, protected_gaps=None) -> int:
    """Extend terminal directions to nearby T/L junctions without axis rotation."""
    if tolerance <= 0 or len(walls) < 2:
        return 0
    original = [LineString(w["points"]) for w in walls]
    tree = STRtree(original)
    originals = [list(w["points"]) for w in walls]
    gap_tree = STRtree(protected_gaps) if protected_gaps else None
    def crosses_gap(a, b):
        if gap_tree is None or math.dist(a, b) <= _EPS:
            return False
        movement = LineString([a, b])
        return any(movement.intersects(protected_gaps[int(index)]) for index in gap_tree.query(movement))
    moved = set()
    for i, wall in enumerate(walls):
        source_tolerance = min(tolerance, wall["thickness"])
        for endpoint, neighbour in ((0, 1), (-1, -2)):
            points = wall["points"]
            p, q = points[endpoint], points[neighbour]
            source = LineString([q, p])
            extended_source = _extended([q, p], source_tolerance)
            options = []
            for candidate in tree.query(Point(p).buffer(tolerance * 2.01)):
                j = int(candidate)
                if j == i:
                    continue
                target = walls[j]["points"]
                target_tolerance = min(tolerance, walls[j]["thickness"])
                target_line = LineString(target)
                intersection = extended_source.intersection(_extended(target, target_tolerance))
                for joint in _intersection_points(intersection):
                    distance = math.dist(p, joint)
                    if distance > source_tolerance + _EPS:
                        continue
                    if math.dist(originals[i][endpoint], joint) > source_tolerance + _EPS:
                        continue
                    # Do not shorten a terminal run into its previous vertex.
                    if math.dist(q, joint) < max(0.25, wall["thickness"] * 0.25):
                        continue
                    target_move = None
                    if target_line.distance(Point(joint)) > _EPS:
                        k = min((0, -1), key=lambda k: math.dist(target[k], joint))
                        if math.dist(target[k], joint) > target_tolerance + _EPS:
                            continue
                        if math.dist(originals[j][k], joint) > target_tolerance + _EPS:
                            continue
                        if math.dist(target[1 if k == 0 else -2], joint) < max(0.25, walls[j]["thickness"] * 0.25):
                            continue
                        target_move = k
                    move_cost = distance + (math.dist(target[target_move], joint) if target_move is not None else 0)
                    # A doorway boundary is a deliberate terminal point. Both
                    # extension across it and shortening it into a nearby node
                    # can disconnect the evidenced jamb/door geometry.
                    if crosses_gap(p, joint) or (target_move is not None and crosses_gap(target[target_move], joint)):
                        continue
                    if target_move is not None:
                        other = target[1 if target_move == 0 else -2]
                        u = (p[0] - q[0], p[1] - q[1])
                        v = (target[target_move][0] - other[0], target[target_move][1] - other[1])
                        denominator = math.hypot(*u) * math.hypot(*v)
                        collinear = denominator > _EPS and abs(u[0] * v[0] + u[1] * v[1]) / denominator > 0.98
                        # For an end-to-end gap, count both movements together:
                        # two 12 px extensions must not bridge a 24 px opening.
                        if collinear and move_cost > min(source_tolerance, target_tolerance) + _EPS:
                            continue
                    options.append((move_cost, j, joint, target_move))
            if not options:
                continue
            _, j, joint, target_move = min(options, key=lambda item: (item[0], item[1]))
            if math.dist(p, joint) > _EPS:
                points[endpoint] = joint
                moved.add((i, endpoint))
            if target_move is not None and math.dist(walls[j]["points"][target_move], joint) > _EPS:
                walls[j]["points"][target_move] = joint
                moved.add((j, target_move))
    return len(moved)


def _node_axes(walls: list[dict]) -> int:
    if not walls:
        return 0
    lines = [LineString(wall["points"]) for wall in walls]
    tree = STRtree(lines)
    splits = [set() for _ in lines]
    for i, line in enumerate(lines):
        for raw_j in tree.query(line):
            j = int(raw_j)
            if j <= i:
                continue
            for point in _intersection_points(line.intersection(lines[j])):
                splits[i].add(line.project(Point(point)))
                splits[j].add(lines[j].project(Point(point)))
    added = 0
    for wall, line, positions in zip(walls, lines, splits):
        original_positions = [line.project(Point(p)) for p in wall["points"]]
        distances = sorted(set(original_positions) | positions)
        unique_distances = []
        for distance in distances:
            if not unique_distances or distance - unique_distances[-1] > _EPS:
                unique_distances.append(distance)
        new_points = [tuple(line.interpolate(distance).coords[0]) for distance in unique_distances]
        added += max(0, len(new_points) - len(wall["points"]))
        wall["points"] = new_points
    return added


def _line_key(points) -> tuple:
    forward = tuple((round(x, 7), round(y, 7)) for x, y in points)
    reverse = tuple(reversed(forward))
    return min(forward, reverse)


def _confidence(value: Any) -> float:
    number = _number(value)
    return max(0.0, min(1.0, number)) if number is not None else 0.0


def _wall_class_settings(floorplan, hints, size):
    classes = {}
    for source in (floorplan.get("wall_classes", {}), hints.get("wall_classes", {})):
        if not isinstance(source, dict):
            raise ValueError("wall_classes must map class names to thickness_px records")
        for name, record in source.items():
            thickness = _number(record.get("thickness_px")) if isinstance(record, dict) else None
            if thickness is None or not 0 < thickness <= min(size) * 0.2:
                raise ValueError(f"Wall class {name}: thickness_px must be finite, positive and within image bounds")
            classes[str(name)] = {"thickness_px": thickness, "evidence": _json_safe(record.get("evidence")),
                                  "estimated": record.get("estimated", True) is not False}
    assignments = hints.get("wall_assignments", {})
    if not isinstance(assignments, dict):
        raise ValueError("hints.wall_assignments must map wall IDs to class names")
    options = {}
    for source in (floorplan.get("geometry_options", {}), hints.get("geometry_options", {})):
        if not isinstance(source, dict):
            raise ValueError("geometry_options must be a JSON object")
        options.update(source)
    normalize = hints.get("normalize_wall_thickness", options.get("normalize_wall_thickness", True))
    if not isinstance(normalize, bool):
        raise ValueError("normalize_wall_thickness must be true or false")
    return classes, assignments, normalize


def _normalize_thickness_families(walls):
    """Complete-span clustering of sampling noise, never a semantic wall guess."""
    candidates = sorted((wall for wall in walls if wall.get("wall_class") is None),
                        key=lambda wall: wall["thickness"])
    groups = []
    for wall in candidates:
        if groups:
            group = groups[-1]
            length = len(group) + 1
            def value_at(index):
                return group[index]["thickness"] if index < len(group) else wall["thickness"]
            center = (value_at((length - 1) // 2) + value_at(length // 2)) / 2
            if wall["thickness"] - group[0]["thickness"] <= max(1.0, center * 0.1) + _EPS:
                groups[-1].append(wall)
                continue
        groups.append([wall])
    families = []
    changed = 0
    for index, group in enumerate(groups, 1):
        values = [wall["thickness"] for wall in group]
        thickness = median(values)
        family = f"thickness_family_{index}"
        for wall in group:
            changed += int(abs(wall["thickness"] - thickness) > _EPS)
            wall.update(thickness=thickness, thickness_family=family)
        families.append({"id": family, "thickness_px": thickness, "source_min_px": min(values),
                         "source_max_px": max(values), "wall_count": len(group)})
    return families, changed


def _protected_gap_regions(floorplan, hints, walls, size, warnings):
    """Protect declared open fronts and source door/window boundaries from snap."""
    regions = []
    for source in (floorplan.get("protected_gaps", []), hints.get("protected_gaps", [])):
        if not isinstance(source, list) or len(source) > _MAX_WALLS:
            raise ValueError("protected_gaps must be a bounded list")
        for record in source:
            a = _point(record.get("start_px"), size) if isinstance(record, dict) else None
            b = _point(record.get("end_px"), size) if isinstance(record, dict) else None
            if not a or not b or math.dist(a, b) <= _EPS or not record.get("evidence"):
                warnings.append("A protected gap lacks finite endpoints or source evidence; ignored.")
                continue
            regions.append(LineString([a, b]).buffer(0.25, cap_style=3))
    lines = [LineString(wall["points"]) for wall in walls]
    tree = STRtree(lines) if lines else None
    by_id = {wall["id"]: index for index, wall in enumerate(walls)}
    for collection in ("doors", "windows"):
        records = floorplan.get(collection) or []
        if not isinstance(records, list) or len(records) > _MAX_WALLS:
            raise ValueError(f"{collection} must be a bounded list")
        for record in records:
            if not isinstance(record, dict) or tree is None:
                continue
            center = _point(record.get("center_px"), size)
            width = _number(record.get("width_px"))
            if center is None or width is None or width <= 0.25:
                continue
            point = Point(center)
            index = by_id.get(str(record.get("wall_id")))
            if index is None:
                index = int(tree.nearest(point))
            wall, line = walls[index], lines[index]
            if line.distance(point) > wall["thickness"] * 1.5 or width > line.length:
                continue
            distance = line.project(point)
            lo, hi = max(0, distance - width / 2), min(line.length, distance + width / 2)
            segment = substring(line, lo, hi)
            if segment.geom_type == "LineString":
                regions.append(segment.buffer(0.25, cap_style=3))
    return regions


def _index_door_hints(hints, size):
    by_id = {}
    points, indices = [], []
    for index, hint in enumerate(hints):
        if not isinstance(hint, dict):
            continue
        explicit = hint.get("opening_id")
        identifier = explicit if explicit is not None else hint.get("id")
        if identifier is not None:
            by_id.setdefault(str(identifier), []).append(index)
        if explicit is None:
            center = _point(hint.get("center_px"), size)
            if center:
                points.append(Point(center))
                indices.append(index)
    return (hints, by_id, STRtree(points) if points else None, indices, points)


def _hint_for_opening(hint_index, opening: dict, center, width: float, used: set):
    hints, by_id, tree, indices, points = hint_index
    matches = []
    for index in by_id.get(opening["id"], []):
        if index not in used:
            matches.append((0.0, -_confidence(hints[index].get("confidence")), index, hints[index]))
    if tree is not None:
        radius = max(3.0, width * 0.35)
        center_point = Point(center)
        for candidate in tree.query(center_point.buffer(radius)):
            index = indices[int(candidate)]
            if index in used:
                continue
            distance = center_point.distance(points[int(candidate)])
            if distance <= radius:
                matches.append((distance + 1, -_confidence(hints[index].get("confidence")), index, hints[index]))
    if not matches:
        return None
    _, _, index, hint = min(matches, key=lambda row: row[:3])
    used.add(index)
    return hint


def _door_geometry(hint, opening, size, warnings):
    result = {"door_type": "unknown", "hinge": None, "leaf_tip": None, "closed_tip": None,
              "confidence": 0.0, "evidence": None, "swing_status": "unresolved"}
    if hint:
        kind = str(hint.get("door_type") or "unknown").lower()
        result.update(door_type=kind if kind in {"single", "double", "sliding"} else "unknown",
                      confidence=_confidence(hint.get("confidence")), evidence=_json_safe(hint.get("evidence")))
        hinge = _point(hint.get("hinge_px"), size)
        tip = _point(hint.get("leaf_tip_px"), size)
        if hinge and tip and result["confidence"] >= 0.75 and result["evidence"] and result["door_type"] != "unknown":
            jamb, latch = sorted((opening["start"], opening["end"]), key=lambda p: math.dist(hinge, p))
            jamb_error = math.dist(hinge, jamb)
            expected = opening["width"] * (0.5 if kind == "double" else 1.0)
            leaf_length = math.dist(hinge, tip)
            tolerance = max(0.75, min(4.0, opening["thickness"] * 0.5, expected * 0.1))
            closed = _point(hint.get("closed_tip_px"), size)
            closed_target = tuple(jamb[k] + (latch[k] - jamb[k]) * (0.5 if kind == "double" else 1) for k in (0, 1))
            closed_valid = "closed_tip_px" not in hint or (closed is not None and math.dist(closed, closed_target) <= tolerance)
            if jamb_error <= tolerance and leaf_length > _EPS and abs(leaf_length - expected) <= tolerance and closed_valid:
                # A single datum drives the void, leaf and arc. Preserve the
                # observed opening angle; only reconcile bounded tracing noise.
                aligned_tip = tuple(jamb[k] + (tip[k] - hinge[k]) * expected / leaf_length for k in (0, 1))
                if math.dist(tip, aligned_tip) > tolerance + _EPS:
                    warnings.append(f"Door {opening['id']}: combined leaf/hinge correction exceeds bounded source uncertainty; leaf unresolved.")
                    return result
                result.update(hinge=jamb, leaf_tip=aligned_tip, closed_tip=closed_target if kind != "sliding" else None,
                              swing_status="source_supported", source_geometry_px={"hinge": hinge, "leaf_tip": tip,
                                                                                    "closed_tip": closed},
                              alignment={"hinge_shift_px": [jamb[k] - hinge[k] for k in (0, 1)],
                                         "leaf_length_adjustment_px": expected - leaf_length,
                                         "max_adjustment_px": max(jamb_error, math.dist(tip, aligned_tip))})
                if jamb_error > _EPS or abs(leaf_length - expected) > _EPS:
                    warnings.append(f"Door {opening['id']}: bounded source tracing offsets aligned to the wall opening datum.")
                if kind == "double":
                    warnings.append(f"Door {opening['id']}: only the evidenced leaf is represented; the second leaf needs its own source geometry.")
                return result
    warnings.append(f"Door {opening['id']}: swing/leaf geometry unresolved; opening retained without an invented door leaf or swing arc.")
    return result


def _opening_cut(start, end, thickness):
    return LineString([start, end]).buffer(thickness * 0.55 + _EPS, cap_style=2, join_style=2)


def _wall_footprint(walls):
    """Miter equal-width joined runs while retaining flat, unextended free ends.

    Buffering each source axis independently omits the exterior quarter-square
    of an L corner. Merge degree-two nodes in each thickness group first; T/X
    junctions retain their branches, and unlike thicknesses remain independent.
    """
    groups = {}
    for wall in walls:
        thickness = float(wall["thickness"])
        groups.setdefault(round(thickness, 8), []).append(LineString(wall["points"]))
    footprints = []
    for thickness, lines in groups.items():
        network = unary_union(lines)
        joined = network if network.geom_type == "LineString" else linemerge(network)
        footprints.append(joined.buffer(thickness / 2, cap_style=2, join_style=2))
    return unary_union(footprints)


def build_vector_model(floorplan: dict, hints: dict | None = None, *, snap_tolerance_px: float | None = None) -> dict:
    """Create a validated, unioned vector model without modifying its inputs.

    ``wall_classes`` maps explicit class IDs to ``thickness_px`` records and
    each wall opts in with ``wall_class``. Hints may override that table and
    supply ``wall_assignments`` by wall ID. Otherwise nearby sampling widths
    form non-semantic families, unless ``normalize_wall_thickness`` is false
    in hints or geometry_options. Source-evidenced ``protected_gaps`` contain
    start_px/end_px/evidence and keep true openings out of topology snapping.
    Door source points remain in source_geometry_px; rendered hinge, closed
    tip, leaf and aperture share the validated output coordinate frame.
    """
    if not isinstance(floorplan, dict):
        raise ValueError("floorplan must be a JSON object")
    hints = hints or {}
    if not isinstance(hints, dict):
        raise ValueError("hints must be a JSON object")
    size = _point(floorplan.get("image_size_px"))
    if size is None or min(size) <= 0 or max(size) > 1000000:
        raise ValueError("image_size_px must contain two finite positive pixel dimensions")
    if "image_size_px" in hints and _point(hints["image_size_px"]) != size:
        raise ValueError("Hint image_size_px must match floorplan image_size_px; coordinates cannot be rescaled implicitly")
    warnings: list[str] = []
    scale, meters_per_px = _scale_metadata(floorplan, warnings)
    wall_classes, wall_assignments, normalize_thickness = _wall_class_settings(floorplan, hints, size)
    factor = meters_per_px or 1.0
    counts = Counter(normalized_wall_thicknesses=0, aligned_door_geometries=0, jamb_connection_failures=0)
    raw_walls = floorplan.get("walls") or []
    if not isinstance(raw_walls, list) or len(raw_walls) > _MAX_WALLS:
        raise ValueError(f"walls must be a list with at most {_MAX_WALLS} items")
    walls = []
    seen = {}
    aliases = {}
    id_counts = Counter()
    point_count = 0
    for i, raw in enumerate(raw_walls):
        if not isinstance(raw, dict):
            counts["rejected_walls"] += 1
            warnings.append(f"Wall {i + 1}: invalid record skipped.")
            continue
        wall_id = str(raw.get("id") or f"wall_{i + 1}")
        points = _coords(raw.get("polyline_px") or [raw.get("start_px"), raw.get("end_px")], size)
        source_thickness = _number(raw.get("thickness_px"))
        wall_class = wall_assignments.get(wall_id, raw.get("wall_class"))
        wall_class = str(wall_class) if wall_class is not None else None
        standard = wall_classes.get(wall_class, {}).get("thickness_px")
        if wall_class is not None and standard is None:
            warnings.append(f"Wall {wall_id}: wall class {wall_class} has no standard thickness; source width retained.")
        thickness = standard if standard is not None else source_thickness
        if not points or thickness is None or thickness <= 0 or thickness > min(size) * 0.2:
            counts["rejected_walls"] += 1
            warnings.append(f"Wall {wall_id}: non-finite/out-of-image coordinates or invalid/oversized thickness; skipped.")
            continue
        line = LineString(points)
        if not line.is_simple or line.length < max(0.25, thickness * 0.1):
            counts["rejected_walls"] += 1
            warnings.append(f"Wall {wall_id}: degenerate or self-intersecting centreline; skipped.")
            continue
        point_count += len(points)
        if point_count > _MAX_POINTS:
            raise ValueError(f"Floorplan exceeds the {_MAX_POINTS}-vertex safety limit")
        key = _line_key(points)
        if key in seen:
            existing = walls[seen[key]]
            if existing.get("standard_thickness_px") is not None:
                if standard is not None and standard != existing["standard_thickness_px"]:
                    warnings.append(f"Wall {wall_id}: duplicate axis has conflicting explicit wall classes; first class retained.")
            elif standard is not None:
                existing.update(thickness=thickness, wall_class=wall_class, standard_thickness_px=standard)
            else:
                existing["thickness"] = max(existing["thickness"], thickness)
            aliases[wall_id] = existing["id"]
            counts["duplicate_walls_removed"] += 1
            warnings.append(f"Wall {wall_id}: duplicate centreline merged with {existing['id']}.")
            continue
        id_counts[wall_id] += 1
        if id_counts[wall_id] > 1:
            warnings.append(f"Repeated wall ID {wall_id}: assigned a distinct suffix; review opening associations.")
            wall_id = f"{wall_id}_{id_counts[wall_id]}"
        seen[key] = len(walls)
        walls.append({"id": wall_id, "points": points, "thickness": thickness, "wall_class": wall_class,
                      "source_thickness_px": source_thickness, "standard_thickness_px": standard,
                      "thickness_family": None})
        if standard is not None and source_thickness is not None and abs(standard - source_thickness) > _EPS:
            counts["normalized_wall_thicknesses"] += 1
    thickness_families, normalized = _normalize_thickness_families(walls) if normalize_thickness else ([], 0)
    counts["normalized_wall_thicknesses"] += normalized
    if snap_tolerance_px is None:
        # Skeleton simplification can retreat almost one wall thickness at a
        # raster corner. Bound the repair by both source thickness and image
        # size; _snap_walls also bounds each participating endpoint separately.
        tolerance = min(min(size) * 0.02, median(w["thickness"] for w in walls)) if walls else 1.0
    else:
        tolerance = _number(snap_tolerance_px)
        if tolerance is None or not 0 <= tolerance <= min(size) * 0.02:
            raise ValueError("snap_tolerance_px must be finite, non-negative, and no more than 2% of the shorter image side")
    protected_gaps = _protected_gap_regions(floorplan, hints, walls, size, warnings)
    counts["protected_gap_count"] = len(protected_gaps)
    counts["snapped_endpoints"] = _snap_walls(walls, tolerance, protected_gaps)
    counts["intersection_nodes_added"] = _node_axes(walls)
    lines = [LineString(w["points"]) for w in walls]
    tree = STRtree(lines) if lines else None
    wall_by_id = {wall["id"]: index for index, wall in enumerate(walls)}
    max_thickness = max((wall["thickness"] for wall in walls), default=0)
    wall_union = _wall_footprint(walls)
    openings = []
    used_hints = set()
    door_hints = hints.get("doors") or []
    if not isinstance(door_hints, list) or len(door_hints) > _MAX_WALLS:
        raise ValueError("hints.doors must be a bounded list")
    hint_index = _index_door_hints(door_hints, size)
    opening_ids = set()
    opening_keys = set()
    for collection, kind in (("doors", "door"), ("windows", "window")):
        raw_openings = floorplan.get(collection) or []
        if not isinstance(raw_openings, list) or len(raw_openings) > _MAX_WALLS:
            raise ValueError(f"{collection} must be a list with at most {_MAX_WALLS} items")
        for i, raw in enumerate(raw_openings):
            opening_id = str(raw.get("id") or f"{kind}_{i + 1}") if isinstance(raw, dict) else f"{kind}_{i + 1}"
            if not isinstance(raw, dict) or tree is None:
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: no valid supporting wall; skipped.")
                continue
            center = _point(raw.get("center_px"), size)
            bbox = raw.get("bbox_px")
            corners = None
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                a, b = _point(bbox[:2], size), _point(bbox[2:], size)
                if a and b and b[0] > a[0] and b[1] > a[1]:
                    corners = [a, (a[0], b[1]), b, (b[0], a[1])]
                    center = center or ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if center is None:
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: invalid centre/bounding box; skipped.")
                continue
            center_point = Point(center)
            source_wall_id = str(raw.get("wall_id") or "")
            source_wall_id = aliases.get(source_wall_id, source_wall_id)
            if source_wall_id in wall_by_id:
                candidates = [wall_by_id[source_wall_id]]
            else:
                candidates = [int(j) for j in tree.query(center_point.buffer(max_thickness * 1.5 + tolerance * 2))]
            if not candidates:
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: no nearby supporting wall; skipped.")
                continue
            wall_index = min(candidates, key=lambda j: lines[j].distance(center_point))
            wall, line = walls[wall_index], lines[wall_index]
            opening_tolerance = min(tolerance, max(0.75, wall["thickness"] * 0.4), 4.0)
            if line.distance(center_point) > max(wall["thickness"] * 1.5, opening_tolerance * 2):
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: too far from supporting wall {wall['id']}; skipped.")
                continue
            distance = line.project(center_point)
            width = _number(raw.get("width_px"))
            if width is None and corners:
                a = line.interpolate(max(0, distance - 0.5))
                b = line.interpolate(min(line.length, distance + 0.5))
                dx, dy = b.x - a.x, b.y - a.y
                length = math.hypot(dx, dy)
                projections = [(x * dx + y * dy) / length for x, y in corners] if length > _EPS else []
                width = max(projections) - min(projections) if projections else None
            max_physical_width = 8.0 if kind == "door" else 20.0
            if width is None or width <= 0.25 or width > line.length + opening_tolerance or (meters_per_px and width * meters_per_px > max_physical_width):
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: missing/invalid width or width exceeds its wall; skipped.")
                continue
            lo, hi = distance - width / 2, distance + width / 2
            if lo < -opening_tolerance or hi > line.length + opening_tolerance:
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: extends outside its supporting wall; skipped.")
                continue
            lo, hi = max(0.0, lo), min(line.length, hi)
            segment = substring(line, lo, hi)
            if segment.geom_type != "LineString":
                counts["rejected_openings"] += 1
                continue
            start, end = tuple(segment.coords[0]), tuple(segment.coords[-1])
            chord = LineString([start, end])
            if chord.length < (hi - lo) * 0.98 or segment.hausdorff_distance(chord) > wall["thickness"] * 0.25:
                counts["rejected_openings"] += 1
                warnings.append(f"Opening {opening_id}: spans a wall corner/curve; source opening geometry needs review.")
                continue
            opening_key = (kind, wall["id"], round(lo, 3), round(hi, 3))
            if opening_key in opening_keys:
                counts["duplicate_openings_removed"] += 1
                warnings.append(f"Opening {opening_id}: duplicate opening removed.")
                continue
            opening_keys.add(opening_key)
            if opening_id in opening_ids:
                opening_id = f"{opening_id}_{kind}_{i + 1}"
            opening_ids.add(opening_id)
            opening = {"id": opening_id, "type": kind, "wall_id": wall["id"], "start": start,
                       "end": end, "width": chord.length, "thickness": wall["thickness"],
                       "door_type": "unknown", "hinge": None, "leaf_tip": None, "closed_tip": None,
                       "confidence": _confidence(raw.get("confidence")), "evidence": _json_safe(raw.get("evidence")),
                       "swing_status": "unresolved"}
            if kind == "door":
                hint = _hint_for_opening(hint_index, opening, center, width, used_hints)
                opening.update(_door_geometry(hint, opening, size, warnings))
            openings.append(opening)
    if len(used_hints) < len(door_hints):
        warnings.append(f"{len(door_hints) - len(used_hints)} door hint(s) could not be matched to a validated wall opening.")
    cuts = [_opening_cut(opening["start"], opening["end"], opening["thickness"]) for opening in openings]
    wall_plan = wall_union.difference(unary_union(cuts)) if cuts else wall_union
    for opening in openings:
        distances = [wall_plan.distance(Point(opening[key])) if not wall_plan.is_empty else None for key in ("start", "end")]
        connected = all(distance is not None and distance <= max(0.25, opening["thickness"] * 0.05) for distance in distances)
        opening.update(jamb_status="connected" if connected else "unresolved",
                       jamb_distances=[round(distance * factor, 8) if distance is not None else None for distance in distances])
        if not connected:
            counts["jamb_connection_failures"] += 1
            warnings.append(f"Opening {opening['id']}: a jamb does not meet a reconstructed wall; source wall-end evidence is required.")
            if opening["type"] == "door":
                opening.update(hinge=None, leaf_tip=None, closed_tip=None, swing_status="unresolved")
        elif opening.get("alignment", {}).get("max_adjustment_px", 0) > _EPS:
            counts["aligned_door_geometries"] += 1
    furniture = []
    furniture_hints = hints.get("furniture") or []
    if not isinstance(furniture_hints, list) or len(furniture_hints) > 5000:
        raise ValueError("hints.furniture must be a list with at most 5000 items")
    furniture_keys = set()
    for i, hint in enumerate(furniture_hints):
        if not isinstance(hint, dict):
            warnings.append(f"Furniture {i + 1}: invalid hint record skipped.")
            continue
        furniture_id = str(hint.get("id") or f"furniture_{i + 1}")
        polylines = []
        raw_polylines = hint.get("polylines_px") or []
        if not isinstance(raw_polylines, list):
            warnings.append(f"Furniture {furniture_id}: polylines must be an array; skipped.")
            continue
        for raw_line in raw_polylines:
            coords = _coords(raw_line, size)
            if coords is None:
                counts["rejected_furniture_lines"] += 1
                warnings.append(f"Furniture {furniture_id}: invalid/non-finite/out-of-image line skipped.")
                continue
            point_count += len(coords)
            if point_count > _MAX_POINTS:
                raise ValueError(f"Floorplan/hints exceed the {_MAX_POINTS}-vertex safety limit")
            key = _line_key(coords)
            if key in furniture_keys:
                counts["duplicate_furniture_lines_removed"] += 1
                continue
            furniture_keys.add(key)
            polylines.append(coords)
        if polylines:
            furniture.append({"id": furniture_id, "label": str(hint.get("label") or "Furniture")[:200],
                              "polylines": polylines, "confidence": _confidence(hint.get("confidence")),
                              "evidence": _json_safe(hint.get("evidence"))})
    def convert(point):
        return [round(point[0] * factor, 8), round((size[1] - point[1]) * factor, 8)]
    def ring(points):
        return [convert(point) for point in points]
    wall_polygons = []
    for polygon in _polygons(wall_plan):
        # Reflection reverses winding; orient again in the output coordinate frame.
        transformed = orient(Polygon(ring(polygon.exterior.coords), [ring(hole.coords) for hole in polygon.interiors]), sign=1.0)
        wall_polygons.append({"exterior": [list(p) for p in transformed.exterior.coords],
                              "holes": [[list(p) for p in hole.coords] for hole in transformed.interiors]})
    for opening in openings:
        for key in ("start", "end", "hinge", "leaf_tip", "closed_tip"):
            if opening[key] is not None:
                opening[key] = convert(opening[key])
        opening["width"] = round(opening["width"] * factor, 8)
        opening["thickness"] = round(opening["thickness"] * factor, 8)
    for item in furniture:
        item["polylines"] = [ring(polyline) for polyline in item["polylines"]]
    wall_axes = [{"id": wall["id"], "points": ring(wall["points"]), "thickness": round(wall["thickness"] * factor, 8),
                  **{key: wall.get(key) for key in ("wall_class", "source_thickness_px", "standard_thickness_px", "thickness_family")}}
                 for wall in walls]
    bounds_points = [point for polygon in wall_polygons for point in polygon["exterior"]]
    wall_bounds_points = list(bounds_points)
    if not wall_bounds_points and not wall_union.is_empty:
        min_x, min_y, max_x, max_y = wall_union.bounds
        wall_bounds_points = [convert((min_x, min_y)), convert((max_x, max_y))]
    wall_bounds = ([min(p[0] for p in wall_bounds_points), min(p[1] for p in wall_bounds_points),
                    max(p[0] for p in wall_bounds_points), max(p[1] for p in wall_bounds_points)]
                   if wall_bounds_points else None)
    bounds_points += [point for item in furniture for polyline in item["polylines"] for point in polyline]
    bounds_points += [opening[key] for opening in openings for key in ("start", "end", "hinge", "leaf_tip") if opening[key] is not None]
    if not bounds_points:
        bounds = [0.0, 0.0, size[0] * factor, size[1] * factor]
    else:
        bounds = [min(p[0] for p in bounds_points), min(p[1] for p in bounds_points),
                  max(p[0] for p in bounds_points), max(p[1] for p in bounds_points)]
    counts.update(wall_count=len(wall_axes), wall_polygon_count=len(wall_polygons), opening_count=len(openings),
                  door_count=sum(o["type"] == "door" for o in openings),
                  window_count=sum(o["type"] == "window" for o in openings), furniture_count=len(furniture),
                  supported_door_count=sum(o["type"] == "door" and o["swing_status"] == "source_supported" for o in openings),
                  unresolved_door_count=sum(o["type"] == "door" and o["swing_status"] != "source_supported" for o in openings))
    return {"schema_version": "floorplan-vector-v1", "units": "m" if meters_per_px else "px",
            "image_size_px": list(size), "meters_per_px": meters_per_px, "scale": scale,
            "bounds": bounds, "wall_bounds": wall_bounds, "wall_axes": wall_axes, "wall_polygons": wall_polygons,
            "wall_classes": {name: {**record, "thickness": round(record["thickness_px"] * factor, 8)} for name, record in wall_classes.items()},
            "openings": openings, "furniture": furniture,
            "qa": {"warnings": warnings, "snap_tolerance_px": tolerance, "normalize_wall_thickness": normalize_thickness,
                   "thickness_families": thickness_families, **dict(counts)}}


def _cap_triangles(polygon):
    if constrained_delaunay_triangles is not None:
        triangles = list(_polygons(constrained_delaunay_triangles(polygon)))
    else:
        triangles = []
        pending = [(polygon, 0)]
        while pending:
            part, depth = pending.pop()
            for triangle in triangulate(part):
                if part.covers(triangle):
                    triangles.append(triangle)
                elif depth < 6 and part.intersects(triangle):
                    for fragment in _polygons(part.intersection(triangle)):
                        if fragment.area > _EPS * _EPS:
                            pending.append((fragment, depth + 1))
    area = sum(triangle.area for triangle in triangles)
    if not math.isclose(area, polygon.area, rel_tol=1e-7, abs_tol=1e-10):
        raise ValueError("Wall-cap triangulation is incomplete; install Shapely >= 2.1 for constrained triangulation")
    return triangles


def _densify_polygon(polygon, point_tree, point_list, epsilon):
    def dense_ring(coords):
        result = []
        for a, b in zip(coords, list(coords)[1:]):
            segment = LineString([a, b])
            splits = [(0.0, a), (segment.length, b)]
            for index in point_tree.query(segment.buffer(epsilon)):
                point = point_list[int(index)]
                distance = segment.project(point)
                if epsilon < distance < segment.length - epsilon and segment.distance(point) <= epsilon:
                    splits.append((distance, tuple(point.coords[0])))
            splits.sort(key=lambda item: item[0])
            for _, point in splits[:-1]:
                if not result or math.dist(result[-1], point) > epsilon:
                    result.append(point)
        if result:
            result.append(result[0])
        return result
    return orient(Polygon(dense_ring(list(polygon.exterior.coords)),
                          [dense_ring(list(hole.coords)) for hole in polygon.interiors]), sign=1.0)


def _export_obj(model: dict, out_path, wall_height_m: float = 2.8, window_sill_m: float = 0.9,
                window_head_m: float = 2.1, door_head_m: float = 2.1) -> dict:
    """Write a unioned wall shell with real aperture voids and evidenced door leaves.

    Wall/window/door heights are explicit extrusion parameters, not measurements
    inferred from the floor plan. Furniture remains source linework at z=0.
    """
    if model.get("units") != "m" or model.get("scale", {}).get("status") != "calibrated":
        raise ValueError("Calibrate the floor plan with a known distance before exporting a metre-based 3D OBJ; assumed/pixel scales cannot be used.")
    values = [wall_height_m, window_sill_m, window_head_m, door_head_m]
    if any(_number(value) is None for value in values):
        raise ValueError("Extrusion heights must be finite numbers in metres")
    wall_height_m, window_sill_m, window_head_m, door_head_m = map(float, values)
    if not (0 < wall_height_m <= 30 and 0 <= window_sill_m < window_head_m <= wall_height_m and 0 < door_head_m <= wall_height_m):
        raise ValueError("Require 0 <= window sill < window head <= wall height and 0 < door head <= wall height (maximum 30 m)")
    base = _wall_footprint(model.get("wall_axes", []))
    if base.is_empty:
        raise ValueError("No valid walls are available for 3D export")
    # A shared sub-micrometre precision grid prevents zero-area spikes when a
    # sloped aperture edge is subtracted repeatedly at different height bands.
    grid = 1e-8
    base = set_precision(base, grid)
    opening_cuts = [(o, set_precision(_opening_cut(o["start"], o["end"], o["thickness"]), grid)) for o in model.get("openings", [])]
    z_levels = sorted({0.0, window_sill_m, window_head_m, door_head_m, wall_height_m})
    # One planar arrangement is shared by every height band. Repeated Boolean
    # subtraction of nearly collinear sloped walls creates microscopic spikes
    # and mismatched nodes; shared cells prevent that numerical topology drift.
    boundary = unary_union([base.boundary, *(cut.boundary for _, cut in opening_cuts)])
    cells = [orient(cell, sign=1.0) for cell in polygonize(boundary) if base.covers(cell.representative_point())]
    cut_tree = STRtree([cut for _, cut in opening_cuts]) if opening_cuts else None
    occupancy = []
    for cell in cells:
        representative = cell.representative_point()
        covering = [opening_cuts[int(index)][0] for index in cut_tree.query(representative)
                    if opening_cuts[int(index)][1].covers(representative)] if cut_tree else []
        occupancy.append([not any((opening["type"] == "door" and (bottom + top) / 2 < door_head_m) or
                                  (opening["type"] == "window" and window_sill_m < (bottom + top) / 2 < window_head_m)
                                  for opening in covering)
                          for bottom, top in zip(z_levels, z_levels[1:])])
    slabs = [(bottom, top, unary_union([cell for cell, occupied in zip(cells, occupancy) if occupied[index]]))
             for index, (bottom, top) in enumerate(zip(z_levels, z_levels[1:]))]
    points = [Point(point) for point in sorted(set(tuple(p) for p in _all_line_coords(boundary)))]
    point_tree = STRtree(points)
    epsilon = max(grid * 2, max(max(abs(n) for n in base.bounds), 1) * 1e-10)
    vertices = []
    vertex_ids = {}
    faces = []
    obj_lines = []
    def vertex(x, y, z):
        key = (round(x, 9), round(y, 9), round(z, 9))
        if key not in vertex_ids:
            vertex_ids[key] = len(vertices) + 1
            vertices.append(key)
        return vertex_ids[key]
    def face(group, coords):
        ids = tuple(vertex(*coord) for coord in coords)
        if len(set(ids)) >= 3:
            faces.append((group, ids))
    def cap(group, geometry, z, upward):
        for poly in _polygons(geometry):
            if poly.area <= epsilon * epsilon:
                continue
            poly = _densify_polygon(poly, point_tree, points, epsilon)
            for triangle in _cap_triangles(poly):
                coords = list(orient(triangle, sign=1 if upward else -1).exterior.coords)[:-1]
                face(group, [(x, y, z) for x, y in coords])
    def sides(group, geometry, bottom, top):
        for poly in _polygons(geometry):
            poly = _densify_polygon(poly, point_tree, points, epsilon)
            for ring in [poly.exterior, *poly.interiors]:
                for a, b in zip(ring.coords, list(ring.coords)[1:]):
                    face(group, [(a[0], a[1], bottom), (b[0], b[1], bottom),
                                 (b[0], b[1], top), (a[0], a[1], top)])
    cell_edges = {}
    for cell_index, cell in enumerate(cells):
        for ring in [cell.exterior, *cell.interiors]:
            for a, b in zip(ring.coords, list(ring.coords)[1:]):
                if a == b:
                    continue
                cell_edges.setdefault(tuple(sorted((a, b))), []).append((cell_index, a, b))
    for neighbours in cell_edges.values():
        for layer, (bottom, top, _) in enumerate(slabs):
            active = [(cell_index, a, b) for cell_index, a, b in neighbours if occupancy[cell_index][layer]]
            if len(active) == 1:
                _, a, b = active[0]
                face("wall_shell", [(a[0], a[1], bottom), (b[0], b[1], bottom),
                                    (b[0], b[1], top), (a[0], a[1], top)])
            elif len(active) > 2:
                raise ValueError("Overlapping planar cells cannot form an unambiguous wall mesh")
    for cell, occupied in zip(cells, occupancy):
        triangles = _cap_triangles(cell)
        for index, z in enumerate(z_levels):
            below = occupied[index - 1] if index else False
            above = occupied[index] if index < len(occupied) else False
            if below != above:
                for triangle in triangles:
                    coords = list(orient(triangle, sign=1 if below else -1).exterior.coords)[:-1]
                    face("wall_shell", [(x, y, z) for x, y in coords])
    door_count = 0
    for opening, _ in opening_cuts:
        if opening["type"] != "door" or opening.get("swing_status") != "source_supported" or not opening.get("hinge") or not opening.get("leaf_tip"):
            continue
        group = "door_" + re.sub(r"[^A-Za-z0-9_-]", "_", opening["id"])
        panel = set_precision(LineString([opening["hinge"], opening["leaf_tip"]]).buffer(0.02, cap_style=2, join_style=2), grid)
        # The evidenced leaf is clipped only where it actually intersects solid wall.
        leaf_slabs = []
        for bottom, top, footprint in slabs:
            if bottom >= door_head_m:
                break
            clipped = panel.difference(footprint)
            leaf_slabs.append((bottom, min(top, door_head_m), clipped))
            sides(group, clipped, bottom, min(top, door_head_m))
        for index in range(len(leaf_slabs) + 1):
            below = leaf_slabs[index - 1][2] if index else GeometryCollection()
            above = leaf_slabs[index][2] if index < len(leaf_slabs) else GeometryCollection()
            z = leaf_slabs[index][0] if index < len(leaf_slabs) else door_head_m
            cap(group, below.difference(above), z, True)
            cap(group, above.difference(below), z, False)
        door_count += 1
    for furniture in model.get("furniture", []):
        group = "furniture_" + re.sub(r"[^A-Za-z0-9_-]", "_", furniture["id"])
        for polyline in furniture["polylines"]:
            ids = tuple(vertex(x, y, 0.0) for x, y in polyline)
            obj_lines.append((group, ids))
    # Wall shell edges must occur twice; this catches missing caps and T junctions.
    edges = Counter()
    for group, ids in faces:
        if group == "wall_shell":
            for a, b in zip(ids, ids[1:] + ids[:1]):
                edges[tuple(sorted((a, b)))] += 1
    bad_edges = sum(count != 2 for count in edges.values())
    if bad_edges:
        raise ValueError(f"3D wall shell validation found {bad_edges} non-manifold boundary edges; inspect coincident/corner openings before export")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("# Floorplan vector assistant: calibrated metres; x right, y up, z height\n")
        stream.write("# Extrusion heights are supplied parameters, not inferred measurements.\n")
        for x, y, z in vertices:
            stream.write(f"v {x:.9f} {y:.9f} {z:.9f}\n")
        current_group = None
        for group, ids in faces:
            if current_group != group:
                stream.write(f"g {group}\n")
                current_group = group
            stream.write("f " + " ".join(map(str, ids)) + "\n")
        for group, ids in obj_lines:
            if current_group != group:
                stream.write(f"g {group}\n")
                current_group = group
            stream.write("l " + " ".join(map(str, ids)) + "\n")
    return {"path": str(out_path), "units": "m", "vertex_count": len(vertices), "face_count": len(faces),
            "wall_volume_m3": sum((top - bottom) * footprint.area for bottom, top, footprint in slabs),
            "wall_shell_non_manifold_edges": bad_edges, "door_leaf_count": door_count,
            "furniture_line_count": len(obj_lines), "opening_count": len(opening_cuts),
            "height_parameters_m": {"wall": wall_height_m, "window_sill": window_sill_m,
                                    "window_head": window_head_m, "door_head": door_head_m},
            "note": "Heights are extrusion parameters; only source-supported leaves are modeled and furniture remains linework."}


def export_obj(model: dict, out_path, wall_height_m: float = 2.8, window_sill_m: float = 0.9,
               window_head_m: float = 2.1, door_head_m: float = 2.1) -> dict:
    """Export a checked wall shell, reporting geometry failures as actionable errors."""
    try:
        return _export_obj(model, out_path, wall_height_m, window_sill_m, window_head_m, door_head_m)
    except GEOSException as exc:
        raise ValueError("3D topology could not be resolved; review overlapping/corner apertures or degenerate wall traces before export") from exc
