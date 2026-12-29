"""Offline semantic-mask extraction; no image service or project dependency."""
from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Any
import cv2
import numpy as np
from PIL import Image, ImageDraw
from skimage.morphology import skeletonize
try:
    from scipy.interpolate import splev, splprep
except ImportError:
    splev = splprep = None
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union
REFERENCES_DIR = Path(__file__).resolve().parent


def load_palette() -> dict[str, dict[str, Any]]:
    with (REFERENCES_DIR / "colors.json").open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data["colors"]

def rgb_tuple(color: dict[str, Any]) -> tuple[int, int, int]:
    return tuple(int(v) for v in color["rgb"])

def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

def open_rgb(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGB"))

def color_mask(arr: np.ndarray, rgb: tuple[int, int, int], tolerance: float) -> np.ndarray:
    target = np.array(rgb, dtype=np.int32)
    diff = arr.astype(np.int32) - target
    dist = np.sqrt(np.sum(diff * diff, axis=2))
    mask = (dist <= tolerance).astype(np.uint8)
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    return mask

def estimate_thickness(mask: np.ndarray, orientation: str, coord: int, start: int, end: int) -> float:
    """Measure continuous wall cross-sections through the candidate axis.

    Taking the outermost occupied rows of a broad strip adds neighbouring
    parallel walls and the empty cavity between them to the host thickness.
    Instead, each local profile stops at the first background pixel in both
    directions. The median suppresses local T/X-junction widening. A candidate
    axis in background cannot borrow width from a neighbouring wall.
    """
    h, w = mask.shape
    if orientation not in {"horizontal", "vertical"}:
        raise ValueError("Thickness orientation must be horizontal or vertical")
    horizontal = orientation == "horizontal"
    start = max(0, int(start))
    end = min(w - 1 if horizontal else h - 1, int(end))
    coord = int(coord)
    normal_size = h if horizontal else w
    if end <= start or not 0 <= coord < normal_size:
        return 1.0

    # Retain the bounded normal reach, while limiting work on very long axes.
    span = 80
    normal_lo, normal_hi = max(0, coord - span), min(normal_size, coord + span + 1)
    anchor = coord - normal_lo
    positions = np.unique(np.rint(np.linspace(start, end, min(81, end - start + 1))).astype(int))
    widths = []
    for position in positions:
        profile = (mask[normal_lo:normal_hi, position] if horizontal else mask[position, normal_lo:normal_hi]) != 0
        if not profile[anchor]:
            continue
        before = np.flatnonzero(~profile[:anchor])
        after = np.flatnonzero(~profile[anchor + 1:])
        lo = int(before[-1]) + 1 if len(before) else 0
        hi = anchor + 1 + int(after[0]) if len(after) else len(profile)
        widths.append(hi - lo)
    # An isolated perpendicular crossing is not evidence for a long wall axis.
    if len(widths) < max(1, math.ceil(len(positions) * 0.35)):
        return 1.0
    return float(np.median(widths))

def merge_intervals(items: list[dict[str, Any]], coord_tol: int = 12, gap_tol: int = 36) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for item in sorted(items, key=lambda i: (i["orientation"], i["coord"], i["start"], i["end"])):
        placed = False
        for group in merged:
            if group["orientation"] != item["orientation"]:
                continue
            if abs(group["coord"] - item["coord"]) > coord_tol:
                continue
            if item["start"] <= group["end"] + gap_tol and item["end"] >= group["start"] - gap_tol:
                group["start"] = min(group["start"], item["start"])
                group["end"] = max(group["end"], item["end"])
                group["coord"] = int(round((group["coord"] + item["coord"]) / 2))
                placed = True
                break
        if not placed:
            merged.append(dict(item))
    return merged

def split_wall_items_at_junctions(
    items: list[dict[str, Any]],
    intersection_tol: int = 8,
    min_len: int = 10,
) -> list[dict[str, Any]]:
    splits: list[list[float]] = [[float(item["start"]), float(item["end"])] for item in items]
    for h_idx, h_item in enumerate(items):
        if h_item["orientation"] != "horizontal":
            continue
        hy = float(h_item["coord"])
        h_start, h_end = float(h_item["start"]), float(h_item["end"])
        for v_idx, v_item in enumerate(items):
            if v_item["orientation"] != "vertical":
                continue
            vx = float(v_item["coord"])
            v_start, v_end = float(v_item["start"]), float(v_item["end"])
            crosses_h = h_start - intersection_tol <= vx <= h_end + intersection_tol
            crosses_v = v_start - intersection_tol <= hy <= v_end + intersection_tol
            if crosses_h and crosses_v:
                splits[h_idx].append(min(max(vx, h_start), h_end))
                splits[v_idx].append(min(max(hy, v_start), v_end))

    split_items: list[dict[str, Any]] = []
    for item, raw_points in zip(items, splits):
        points = sorted({int(round(point)) for point in raw_points})
        for start, end in zip(points, points[1:]):
            if end - start < min_len:
                continue
            split_items.append(
                {
                    "orientation": item["orientation"],
                    "coord": int(item["coord"]),
                    "start": int(start),
                    "end": int(end),
                }
            )
    return split_items

def append_hough_candidates(
    candidates: list[dict[str, Any]],
    skel: np.ndarray,
    threshold: int,
    min_line_length: int,
    max_line_gap: int,
) -> None:
    lines = cv2.HoughLinesP(
        skel,
        1,
        np.pi / 180,
        threshold=threshold,
        minLineLength=min_line_length,
        maxLineGap=max_line_gap,
    )
    if lines is None:
        return
    for line in lines[:, 0, :]:
        x1, y1, x2, y2 = [int(v) for v in line]
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) >= abs(dy):
            if abs(dy) > max(6, abs(dx) * 0.25):
                continue
            start, end = sorted((x1, x2))
            candidates.append(
                {"orientation": "horizontal", "coord": int(round((y1 + y2) / 2)), "start": start, "end": end}
            )
        else:
            if abs(dx) > max(6, abs(dy) * 0.25):
                continue
            start, end = sorted((y1, y2))
            candidates.append(
                {"orientation": "vertical", "coord": int(round((x1 + x2) / 2)), "start": start, "end": end}
            )

