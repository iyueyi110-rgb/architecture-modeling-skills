"""Editable, physically scaled architectural exports for floorplan-vector-v1.

Geometry is X-right/Y-up, in metres or uncalibrated pixels. Drawing scale is
never changed to fit a sheet. All rendering backends share paper-mm geometry.
"""
from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any

PAPERS_MM = {"A4": (297.0, 210.0), "A3": (420.0, 297.0),
             "A2": (594.0, 420.0), "A1": (841.0, 594.0), "A0": (1189.0, 841.0)}
LAYERS = ("WALL", "DOOR", "WINDOW", "FURNITURE", "DIMENSION")
FONT_FAMILY = "DengXian, Arial Unicode MS, Arial, sans-serif"
PT_PER_MM = 72.0 / 25.4


def _point(value: Any) -> tuple[float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("Every geometry point must have two coordinates.")
    x, y = map(float, value)
    if not math.isfinite(x) or not math.isfinite(y):
        raise ValueError("Geometry coordinates must be finite.")
    return x, y


def _distance(a: Any, b: Any) -> float:
    a, b = _point(a), _point(b)
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _fmt(value: float) -> str:
    return f"{value:.8f}".rstrip("0").rstrip(".") or "0"


def _dimension_text(value: float, estimated: bool = False) -> str:
    # Raster-derived dimensions are presented to 1 mm; model coordinates and
    # editable CAD geometry retain their full precision.
    return f"≈{math.floor(value * 10 + .5) * 100:.0f}" if estimated else f"{value * 1000.0:.0f}"


def _text_box(primitive: dict[str, Any]) -> tuple[float, float, float, float]:
    """Conservative local paper-mm box, relative to the text baseline."""
    width = len(primitive["text"]) * primitive["size"] * .58
    left = 0.0 if primitive["anchor"] == "start" else -width if primitive["anchor"] == "end" else -width/2
    return left-.35, -primitive["size"]*.85-.35, width+.7, primitive["size"]+.7


def _calibrated(model: dict[str, Any]) -> bool:
    scale = model.get("scale", {})
    unresolved = {"unresolved", "unscaled", "unknown", "needs_calibration", "uncalibrated", "estimated"}
    return (model.get("units") == "m" and scale.get("status") not in unresolved
            and scale.get("calibrated") is not False)


def _estimated(model: dict[str, Any]) -> bool:
    scale = model.get("scale", {})
    return (model.get("units") == "m" and scale.get("status") == "estimated"
            and scale.get("user_authorized") is True and bool(scale.get("basis")))


def _scaled(model: dict[str, Any]) -> bool:
    return _calibrated(model) or _estimated(model)


def _layout(model: dict[str, Any], paper: str, scale_denominator: float, *, allow_overflow: bool = False) -> dict[str, Any]:
    paper = str(paper).upper()
    if paper not in PAPERS_MM:
        raise ValueError(f"Unsupported paper {paper!r}; choose {', '.join(PAPERS_MM)}.")
    n = float(scale_denominator)
    if not math.isfinite(n) or n <= 0:
        raise ValueError("scale_denominator must be a finite positive number.")
    if model.get("units") not in {"m", "px"}:
        raise ValueError("Model units must be 'm' or 'px'.")
    bounds = model.get("bounds")
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 4:
        raise ValueError("Model requires wall bounds [minx, miny, maxx, maxy].")
    xmin, ymin = _point(bounds[:2])
    xmax, ymax = _point(bounds[2:])
    if xmax <= xmin or ymax <= ymin:
        raise ValueError("Wall bounds must have positive width and height.")
    wall_bounds = model.get("wall_bounds") or bounds
    if not isinstance(wall_bounds, (list, tuple)) or len(wall_bounds) != 4:
        raise ValueError("Wall bounds require [minx, miny, maxx, maxy].")
    wxmin, wymin = _point(wall_bounds[:2])
    wxmax, wymax = _point(wall_bounds[2:])
    if wxmax <= wxmin or wymax <= wymin:
        raise ValueError("Wall bounds must have positive width and height.")
    page_w, page_h = PAPERS_MM[paper]
    available = (page_w - 64.0, page_h - 80.0)
    calibrated = _scaled(model)
    estimated = _estimated(model)
    factor = 1000.0 / n if calibrated else min(available[0] / (xmax-xmin), available[1] / (ymax-ymin))
    drawing = ((xmax-xmin)*factor, (ymax-ymin)*factor)
    if calibrated and not allow_overflow and (drawing[0] > available[0] + 1e-8 or drawing[1] > available[1] + 1e-8):
        suitable = [name for name, (w, h) in PAPERS_MM.items()
                    if drawing[0] <= w-64 and drawing[1] <= h-80]
        required_n = max((xmax-xmin)*1000/available[0], (ymax-ymin)*1000/available[1])
        suggestion = f"use {suitable[0]} at 1:{_fmt(n)}" if suitable else "use a larger custom sheet"
        raise ValueError(f"Drawing {_fmt(drawing[0])} x {_fmt(drawing[1])} mm does not fit {paper} "
                         f"at 1:{_fmt(n)} (usable {_fmt(available[0])} x {_fmt(available[1])} mm); "
                         f"{suggestion}, or choose a scale denominator >= {math.ceil(required_n)}. "
                         "No automatic rescaling was applied.")
    return {"paper": paper, "physical_size_mm": [page_w, page_h],
            "physical_size": {"width_mm": page_w, "height_mm": page_h, "orientation": "landscape"},
            "orientation": "landscape",
            "scale": {"status": "estimated" if estimated else "calibrated" if calibrated else "needs_calibration",
                      "denominator": n if calibrated else None, "label": f"1:{_fmt(n)}" + (" (estimated)" if estimated else "") if calibrated else "NTS"},
            "drawing_size_mm": list(drawing), "paper_mm_per_model_unit": factor,
            "drawing_bounds": [xmin, ymin, xmax, ymax],
            "wall_bounds": [wxmin, wymin, wxmax, wymax],
            "origin_paper_mm": [32+(available[0]-drawing[0])/2, 38+(available[1]-drawing[1])/2]}


def _scene(model: dict[str, Any], paper: str, scale_denominator: float, title: str, *, allow_overflow: bool = False) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    layout = _layout(model, paper, scale_denominator, allow_overflow=allow_overflow)
    k = layout["paper_mm_per_model_unit"]
    xmin, ymin, xmax, ymax = layout["drawing_bounds"]
    ox, oy = layout["origin_paper_mm"]
    page_w, page_h = layout["physical_size_mm"]
    primitives: list[dict[str, Any]] = []
    warnings = list(model.get("qa", {}).get("warnings", []))
    unresolved: list[str] = []
    skipped_dimensions: list[str] = []
    label_boxes: list[tuple[float, float, float, float]] = []

    def transform(point: Any) -> list[float]:
        x, y = _point(point)
        return [ox+(x-xmin)*k, oy+(ymax-y)*k]

    def line(a: Any, b: Any, layer: str, width: float = .25, dash: bool = False, color: str = "#111111") -> None:
        primitives.append({"kind": "line", "a": list(a), "b": list(b), "layer": layer,
                           "width": width, "dash": dash, "color": color})

    def text(point: Any, value: str, size: float = 2.5, anchor: str = "middle", angle: float = 0, background: bool = False) -> None:
        primitives.append({"kind": "text", "at": list(point), "text": str(value), "size": size,
                           "anchor": anchor, "angle": angle, "background": background,
                           "layer": "DIMENSION", "color": "#111111"})

    def dimension(a: Any, b: Any, offset: float, value: str, key: str, collision_check: bool = False) -> None:
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(dx, dy)
        if length < 1e-8:
            return
        ux, uy = dx/length, dy/length
        nx, ny = -uy, ux
        aa, bb = [a[0]+nx*offset, a[1]+ny*offset], [b[0]+nx*offset, b[1]+ny*offset]
        mid = [(aa[0]+bb[0])/2, (aa[1]+bb[1])/2]
        outward = [nx * (1 if offset > 0 else -1), ny * (1 if offset > 0 else -1)]
        if abs(dy) > abs(dx):
            # Keep text parallel to a vertical dimension and on its outer side.
            # Horizontal labels previously crossed the glass on left-hand walls.
            at = [mid[0] + (-.9 if outward[0] < 0 else 3.0), mid[1]]
            angle = -90
            box = (at[0]-2.6, at[1]-len(value)*.72-.4, at[0]+.4, at[1]+len(value)*.72+.4)
        else:
            at = [mid[0], mid[1] + (-.9 if outward[1] < 0 else 3.0)]
            angle = 0
            box = (at[0]-len(value)*.72-.4, at[1]-2.6, at[0]+len(value)*.72+.4, at[1]+.4)
        if collision_check and any(box[0] < old[2]+2 and box[2] > old[0]-2 and box[1] < old[3]+2 and box[3] > old[1]-2 for old in label_boxes):
            skipped_dimensions.append(key)
            return
        label_boxes.append(box)
        line(a, [aa[0]+outward[0]*1.5, aa[1]+outward[1]*1.5], "DIMENSION", .13)
        line(b, [bb[0]+outward[0]*1.5, bb[1]+outward[1]*1.5], "DIMENSION", .13)
        line(aa, bb, "DIMENSION", .13)
        for p in (aa, bb):
            line([p[0]-.9*(ux+nx), p[1]-.9*(uy+ny)], [p[0]+.9*(ux+nx), p[1]+.9*(uy+ny)], "DIMENSION", .18)
        text(at, value, angle=angle, background=True)

    def opening_dimension_offset(opening: dict[str, Any], a: Any, b: Any, thickness: float) -> float:
        """Put perimeter dimensions outside, and internal door dimensions away from the leaf."""
        length = _distance(a, b)
        normal = (-(b[1]-a[1])/length, (b[0]-a[0])/length)
        mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        wxmin, wymin, wxmax, wymax = layout["wall_bounds"]
        top_left, bottom_right = transform([wxmin, wymax]), transform([wxmax, wymin])
        # A centreline lies half a wall thickness inside the exterior wall bound.
        boundary_tolerance = thickness*k*.75 + .5
        sides = [(abs(mid[0]-top_left[0]), (-1., 0.)),
                 (abs(mid[0]-bottom_right[0]), (1., 0.)),
                 (abs(mid[1]-top_left[1]), (0., -1.)),
                 (abs(mid[1]-bottom_right[1]), (0., 1.))]
        distance, exterior = min((item for item in sides if abs(normal[0]*item[1][0]+normal[1]*item[1][1]) > .7), key=lambda item: item[0])
        offset = max(4.5, thickness*k/2+3.5)
        tip = transform(opening["leaf_tip"]) if opening.get("swing_status") == "source_supported" and opening.get("leaf_tip") else None
        leaf_side = ((tip[0]-mid[0])*normal[0]+(tip[1]-mid[1])*normal[1]) if tip else 0
        if distance <= boundary_tolerance:
            sign = 1 if normal[0]*exterior[0]+normal[1]*exterior[1] > 0 else -1
            # An outward swinging door can occupy the same external strip.
            if leaf_side*sign > 0:
                offset = max(offset, abs(leaf_side)+3.5)
        elif abs(leaf_side) > .1:
            sign = -1 if leaf_side > 0 else 1
        else:
            centre = ((top_left[0]+bottom_right[0])/2, (top_left[1]+bottom_right[1])/2)
            sign = 1 if (mid[0]-centre[0])*normal[0]+(mid[1]-centre[1])*normal[1] >= 0 else -1
        return sign*offset

    polygons = model.get("wall_polygons", [])
    for polygon in polygons:
        rings = [polygon.get("exterior", [])] + polygon.get("holes", [])
        converted = [list(map(transform, ring)) for ring in rings if len(ring) >= 3]
        if converted:
            primitives.append({"kind": "polygon", "rings": converted, "layer": "WALL", "fill": "#111111", "width": .15})
    if not polygons:
        for axis in model.get("wall_axes", []):
            points = axis.get("points", [])
            for a, b in zip(points, points[1:]):
                line(transform(a), transform(b), "WALL", max(.25, float(axis.get("thickness", 0))*k))

    for item in model.get("furniture", []):
        for polyline in item.get("polylines", []):
            for a, b in zip(polyline, polyline[1:]):
                line(transform(a), transform(b), "FURNITURE", .15, color="#777777")

    for opening in model.get("openings", []):
        a, b = _point(opening["start"]), _point(opening["end"])
        length = _distance(a, b)
        if length <= 1e-9:
            warnings.append(f"Opening {opening.get('id')} has zero length and was not drawn.")
            continue
        layer = "WINDOW" if opening.get("type") == "window" else "DOOR"
        ap, bp = transform(a), transform(b)
        ux, uy = (b[0]-a[0])/length, (b[1]-a[1])/length
        thickness = max(0.0, float(opening.get("thickness", 0)))
        if layer == "WINDOW":
            for offset in (-thickness*.3, thickness*.3):
                line(transform([a[0]-uy*offset, a[1]+ux*offset]), transform([b[0]-uy*offset, b[1]+ux*offset]), layer, .23)
            line(transform([a[0]+uy*thickness*.3, a[1]-ux*thickness*.3]), transform([a[0]-uy*thickness*.3, a[1]+ux*thickness*.3]), layer, .18)
            line(transform([b[0]+uy*thickness*.3, b[1]-ux*thickness*.3]), transform([b[0]-uy*thickness*.3, b[1]+ux*thickness*.3]), layer, .18)
        else:
            supported = opening.get("swing_status") == "source_supported" and opening.get("hinge") is not None and opening.get("leaf_tip") is not None
            door_type = opening.get("door_type", "unknown")
            if supported:
                hinge, tip = _point(opening["hinge"]), _point(opening["leaf_tip"])
                supported = door_type in {"single", "double", "sliding"} and _distance(hinge, tip) > 1e-9
                if supported and door_type == "single":
                    latch = _point(opening["closed_tip"]) if opening.get("closed_tip") is not None else b if _distance(hinge, a) <= _distance(hinge, b) else a
                    radius = _distance(hinge, latch)
                    tolerance = max(length*.08, 1e-8)
                    supported = min(_distance(hinge, a), _distance(hinge, b)) <= tolerance and abs(_distance(hinge, tip)-radius) <= tolerance
            if supported:
                line(transform(hinge), transform(tip), layer, .25)
                if door_type == "single":
                    start_angle = math.degrees(math.atan2(latch[1]-hinge[1], latch[0]-hinge[0]))
                    end_angle = math.degrees(math.atan2(tip[1]-hinge[1], tip[0]-hinge[0]))
                    sweep = (end_angle-start_angle+180) % 360-180
                    if abs(sweep) > .1:
                        primitives.append({"kind": "arc", "center": transform(hinge), "radius": radius*k,
                                           "start": start_angle, "sweep": sweep, "layer": layer, "width": .18})
                else:
                    warnings.append(f"Door {opening.get('id')}: {door_type} door shown as source-supported leaf line only; no swing arc or additional leaf was inferred.")
            else:
                line(ap, bp, layer, .23, dash=True)
                unresolved.append(str(opening.get("id", "door")))
        if _scaled(model):
            # Clear width comes from endpoint geometry; a distinct verified value
            # may be supplied explicitly, never silently substituted with a guess.
            verified = opening.get("verified_width")
            value = float(verified) if verified is not None else length
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"Opening {opening.get('id')} has an invalid verified width.")
            dimension(ap, bp, opening_dimension_offset(opening, ap, bp, thickness), _dimension_text(value, _estimated(model)), str(opening.get("id")), True)

    if _scaled(model):
        wxmin, wymin, wxmax, wymax = layout["wall_bounds"]
        dimension(transform([wxmin, wymax]), transform([wxmax, wymax]), -12, _dimension_text(wxmax-wxmin, _estimated(model)), "overall_width")
        dimension(transform([wxmin, wymin]), transform([wxmin, wymax]), -12, _dimension_text(wymax-wymin, _estimated(model)), "overall_height")
    present_layers = {primitive["layer"] for primitive in primitives}
    decorations_start = len(primitives)
    text([12, 15], title, 4.5, "start")
    label = layout["scale"]["label"]
    text([page_w-12, 15], f"{paper.upper()} / {label}" + (" / Dimensions: mm" if _scaled(model) else " / Scale calibration required"), 2.7, "end")
    text([12, page_h-23], "Legend", 3, "start")
    legend_items = [(layer, name) for layer, name in (("WALL", "Wall"), ("WINDOW", "Window"), ("DOOR", "Door"), ("FURNITURE", "Furniture"))
                    if layer in present_layers]
    for i, (layer, name) in enumerate(legend_items):
        x = 12+i*49
        line([x, page_h-16], [x+10, page_h-16], layer, 1.4 if layer == "WALL" else .25,
             color="#777777" if layer == "FURNITURE" else "#111111")
        if layer == "WINDOW":
            line([x, page_h-17], [x+10, page_h-17], layer, .2)
        text([x+13, page_h-15], name, 2.5, "start")
    if unresolved:
        warnings.append(f"Door swing unresolved: {', '.join(unresolved)}; dashed openings were drawn without invented arcs.")
        text([12, page_h-7], f"Dashed door openings: swing unverified ({len(unresolved)})", 2.4, "start")
    if _scaled(model):
        # A graphic scale complements the numeric scale and survives print checks.
        bar_m = 10 ** math.floor(math.log10(35/k))
        for multiplier in (5, 2, 1):
            if bar_m*multiplier*k <= 35:
                bar_m *= multiplier
                break
        x, y = page_w-54, page_h-15
        line([x, y], [x+bar_m*k, y], "DIMENSION", .4)
        line([x, y-1.5], [x, y+1.5], "DIMENSION", .3)
        line([x+bar_m*k, y-1.5], [x+bar_m*k, y+1.5], "DIMENSION", .3)
        text([x, y+5], "0", 2.5)
        text([x+bar_m*k, y+5], ("≈" if _estimated(model) else "") + f"{_fmt(bar_m)} m", 2.5)
        note = "Estimated dimensions; not surveyed. Verify on site." if _estimated(model) else "Dimensions from calibration; verify on site."
        text([page_w-12, page_h-7], note, 2.4, "end")
    if skipped_dimensions:
        warnings.append(f"Omitted overlapping opening dimension labels: {', '.join(skipped_dimensions)}.")
    for primitive in primitives[decorations_start:]:
        primitive["paper_only"] = True
    layout.update({"warnings": warnings, "unresolved_doors": unresolved,
                   "omitted_opening_dimensions": skipped_dimensions, "font_family": FONT_FAMILY,
                   "title": title, "units": model["units"]})
    return layout, primitives


