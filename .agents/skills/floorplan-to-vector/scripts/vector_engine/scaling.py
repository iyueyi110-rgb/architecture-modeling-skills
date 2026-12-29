"""Explicit drawing-only estimates, kept distinct from measured calibration."""
from __future__ import annotations

from copy import deepcopy
import math


def apply_estimated_scale(model: dict, meters_per_px: float, *, basis: str, user_authorized: bool = False) -> dict:
    """Return a scaled copy only after the caller records the user's estimate request.

    This does not mark the plan calibrated or authorize energy/engineering use.
    Input must be the engine's uncalibrated, Y-up pixel model.
    """
    if user_authorized is not True:
        raise ValueError("An estimate must be explicitly requested by the user.")
    if model.get("units") != "px":
        raise ValueError("Estimated scale only accepts an uncalibrated pixel model; it cannot replace an existing calibration.")
    if isinstance(meters_per_px, bool):
        raise ValueError("meters_per_px must be finite and positive.")
    factor = float(meters_per_px)
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("meters_per_px must be finite and positive.")
    if not isinstance(basis, str) or not basis.strip():
        raise ValueError("Record the actual basis and uncertainty of the estimate.")
    result = deepcopy(model)
    def point(p):
        return [float(p[0])*factor, float(p[1])*factor]
    for key in ("bounds", "wall_bounds"):
        if result.get(key) is not None:
            result[key] = [float(v)*factor for v in result[key]]
    for wall in result.get("wall_axes", []):
        wall["points"] = [point(p) for p in wall["points"]]
        wall["thickness"] *= factor
    for record in result.get("wall_classes", {}).values():
        if record.get("thickness") is not None:
            record["thickness"] *= factor
    for wall in result.get("wall_polygons", []):
        wall["exterior"] = [point(p) for p in wall["exterior"]]
        wall["holes"] = [[point(p) for p in ring] for ring in wall.get("holes", [])]
    for opening in result.get("openings", []):
        for key in ("start", "end", "hinge", "leaf_tip", "closed_tip"):
            if opening.get(key) is not None:
                opening[key] = point(opening[key])
        for key in ("width", "thickness", "verified_width"):
            if opening.get(key) is not None:
                opening[key] *= factor
        if "jamb_distances" in opening:
            opening["jamb_distances"] = [value * factor if value is not None else None
                                          for value in opening["jamb_distances"]]
    for item in result.get("furniture", []):
        item["polylines"] = [[point(p) for p in line] for line in item.get("polylines", [])]
    result.update(units="m", meters_per_px=factor,
                  scale={"status": "estimated", "calibrated": False, "user_authorized": True,
                         "meters_per_px": factor, "basis": basis.strip(), "method": "user_requested_estimate"})
    qa = result.setdefault("qa", {})
    qa["warnings"] = [warning for warning in qa.get("warnings", [])
                      if not warning.startswith("Scale is not source-calibrated; geometry remains in pixels")]
    qa["warnings"].append("Dimensions are estimated, not surveyed; no engineering calibration was established.")
    return result
