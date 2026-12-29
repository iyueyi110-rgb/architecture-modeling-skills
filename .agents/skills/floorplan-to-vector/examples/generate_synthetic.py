"""Generate an original, MIT-shareable toy plan; no external images or fonts.

The geometry is invented for regression/demo use and represents no real site.
Write only to a new output directory, preserving previous runs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


SIZE = (800, 600)
PALETTE = {"wall": "#7A4A24", "door": "#FFD400", "window": "#006DFF"}


def generate(out: Path) -> None:
    if out.exists():
        raise ValueError("Choose a new output directory; existing examples are never overwritten.")
    walls = [
        {"id": "north", "start_px": [80, 80], "end_px": [720, 80], "thickness_px": 11.6, "wall_class": "perimeter"},
        {"id": "east", "start_px": [720, 80], "end_px": [720, 520], "thickness_px": 12.2, "wall_class": "perimeter"},
        {"id": "south", "start_px": [720, 520], "end_px": [80, 520], "thickness_px": 12.0, "wall_class": "perimeter"},
        {"id": "west", "start_px": [80, 520], "end_px": [80, 80], "thickness_px": 11.8, "wall_class": "perimeter"},
        {"id": "partition", "start_px": [400, 80], "end_px": [400, 520], "thickness_px": 8.2, "wall_class": "partition"},
    ]
    doors = [
        {"id": "entry", "wall_id": "south", "center_px": [220, 520], "width_px": 60},
        {"id": "interior", "wall_id": "partition", "center_px": [400, 310], "width_px": 60},
    ]
    windows = [
        {"id": "north_left", "wall_id": "north", "center_px": [225, 80], "width_px": 110},
        {"id": "north_right", "wall_id": "north", "center_px": [575, 80], "width_px": 110},
        {"id": "east_window", "wall_id": "east", "center_px": [720, 250], "width_px": 80},
    ]
    floorplan = {
        "image_size_px": list(SIZE), "walls": walls, "doors": doors, "windows": windows,
        "wall_classes": {
            "perimeter": {"thickness_px": 12, "evidence": "Known width of this generated toy drawing", "estimated": False},
            "partition": {"thickness_px": 8, "evidence": "Known width of this generated toy drawing", "estimated": False},
        },
        "metadata": {"synthetic": True, "license": "MIT", "description": "Invented two-room example; no actual building or client drawing."},
    }
    hints = {
        "image_size_px": list(SIZE),
        "doors": [
            {"opening_id": "entry", "door_type": "single", "hinge_px": [190, 520],
             "closed_tip_px": [250, 520], "leaf_tip_px": [190, 460], "confidence": 1.0,
             "evidence": "Generated source contains this leaf and quarter-circle arc."},
            {"opening_id": "interior", "door_type": "single", "hinge_px": [400, 280],
             "closed_tip_px": [400, 340], "leaf_tip_px": [460, 280], "confidence": 1.0,
             "evidence": "Generated source contains this leaf and quarter-circle arc."},
        ],
        "furniture": [
            {"id": "table", "label": "Table", "polylines_px": [[[500, 380], [620, 380], [620, 440], [500, 440], [500, 380]]],
             "confidence": 1.0, "evidence": "Original table rectangle drawn by this generator."},
            {"id": "sofa", "label": "Sofa", "polylines_px": [[[140, 180], [280, 180], [280, 220], [140, 220], [140, 180]],
                                                                         [[150, 210], [270, 210]]],
             "confidence": 1.0, "evidence": "Original simplified sofa lines drawn by this generator."},
        ],
    }
    # This chosen toy dimension defines 20 mm per image pixel, not a real survey.
    calibration = {"start_px": [80, 80], "end_px": [720, 80], "distance_mm": 12800}
    wall_image = Image.new("L", SIZE, 0)
    draw = ImageDraw.Draw(wall_image)
    draw.line([(80, 80), (720, 80), (720, 520), (80, 520), (80, 80)], fill=255, width=12, joint="curve")
    draw.line([(400, 80), (400, 520)], fill=255, width=8)
    source = Image.new("RGB", SIZE, "white")
    source.paste("#202020", mask=wall_image)
    semantic = Image.new("RGB", SIZE, "white")
    semantic.paste(PALETTE["wall"], mask=wall_image)
    source_draw = ImageDraw.Draw(source)
    for kind, records in (("door", doors), ("window", windows)):
        for opening in records:
            x, y = opening["center_px"]
            radius = opening["width_px"] / 2
            vertical = opening["wall_id"] in {"east", "partition"}
            rect = (x-8, y-radius, x+8, y+radius) if vertical else (x-radius, y-8, x+radius, y+8)
            source_draw.rectangle(rect, fill="white")
            # The semantic colors replace wall pixels; they must not bulge
            # beyond the wall footprint and bend its recovered skeleton.
            interval = Image.new("L", SIZE, 0)
            ImageDraw.Draw(interval).rectangle(rect, fill=255)
            semantic.paste(PALETTE[kind], mask=ImageChops.multiply(interval, wall_image))
            if kind == "window":
                for offset in (-4, 0, 4):
                    line = [(x+offset, y-radius), (x+offset, y+radius)] if vertical else [(x-radius, y+offset), (x+radius, y+offset)]
                    source_draw.line(line, fill="#202020", width=1)
    for door in hints["doors"]:
        source_draw.line([tuple(door["hinge_px"]), tuple(door["leaf_tip_px"])], fill="#202020", width=2)
    source_draw.arc((130, 460, 250, 580), 270, 360, fill="#202020", width=2)
    source_draw.arc((340, 220, 460, 340), 0, 90, fill="#202020", width=2)
    for item in hints["furniture"]:
        for polyline in item["polylines_px"]:
            source_draw.line([tuple(point) for point in polyline], fill="#424242", width=2)
    source_draw.line([(80, 42), (720, 42)], fill="#333333", width=1)
    for x in (80, 720):
        source_draw.line([(x, 34), (x, 64)], fill="#333333", width=1)
    source_draw.text((315, 22), "12800 mm - synthetic baseline", fill="#333333")
    source_draw.text((80, 560), "SYNTHETIC EXAMPLE - not a real building", fill="#333333")
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("floorplan.json", floorplan), ("hints.json", hints),
                       ("calibration.json", calibration), ("geometry-options.json", {"normalize_wall_thickness": True})):
        (out / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    source.save(out / "source.png")
    semantic.save(out / "semantic.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the generated example.")
    args = parser.parse_args()
    generate(args.out)
    print(f"Generated synthetic inputs in {args.out}")


if __name__ == "__main__":
    main()