def _svg(layout: dict[str, Any], primitives: list[dict[str, Any]]) -> str:
    w, h = layout["physical_size_mm"]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{_fmt(w)}mm" height="{_fmt(h)}mm" viewBox="0 0 {_fmt(w)} {_fmt(h)}">',
             f'<title>{html.escape(layout["title"])}</title>', '<rect width="100%" height="100%" fill="white"/>']
    for layer in LAYERS:
        parts.append(f'<g id="{layer}" data-layer="{layer}" font-family="{FONT_FAMILY}" fill="none" stroke="#111111" stroke-linejoin="miter">')
        for p in sorted((p for p in primitives if p["layer"] == layer), key=lambda p: p["kind"] == "text"):
            kind = p["kind"]
            if kind == "line":
                dash = ' stroke-dasharray="1.5 1"' if p.get("dash") else ""
                parts.append(f'<path d="M {_fmt(p["a"][0])},{_fmt(p["a"][1])} L {_fmt(p["b"][0])},{_fmt(p["b"][1])}" stroke="{p["color"]}" stroke-width="{_fmt(p["width"])}"{dash}/>')
            elif kind == "polygon":
                d = " ".join("M " + " L ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in ring) + " Z" for ring in p["rings"])
                parts.append(f'<path d="{d}" fill="{p["fill"]}" fill-rule="evenodd" stroke="none"/>')
            elif kind == "arc":
                cx, cy = p["center"]
                r, a, b = p["radius"], math.radians(p["start"]), math.radians(p["start"]+p["sweep"])
                d = f'M {_fmt(cx+r*math.cos(a))},{_fmt(cy-r*math.sin(a))} A {_fmt(r)},{_fmt(r)} 0 0 {0 if p["sweep"] > 0 else 1} {_fmt(cx+r*math.cos(b))},{_fmt(cy-r*math.sin(b))}'
                parts.append(f'<path d="{d}" stroke-width="{_fmt(p["width"])}"/>')
            else:
                x, y = p["at"]
                rotation = f' transform="rotate({_fmt(p["angle"])} {_fmt(x)} {_fmt(y)})"' if p.get("angle") else ""
                if p.get("background"):
                    left, top, width, height = _text_box(p)
                    parts.append(f'<rect x="{_fmt(x+left)}" y="{_fmt(y+top)}" width="{_fmt(width)}" height="{_fmt(height)}" fill="white" stroke="none" data-dimension-background="true"{rotation}/>')
                parts.append(f'<text x="{_fmt(x)}" y="{_fmt(y)}" font-size="{_fmt(p["size"])}" text-anchor="{p["anchor"]}" fill="#111111" stroke="none"{rotation}>{html.escape(p["text"])}</text>')
        parts.append('</g>')
    parts.append('</svg>')
    return "\n".join(parts)


def write_svg(model: dict[str, Any], path: str | Path, *, paper: str = "A3", scale_denominator: float = 100, title: str = "Floor plan") -> dict[str, Any]:
    layout, primitives = _scene(model, paper, scale_denominator, title)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_svg(layout, primitives), encoding="utf-8")
    return layout