def _skeleton_neighbors(pixel: tuple[int, int], pixels: set[tuple[int, int]]) -> list[tuple[int, int]]:
    y, x = pixel
    neighbors: list[tuple[int, int]] = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            candidate = (y + dy, x + dx)
            if candidate in pixels:
                neighbors.append(candidate)
    return neighbors

def trace_skeleton_paths(skel: np.ndarray, min_points: int = 14) -> list[list[tuple[float, float]]]:
    pixels = {tuple(int(v) for v in item) for item in np.argwhere(skel > 0)}
    if not pixels:
        return []
    degrees = {pixel: len(_skeleton_neighbors(pixel, pixels)) for pixel in pixels}
    nodes = {pixel for pixel, degree in degrees.items() if degree != 2}
    visited_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    paths: list[list[tuple[float, float]]] = []

    def edge_key(a: tuple[int, int], b: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
        return (a, b) if a <= b else (b, a)

    def choose_next(
        previous: tuple[int, int],
        current: tuple[int, int],
        candidates: list[tuple[int, int]],
    ) -> tuple[int, int]:
        if len(candidates) == 1:
            return candidates[0]
        py, px = previous
        cy, cx = current
        vx, vy = cx - px, cy - py
        best = candidates[0]
        best_score = -1e9
        for ny, nx in candidates:
            wx, wy = nx - cx, ny - cy
            denom = max(1e-9, math.hypot(vx, vy) * math.hypot(wx, wy))
            score = (vx * wx + vy * wy) / denom
            if score > best_score:
                best = (ny, nx)
                best_score = score
        return best

    seeds = nodes or {next(iter(pixels))}
    for node in sorted(seeds):
        for first in _skeleton_neighbors(node, pixels):
            key = edge_key(node, first)
            if key in visited_edges:
                continue
            path = [node]
            previous = node
            current = first
            visited_edges.add(key)
            guard = 0
            while guard < len(pixels) + 8:
                guard += 1
                path.append(current)
                if current in nodes and current != node:
                    break
                candidates = [
                    neighbor
                    for neighbor in _skeleton_neighbors(current, pixels)
                    if neighbor != previous and edge_key(current, neighbor) not in visited_edges
                ]
                if not candidates:
                    break
                nxt = choose_next(previous, current, candidates)
                visited_edges.add(edge_key(current, nxt))
                previous, current = current, nxt
            if len(path) >= min_points:
                paths.append([(float(x), float(y)) for y, x in path])

    return paths

def _polyline_length(points: list[tuple[float, float]]) -> float:
    return sum(math.hypot(points[index + 1][0] - points[index][0], points[index + 1][1] - points[index][1]) for index in range(len(points) - 1))

def _simplify_polyline(points: list[tuple[float, float]], epsilon: float) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return points
    contour = np.array(points, dtype=np.float32).reshape((-1, 1, 2))
    approx = cv2.approxPolyDP(contour, max(0.5, epsilon), False)
    simplified = [(float(pt[0][0]), float(pt[0][1])) for pt in approx]
    if simplified[0] != points[0]:
        simplified.insert(0, points[0])
    if simplified[-1] != points[-1]:
        simplified.append(points[-1])
    cleaned: list[tuple[float, float]] = []
    for point in simplified:
        if not cleaned or math.hypot(point[0] - cleaned[-1][0], point[1] - cleaned[-1][1]) >= 1.5:
            cleaned.append(point)
    return cleaned

def _resample_polyline(points: list[tuple[float, float]], max_segment_px: float = 26.0) -> list[tuple[float, float]]:
    if len(points) <= 1:
        return points
    resampled = [points[0]]
    for start, end in zip(points, points[1:]):
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        length = math.hypot(dx, dy)
        steps = max(1, int(math.ceil(length / max_segment_px)))
        for step in range(1, steps + 1):
            t = step / steps
            resampled.append((start[0] + dx * t, start[1] + dy * t))
    return resampled

def _smooth_resample_polyline(points: list[tuple[float, float]], max_segment_px: float = 6.0) -> list[tuple[float, float]]:
    if len(points) < 4 or splprep is None or splev is None:
        return _resample_polyline(points, max_segment_px=max_segment_px)
    cleaned: list[tuple[float, float]] = []
    for point in points:
        if not cleaned or math.hypot(point[0] - cleaned[-1][0], point[1] - cleaned[-1][1]) >= 1.25:
            cleaned.append(point)
    if len(cleaned) < 4:
        return _resample_polyline(cleaned, max_segment_px=max_segment_px)
    length = _polyline_length(cleaned)
    if length <= max_segment_px:
        return cleaned
    sample_count = int(max(len(cleaned), min(900, math.ceil(length / max_segment_px) + 1)))
    try:
        k = min(3, len(cleaned) - 1)
        xs = [point[0] for point in cleaned]
        ys = [point[1] for point in cleaned]
        smoothing = max(0.0, len(cleaned) * 0.18)
        tck, _u = splprep([xs, ys], s=smoothing, k=k)
        samples = np.linspace(0.0, 1.0, sample_count)
        sx, sy = splev(samples, tck)
        smoothed = [(float(x), float(y)) for x, y in zip(sx, sy)]
        smoothed[0] = cleaned[0]
        smoothed[-1] = cleaned[-1]
        return _resample_polyline(smoothed, max_segment_px=max_segment_px)
    except Exception:
        return _resample_polyline(cleaned, max_segment_px=max_segment_px)

def _point_to_wall_distance(point: tuple[float, float], wall: dict[str, Any]) -> float:
    px, py = point
    points = wall.get("polyline_px") or [wall.get("start_px"), wall.get("end_px")]
    best = float("inf")
    for start, end in zip(points, points[1:]):
        if not start or not end:
            continue
        x1, y1 = [float(v) for v in start]
        x2, y2 = [float(v) for v in end]
        vx, vy = x2 - x1, y2 - y1
        wx, wy = px - x1, py - y1
        denom = vx * vx + vy * vy
        if denom == 0:
            distance = math.hypot(px - x1, py - y1)
        else:
            t = max(0.0, min(1.0, (wx * vx + wy * vy) / denom))
            distance = math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))
        best = min(best, distance)
    return best

def _path_axis_coverage(points: list[tuple[float, float]], walls: list[dict[str, Any]]) -> float:
    if not points or not walls:
        return 0.0
    sample_step = max(1, len(points) // 80)
    samples = points[::sample_step]
    covered = 0
    for point in samples:
        nearest = min(_point_to_wall_distance(point, wall) for wall in walls)
        if nearest <= 7.0:
            covered += 1
    return covered / max(1, len(samples))

def extract_polyline_wall_segments(
    wall_mask: np.ndarray,
    skel: np.ndarray,
    existing_walls: list[dict[str, Any]],
    *,
    start_index: int,
) -> list[dict[str, Any]]:
    distance = cv2.distanceTransform(wall_mask.astype(np.uint8), cv2.DIST_L2, 3)
    polylines: list[dict[str, Any]] = []
    for path in trace_skeleton_paths(skel, min_points=16):
        length = _polyline_length(path)
        if length < 24:
            continue
        coverage = _path_axis_coverage(path, existing_walls)
        if coverage >= 0.82:
            continue
        xs = [point[0] for point in path]
        ys = [point[1] for point in path]
        if max(xs) - min(xs) < 8 and max(ys) - min(ys) < 8:
            continue
        sampled_thickness = []
        for x, y in path[:: max(1, len(path) // 80)]:
            ix = int(round(max(0, min(wall_mask.shape[1] - 1, x))))
            iy = int(round(max(0, min(wall_mask.shape[0] - 1, y))))
            value = float(distance[iy, ix] * 2.0)
            if value > 0:
                sampled_thickness.append(value)
        thickness = float(np.median(sampled_thickness)) if sampled_thickness else 6.0
        if thickness < 2:
            continue
        simplified = _simplify_polyline(path, epsilon=0.8)
        simplified = _smooth_resample_polyline(simplified, max_segment_px=6.0)
        if len(simplified) < 2:
            continue
        if _polyline_length(simplified) < 18:
            continue
        polyline_px = [[round(float(x), 2), round(float(y), 2)] for x, y in simplified]
        polylines.append(
            {
                "id": f"w{start_index + len(polylines)}",
                "start_px": polyline_px[0],
                "end_px": polyline_px[-1],
                "polyline_px": polyline_px,
                "thickness_px": round(thickness, 2),
                "orientation": "polyline",
                "geometry": "curve_polyline" if len(polyline_px) > 2 else "angled_segment",
                "is_curved": len(polyline_px) > 2,
            }
        )
    return polylines

def extract_wall_segments(wall_mask: np.ndarray) -> list[dict[str, Any]]:
    skel = skeletonize(wall_mask.astype(bool)).astype(np.uint8) * 255
    candidates: list[dict[str, Any]] = []
    append_hough_candidates(candidates, skel, threshold=35, min_line_length=45, max_line_gap=28)
    append_hough_candidates(candidates, skel, threshold=14, min_line_length=18, max_line_gap=9)

    merged = split_wall_items_at_junctions(merge_intervals(candidates))
    walls: list[dict[str, Any]] = []
    for idx, item in enumerate(merged, start=1):
        orientation = item["orientation"]
        coord = int(item["coord"])
        start = int(item["start"])
        end = int(item["end"])
        thickness = estimate_thickness(wall_mask, orientation, coord, start, end)
        if end - start < 12 or thickness < 2:
            continue
        if orientation == "horizontal":
            start_px = [start, coord]
            end_px = [end, coord]
        else:
            start_px = [coord, start]
            end_px = [coord, end]
        walls.append(
            {
                "id": f"w{len(walls) + 1}",
                "start_px": start_px,
                "end_px": end_px,
                "thickness_px": round(thickness, 2),
                "orientation": orientation,
            }
        )
    walls.extend(extract_polyline_wall_segments(wall_mask, skel, walls, start_index=len(walls) + 1))
    return walls

def point_segment_distance(point: tuple[float, float], wall: dict[str, Any]) -> float:
    return _point_to_wall_distance(point, wall)

def extract_objects(mask: np.ndarray, walls: list[dict[str, Any]], prefix: str, min_area: int) -> list[dict[str, Any]]:
    num, labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    objects: list[dict[str, Any]] = []
    for label in range(1, num):
        x, y, w, h, area = [int(v) for v in stats[label]]
        if area < min_area:
            continue
        cx, cy = [float(v) for v in centroids[label]]
        nearest_wall = None
        nearest_distance = None
        if walls:
            nearest_wall = min(walls, key=lambda wall: point_segment_distance((cx, cy), wall))
            nearest_distance = point_segment_distance((cx, cy), nearest_wall)
        objects.append(
            {
                "id": f"{prefix}{len(objects) + 1}",
                "center_px": [round(cx, 2), round(cy, 2)],
                "bbox_px": [x, y, x + w, y + h],
                "width_px": float(max(w, h)),
                "area_px2": int(area),
                "wall_id": nearest_wall["id"] if nearest_wall else None,
                "distance_to_wall_px": round(nearest_distance, 2) if nearest_distance is not None else None,
            }
        )
    return objects

def extract_rooms(wall_mask: np.ndarray, door_mask: np.ndarray, window_mask: np.ndarray) -> list[dict[str, Any]]:
    barrier = ((wall_mask | door_mask | window_mask) > 0).astype(np.uint8)
    barrier = cv2.dilate(barrier, np.ones((5, 5), np.uint8), iterations=1)
    free = (1 - barrier).astype(np.uint8)
    num, labels, stats, _centroids = cv2.connectedComponentsWithStats(free, 8)
    h, w = free.shape
    rooms: list[dict[str, Any]] = []
    for label in range(1, num):
        x, y, bw, bh, area = [int(v) for v in stats[label]]
        if area < 2500:
            continue
        touches_border = x == 0 or y == 0 or x + bw >= w or y + bh >= h
        if touches_border:
            continue
        component = (labels == label).astype(np.uint8)
        contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        contour = max(contours, key=cv2.contourArea)
        epsilon = max(2.0, 0.01 * cv2.arcLength(contour, True))
        approx = cv2.approxPolyDP(contour, epsilon, True)
        polygon = [[int(pt[0][0]), int(pt[0][1])] for pt in approx]
        rooms.append({"id": f"r{len(rooms) + 1}", "area_px2": int(area), "polygon_px": polygon})
    return rooms

def _contour_polygon(contour: np.ndarray, epsilon_ratio: float = 0.006) -> list[list[int]]:
    epsilon = max(2.0, epsilon_ratio * cv2.arcLength(contour, True))
    approx = cv2.approxPolyDP(contour, epsilon, True)
    polygon: list[list[int]] = []
    for pt in approx:
        point = [int(pt[0][0]), int(pt[0][1])]
        if not polygon or polygon[-1] != point:
            polygon.append(point)
    if len(polygon) > 1 and polygon[0] == polygon[-1]:
        polygon.pop()
    return polygon

def _filled_component(mask: np.ndarray) -> np.ndarray:
    binary = (mask > 0).astype(np.uint8) * 255
    padded = np.pad(binary, 2, mode="constant", constant_values=0)
    flood = padded.copy()
    flood_mask = np.zeros((padded.shape[0] + 2, padded.shape[1] + 2), np.uint8)
    cv2.floodFill(flood, flood_mask, (0, 0), 255)
    holes = cv2.bitwise_not(flood)
    filled = cv2.bitwise_or(padded, holes)
    return (filled[2:-2, 2:-2] > 0).astype(np.uint8)

def _repair_floor_polygon(points: list[list[int]], simplify_px: float) -> list[list[int]]:
    if len(points) < 3 or Polygon is None:
        return points
    try:
        polygon = Polygon([(float(x), float(y)) for x, y in points])
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if polygon.is_empty:
            return points
        if isinstance(polygon, MultiPolygon):
            polygon = max(polygon.geoms, key=lambda item: item.area)
        polygon = polygon.simplify(simplify_px, preserve_topology=True)
        if polygon.is_empty:
            return points
        coords = list(polygon.exterior.coords)
        repaired = [[int(round(x)), int(round(y))] for x, y in coords[:-1]]
        return repaired if len(repaired) >= 3 else points
    except Exception:
        return points

def _mask_component_polygons(mask: np.ndarray, min_area_px2: float) -> list[Any]:
    contours, _ = cv2.findContours((mask > 0).astype(np.uint8) * 255, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polygons: list[Any] = []
    for contour in contours:
        if len(contour) < 3 or cv2.contourArea(contour) < min_area_px2:
            continue
        shape = Polygon([(float(pt[0][0]), float(pt[0][1])) for pt in contour])
        if not shape.is_valid:
            shape = shape.buffer(0)
        if shape.is_empty:
            continue
        if isinstance(shape, MultiPolygon):
            polygons.extend(geom for geom in shape.geoms if not geom.is_empty)
        else:
            polygons.append(shape)
    return polygons

def _shapely_floor_plates(structural_mask: np.ndarray) -> list[dict[str, Any]] | None:
    """Vector-geometry floor plate envelopes.

    Union all wall/window/door footprint polygons, close small gaps with a
    symmetric buffer (out then back in, so the result is never inflated), and
    take the exterior ring of every remaining connected polygon. Each
    independent building keeps its own closed envelope, and the open ground
    between separate buildings is never included.
    """
    if Polygon is None or unary_union is None:
        return None
    mask = (structural_mask > 0).astype(np.uint8)
    if not mask.any():
        return []
    h, w = mask.shape
    min_dim = max(1, min(h, w))
    area_threshold = max(700.0, h * w * 0.00012)
    fragments = _mask_component_polygons(mask, min_area_px2=9.0)
    if not fragments:
        return None
    close_px = float(max(2.0, min(30.0, min_dim * 0.006)))
    try:
        merged = unary_union(fragments)
        closed = merged.buffer(close_px, join_style=2).buffer(-close_px, join_style=2)
    except Exception:
        return None
    if closed.is_empty:
        return None
    geoms = list(closed.geoms) if isinstance(closed, MultiPolygon) else [closed]
    simplify_px = max(1.0, min_dim * 0.0015)
    plates: list[dict[str, Any]] = []
    for geom in geoms:
        if geom.is_empty or geom.exterior is None:
            continue
        envelope = Polygon(geom.exterior)
        if not envelope.is_valid:
            envelope = envelope.buffer(0)
        if envelope.is_empty:
            continue
        if isinstance(envelope, MultiPolygon):
            envelope = max(envelope.geoms, key=lambda item: item.area)
        if envelope.area < area_threshold:
            continue
        envelope = envelope.simplify(simplify_px, preserve_topology=True)
        if envelope.is_empty or envelope.exterior is None:
            continue
        polygon = [[int(round(x)), int(round(y))] for x, y in list(envelope.exterior.coords)[:-1]]
        if len(polygon) < 3:
            continue
        plates.append(
            {
                "id": f"fp{len(plates) + 1}",
                "kind": "outer_wall_envelope",
                "method": "shapely_union_close_exterior_envelope",
                "close_buffer_px": round(close_px, 2),
                "area_px2": int(round(envelope.area)),
                "polygon_px": polygon,
            }
        )
    if not plates:
        return None
    plates.sort(key=lambda item: float(item.get("area_px2", 0)), reverse=True)
    for index, plate in enumerate(plates, start=1):
        plate["id"] = f"fp{index}"
    return plates

def extract_floor_plates(structural_mask: np.ndarray) -> list[dict[str, Any]]:
    mask = structural_mask.astype(np.uint8)
    if not mask.any():
        return []

    vector_plates = _shapely_floor_plates(mask)
    if vector_plates is not None:
        return vector_plates

    h, w = mask.shape
    min_dim = max(1, min(h, w))
    bridge = int(max(5, min(61, round(min_dim * 0.012))))
    if bridge % 2 == 0:
        bridge += 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (bridge, bridge))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    closed = cv2.dilate(closed, np.ones((3, 3), np.uint8), iterations=1)
    num, labels, stats, _centroids = cv2.connectedComponentsWithStats((closed > 0).astype(np.uint8), 8)
    area_threshold = max(700.0, h * w * 0.00012)
    plates: list[dict[str, Any]] = []
    margin = bridge + 8
    for label in range(1, num):
        x, y, bw, bh, component_area = [int(v) for v in stats[label]]
        if component_area < area_threshold:
            continue
        x0 = max(0, x - margin)
        y0 = max(0, y - margin)
        x1 = min(w, x + bw + margin)
        y1 = min(h, y + bh + margin)
        component = (labels[y0:y1, x0:x1] == label).astype(np.uint8)
        component = cv2.morphologyEx(component, cv2.MORPH_CLOSE, kernel, iterations=1)
        filled = _filled_component(component)
        contours, _ = cv2.findContours((filled * 255).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area = float(cv2.contourArea(contour))
            if area < area_threshold:
                continue
            contour = contour.copy()
            contour[:, 0, 0] += x0
            contour[:, 0, 1] += y0
            polygon = _contour_polygon(contour, epsilon_ratio=0.0025)
            polygon = _repair_floor_polygon(polygon, simplify_px=max(1.0, min_dim * 0.0015))
            if len(polygon) < 3:
                continue
            plates.append(
                {
                    "id": f"fp{len(plates) + 1}",
                    "kind": "outer_wall_envelope",
                    "method": "filled_connected_component_envelope",
                    "bridge_kernel_px": bridge,
                    "component_index": int(label),
                    "area_px2": int(round(area)),
                    "polygon_px": polygon,
                }
            )

    if not plates:
        raw_contours, _ = cv2.findContours((mask * 255).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        raw_contours = [contour for contour in raw_contours if cv2.contourArea(contour) > 20]
        for contour in raw_contours:
            polygon = _contour_polygon(contour, epsilon_ratio=0.0035)
            polygon = _repair_floor_polygon(polygon, simplify_px=max(1.0, min_dim * 0.0015))
            if len(polygon) < 3:
                continue
            plates.append(
                {
                    "id": f"fp{len(plates) + 1}",
                    "kind": "outer_wall_envelope",
                    "method": "raw_component_outline_no_global_hull",
                    "bridge_kernel_px": bridge,
                    "area_px2": int(round(cv2.contourArea(contour))),
                    "polygon_px": polygon,
                }
            )

    plates.sort(key=lambda item: float(item.get("area_px2", 0)), reverse=True)
    for index, plate in enumerate(plates, start=1):
        plate["id"] = f"fp{index}"
    return plates

def write_overlay(image_path: Path, floorplan: dict[str, Any], overlay_path: Path) -> None:
    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    for floor_plate in floorplan.get("floor_plates", []):
        polygon = [tuple(pt) for pt in floor_plate.get("polygon_px", [])]
        if len(polygon) >= 3:
            draw.line(polygon + [polygon[0]], fill=(0, 170, 80), width=3)
    for wall in floorplan["walls"]:
        wall_points = wall.get("polyline_px") or [wall["start_px"], wall["end_px"]]
        draw.line([tuple(point) for point in wall_points], fill=(255, 0, 255), width=3)
        sx, sy = wall["start_px"]
        draw.text((sx + 4, sy + 4), wall["id"], fill=(255, 0, 255))
    for obj in floorplan["doors"]:
        x1, y1, x2, y2 = obj["bbox_px"]
        draw.rectangle((x1, y1, x2, y2), outline=(255, 120, 0), width=3)
        draw.text((x1 + 2, y1 + 2), obj["id"], fill=(255, 120, 0))
    for obj in floorplan["windows"]:
        x1, y1, x2, y2 = obj["bbox_px"]
        draw.rectangle((x1, y1, x2, y2), outline=(0, 255, 255), width=3)
        draw.text((x1 + 2, y1 + 2), obj["id"], fill=(0, 180, 220))
    ensure_parent(overlay_path)
    img.save(overlay_path)

def extract_geometry(image_path: Path, out_path: Path, overlay_path: Path | None, tolerance: float) -> dict[str, Any]:
    arr = open_rgb(image_path)
    h, w = arr.shape[:2]
    palette = load_palette()
    wall_mask = color_mask(arr, rgb_tuple(palette["wall"]), tolerance)
    window_mask = color_mask(arr, rgb_tuple(palette["window"]), tolerance)
    door_mask = color_mask(arr, rgb_tuple(palette["door"]), tolerance)
    structural_mask = ((wall_mask | window_mask | door_mask) > 0).astype(np.uint8)

    walls = extract_wall_segments(structural_mask)
    doors = extract_objects(door_mask, walls, "d", min_area=70)
    windows = extract_objects(window_mask, walls, "win", min_area=24)
    rooms = extract_rooms(wall_mask, door_mask, window_mask)
    floor_plates = extract_floor_plates(structural_mask)

    warnings: list[str] = []
    if not walls:
        warnings.append("No walls detected. Check color tolerance or image normalization.")
    for obj in doors + windows:
        if obj.get("distance_to_wall_px") is not None and obj["distance_to_wall_px"] > 40:
            warnings.append(f"{obj['id']} is far from nearest wall: {obj['distance_to_wall_px']} px.")

    floorplan = {
        "schema_version": "floorplan-mask-geometry-v1",
        "source_image": str(image_path),
        "image_size_px": [int(w), int(h)],
        "scale": {
            "px_per_meter": None,
            "note": "No real-world scale inferred. Add calibration before engineering export.",
        },
        "palette": {key: value["hex"] for key, value in palette.items()},
        "walls": walls,
        "doors": doors,
        "windows": windows,
        "rooms": rooms,
        "floor_plates": floor_plates,
        "warnings": warnings,
    }

    ensure_parent(out_path)
    out_path.write_text(json.dumps(floorplan, ensure_ascii=False, indent=2), encoding="utf-8")
    if overlay_path:
        write_overlay(image_path, floorplan, overlay_path)
    return floorplan