def _pdf_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for candidate in (Path("C:/Windows/Fonts/Deng.ttf"), Path("C:/Windows/Fonts/ARIALUNI.ttf"), Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        if candidate.exists():
            name = "FloorplanSans"
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(candidate)))
            return name
    return "Helvetica"


def write_pdf(model: dict[str, Any], path: str | Path, *, paper: str = "A3", scale_denominator: float = 100, title: str = "Floor plan") -> dict[str, Any]:
    if not _scaled(model):
        raise ValueError("Metric scale calibration or an explicitly authorized labelled estimate is required before generating a scaled print PDF.")
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    layout, primitives = _scene(model, paper, scale_denominator, title)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = layout["physical_size_mm"]
    c = canvas.Canvas(str(path), pagesize=(w*PT_PER_MM, h*PT_PER_MM), pageCompression=1)
    c.setTitle(title)
    c.setAuthor("")
    c.scale(PT_PER_MM, PT_PER_MM)
    c.setFillColor(HexColor("#FFFFFF"))
    c.rect(0, 0, w, h, fill=1, stroke=0)
    font = _pdf_font()
    for layer in LAYERS:
        for p in sorted((p for p in primitives if p["layer"] == layer), key=lambda p: p["kind"] == "text"):
            c.saveState()
            c.setStrokeColor(HexColor(p.get("color", "#111111")))
            c.setFillColor(HexColor(p.get("fill", p.get("color", "#111111"))))
            c.setLineWidth(p.get("width", .2))
            if p.get("dash"):
                c.setDash(1.5, 1)
            if p["kind"] == "line":
                c.line(p["a"][0], h-p["a"][1], p["b"][0], h-p["b"][1])
            elif p["kind"] == "polygon":
                q = c.beginPath()
                for ring in p["rings"]:
                    q.moveTo(ring[0][0], h-ring[0][1])
                    for x, y in ring[1:]:
                        q.lineTo(x, h-y)
                    q.close()
                c.drawPath(q, stroke=0, fill=1, fillMode=0)
            elif p["kind"] == "arc":
                cx, cy, r = p["center"][0], h-p["center"][1], p["radius"]
                c.arc(cx-r, cy-r, cx+r, cy+r, startAng=p["start"], extent=p["sweep"])
            else:
                c.setFont(font, p["size"])
                c.translate(p["at"][0], h-p["at"][1])
                c.rotate(-p.get("angle", 0))
                if p.get("background"):
                    left, top, width, height = _text_box(p)
                    c.setFillColor(HexColor("#FFFFFF"))
                    c.rect(left, -top-height, width, height, fill=1, stroke=0)
                    c.setFillColor(HexColor(p.get("color", "#111111")))
                draw = c.drawString if p["anchor"] == "start" else c.drawRightString if p["anchor"] == "end" else c.drawCentredString
                draw(0, 0, p["text"])
            c.restoreState()
    c.showPage()
    c.save()
    return layout


def write_dxf(model: dict[str, Any], path: str | Path, *, paper: str = "A3", scale_denominator: float = 100, title: str = "Floor plan") -> dict[str, Any]:
    import ezdxf
    layout, primitives = _scene(model, paper, scale_denominator, title, allow_overflow=True)
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6 if _scaled(model) else 0
    doc.header["$MEASUREMENT"] = 1
    if "DASHED" not in doc.linetypes:
        doc.linetypes.new("DASHED", dxfattribs={"description": "Unverified door opening", "pattern": [.25, .15, -.1]})
    for layer in LAYERS:
        doc.layers.new(layer, dxfattribs={"color": 8 if layer == "FURNITURE" else 7})
    doc.layers.new("WALL_BASELINE", dxfattribs={"color": 1, "lineweight": 9}).off()
    doc.appids.new("BPS_VECTOR")
    doc.styles.new("PLAN_SANS", dxfattribs={"font": "Deng.ttf" if Path("C:/Windows/Fonts/Deng.ttf").exists() else "arial.ttf"})
    msp = doc.modelspace()
    for axis in model.get("wall_axes", []):
        points = [_point(p) for p in axis.get("points", [])]
        if len(points) < 2:
            continue
        entity = msp.add_lwpolyline(points, dxfattribs={"layer": "WALL_BASELINE"})
        entity.set_xdata("BPS_VECTOR", [(1000, str(axis.get("id", ""))[:255]),
                                         (1000, str(axis.get("wall_class", "unclassified"))[:255]),
                                         (1040, float(axis.get("thickness", 0))),
                                         (1000, str(layout["scale"]["status"]))])
    k = layout["paper_mm_per_model_unit"]
    ox, oy = layout["origin_paper_mm"]
    xmin, _, _, ymax = layout["drawing_bounds"]

    def inverse(p: Any) -> tuple[float, float]:
        return xmin+(p[0]-ox)/k, ymax-(p[1]-oy)/k

    # DXF contains model geometry and dimension linework, not page furniture.
    for p in sorted(primitives, key=lambda p: p["kind"] == "text"):
        layer = p["layer"]
        # Explicitly exclude page furniture, never clip physical model geometry.
        if p.get("paper_only"):
            continue
        attrs: dict[str, Any] = {"layer": layer}
        if p.get("dash"):
            attrs["linetype"] = "DASHED"
            attrs["ltscale"] = 10/k
        if p["kind"] == "line":
            msp.add_line(inverse(p["a"]), inverse(p["b"]), dxfattribs=attrs)
        elif p["kind"] == "polygon":
            hatch = msp.add_hatch(color=7, dxfattribs={"layer": layer})
            for index, ring in enumerate(p["rings"]):
                coordinates = [inverse(point) for point in ring]
                msp.add_lwpolyline(coordinates, close=True, dxfattribs=attrs)
                hatch.paths.add_polyline_path(coordinates, is_closed=True, flags=1 if index == 0 else 0)
        elif p["kind"] == "arc":
            a, b = p["start"], p["start"]+p["sweep"]
            if p["sweep"] < 0:
                a, b = b, a
            msp.add_arc(inverse(p["center"]), p["radius"]/k, a % 360, b % 360, dxfattribs=attrs)
        else:
            from ezdxf.enums import TextEntityAlignment
            alignment = {"start": TextEntityAlignment.LEFT, "middle": TextEntityAlignment.CENTER, "end": TextEntityAlignment.RIGHT}[p["anchor"]]
            msp.add_text(p["text"], dxfattribs={"layer": "DIMENSION", "height": p["size"]/k, "style": "PLAN_SANS", "rotation": -p.get("angle", 0)}).set_placement(inverse(p["at"]), align=alignment)
    # Named print layout records true paper dimensions without scaling model units.
    sheet = doc.layouts.get("Layout1")
    sheet.page_setup(size=tuple(layout["physical_size_mm"]), margins=(0, 0, 0, 0), units="mm")
    bx0, by0, bx1, by1 = layout["drawing_bounds"]
    doc.set_modelspace_vport(height=(by1-by0)*1.25, center=((bx0+bx1)/2, (by0+by1)/2))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(path)
    return layout


def export_artifacts(model: dict[str, Any], out_dir: str | Path, *, paper: str = "A3", scale_denominator: float = 100, title: str = "Floor plan") -> dict[str, Any]:
    """Write SVG/DXF and, only for metric models, vector print PDF plus report."""
    layout, _ = _scene(model, paper, scale_denominator, title)  # Fail before writes on sheet overflow.
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    kwargs = {"paper": paper, "scale_denominator": scale_denominator, "title": title}
    paths = {"svg": out / "plan.svg", "dxf": out / "plan.dxf"}
    write_svg(model, paths["svg"], **kwargs)
    write_dxf(model, paths["dxf"], **kwargs)
    if _scaled(model):
        paths["pdf"] = out / "plan.pdf"
        write_pdf(model, paths["pdf"], **kwargs)
    else:
        layout["warnings"].append("Print PDF was not generated: metric scale calibration is required.")
    report = {**layout, "artifacts": {name: str(path.resolve()) for name, path in paths.items()},
              "pdf_generated": _scaled(model), "dxf_insunits": 6 if _scaled(model) else 0,
              "dimension_units": "mm" if _scaled(model) else None,
              "wall_baseline_layer": {"name": "WALL_BASELINE", "visible": False,
                                      "count": len(model.get("wall_axes", []))}}
    report_path = out / "export_report.json"
    report["artifacts"]["export_report"] = str(report_path.resolve())
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
