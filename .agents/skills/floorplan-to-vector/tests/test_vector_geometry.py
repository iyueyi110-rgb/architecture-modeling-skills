"""Topology, evidence, dimensional integrity, and actual mesh-void regression tests."""
import copy
import json
import math
from collections import Counter

import pytest
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from vector_engine.geometry import build_vector_model, export_obj


def wall(wall_id, start, end, thickness=8, **kwargs):
    return {"id": wall_id, "start_px": start, "end_px": end, "thickness_px": thickness, **kwargs}


def plan(walls, doors=None, windows=None, calibrated=False):
    result = {"image_size_px": [500, 400], "walls": walls, "doors": doors or [], "windows": windows or []}
    if calibrated:
        result["scale"] = {"method": "explicit_meters_per_px", "meters_per_px": 0.01}
    return result


def polygons(model):
    return unary_union([Polygon(row["exterior"], row["holes"]) for row in model["wall_polygons"]])


def test_l_and_t_junctions_keep_terminal_directions_and_node_connections():
    source = plan([wall("h", [20, 100], [200, 100]),
                   wall("l", [202, 102], [202, 230]),
                   wall("t", [100, 25], [100, 98])])
    original = copy.deepcopy(source)
    model = build_vector_model(source, snap_tolerance_px=3)
    axes = {axis["id"]: axis for axis in model["wall_axes"]}
    assert axes["h"]["points"] == [[20, 300], [100, 300], [202, 300]]
    assert axes["l"]["points"][0] == [202, 300]
    assert axes["t"]["points"][-1] == [100, 300]
    assert len(model["wall_polygons"]) == 1
    assert model["qa"]["snapped_endpoints"] == 3
    assert model["qa"]["intersection_nodes_added"] == 1
    assert source == original


def test_equal_thickness_l_corner_has_full_miter_without_extending_free_ends(tmp_path):
    source = plan([wall("horizontal", [20, 100], [200, 100], 20),
                   wall("vertical", [200, 100], [200, 250], 20)], calibrated=True)
    model = build_vector_model(source, snap_tolerance_px=0)
    actual = polygons(model)
    expected = LineString([[0.2, 3.0], [2.0, 3.0], [2.0, 1.5]]).buffer(0.1, cap_style=2, join_style=2)
    assert actual.area == pytest.approx(0.66)
    assert actual.symmetric_difference(expected).area < 1e-10
    # The former missing 10 x 10 pixel exterior corner is now wholly filled.
    assert actual.covers(Polygon([[2.0, 3.0], [2.1, 3.0], [2.1, 3.1], [2.0, 3.1]]))
    assert actual.bounds == pytest.approx((0.2, 1.5, 2.1, 3.1))
    assert model["wall_axes"][0]["points"][0] == [0.2, 3.0]
    report = export_obj(model, tmp_path / "miter.obj")
    assert report["wall_volume_m3"] == pytest.approx(actual.area * 2.8)
    assert report["wall_shell_non_manifold_edges"] == 0


def test_equal_thickness_oblique_corner_matches_continuous_miter_and_mixed_width_stays_conservative():
    source = plan([wall("diagonal", [40, 40], [200, 200], 12),
                   wall("horizontal", [200, 200], [350, 200], 12)])
    model = build_vector_model(source, snap_tolerance_px=0)
    expected = LineString([[40, 360], [200, 200], [350, 200]]).buffer(6, cap_style=2, join_style=2)
    assert polygons(model).symmetric_difference(expected).area < 1e-5
    # Exterior miter extends only locally at the joint, never along a free end.
    assert model["wall_axes"][0]["points"] == [[40, 360], [200, 200]]
    assert model["wall_axes"][1]["points"] == [[200, 200], [350, 200]]
    source["walls"][1]["thickness_px"] = 20
    mixed = build_vector_model(source, snap_tolerance_px=0)
    conservative = unary_union([LineString([[40, 360], [200, 200]]).buffer(6, cap_style=2, join_style=2),
                                LineString([[200, 200], [350, 200]]).buffer(10, cap_style=2, join_style=2)])
    assert polygons(mixed).symmetric_difference(conservative).area < 1e-5


def test_diagonal_opening_is_projected_and_cut_without_orthogonalizing():
    source = plan([wall("slope", [30, 30], [230, 230], 10)],
                  doors=[{"id": "d", "center_px": [130, 130], "width_px": 40, "wall_id": "slope"}])
    model = build_vector_model(source)
    opening = model["openings"][0]
    assert opening["width"] == pytest.approx(40)
    assert abs(opening["end"][0] - opening["start"][0]) == pytest.approx(40 / math.sqrt(2))
    assert opening["start"][0] + opening["start"][1] == pytest.approx(400)
    assert not polygons(model).covers(Point(130, 270))
    assert len(model["wall_polygons"]) == 2
    assert opening["hinge"] is None
    assert opening["leaf_tip"] is None
    assert opening["door_type"] == "unknown"
    assert opening["swing_status"] == "unresolved"


def test_door_leaf_requires_confidence_evidence_and_plausible_geometry():
    source = plan([wall("w", [20, 100], [250, 100])],
                  doors=[{"id": "d", "center_px": [100, 100], "width_px": 40, "wall_id": "w"}], calibrated=True)
    hint = {"opening_id": "d", "door_type": "single", "hinge_px": [80, 100],
            "leaf_tip_px": [80, 60], "confidence": 0.93, "evidence": "Visible hinge and leaf in the source plan"}
    good = build_vector_model(source, {"doors": [hint]})["openings"][0]
    assert good["swing_status"] == "source_supported"
    assert good["hinge"] == [0.8, 3.0]
    assert good["leaf_tip"] == [0.8, 3.4]
    for change in ({"confidence": 0.74}, {"evidence": ""}, {"leaf_tip_px": [80, 390]}, {"hinge_px": [200, 100]}):
        rejected = build_vector_model(source, {"doors": [{**hint, **change}]})["openings"][0]
        assert rejected["swing_status"] == "unresolved"
        assert rejected["hinge"] is None and rejected["leaf_tip"] is None


@pytest.mark.parametrize("scale", [
    {"method": "target_width_m", "meters_per_px": 0.03, "target_width_m": 30},
    {"method": "default_0_03_m_per_px", "meters_per_px": 0.03},
    {"status": "calibrated", "meters_per_px": 0.03},
    {"method": "user_two_points", "meters_per_px": 0.03},
    {"method": "two_color_markers", "meters_per_px": float("nan")},
])
def test_assumed_missing_or_unverified_scale_cannot_produce_metres_or_obj(scale, tmp_path):
    source = plan([wall("w", [20, 100], [250, 100])])
    source["scale"] = scale
    model = build_vector_model(source)
    assert model["units"] == "px"
    assert model["meters_per_px"] is None
    json.dumps(model, allow_nan=False)
    with pytest.raises(ValueError, match="Calibrate"):
        export_obj(model, tmp_path / "rejected.obj")
    assert not (tmp_path / "rejected.obj").exists()


def test_two_point_user_calibration_and_inverse_scale():
    source = plan([wall("w", [20, 100], [250, 100])])
    source["scale"] = {"method": "user_two_points", "meters_per_px": 0.01, "px_per_meter": 100,
                       "calibration": {"start_px": [20, 100], "end_px": [120, 100],
                                       "distance_mm": 1000, "source": "user_confirmed"}}
    model = build_vector_model(source)
    assert model["units"] == "m"
    assert model["scale"]["status"] == "calibrated"
    assert model["wall_axes"][0]["points"] == [[0.2, 3], [2.5, 3]]
    source["scale"] = {"method": "px_per_meter", "px_per_meter": 100}
    assert build_vector_model(source)["meters_per_px"] == 0.01
    source["scale"]["meters_per_px"] = 0.1
    assert build_vector_model(source)["units"] == "px"


def test_colour_marker_scale_requires_numerically_consistent_distance_evidence():
    source = plan([wall("w", [20, 100], [250, 100])])
    source["scale"] = {"method": "two_color_markers", "meters_per_px": 0.01}
    assert build_vector_model(source)["units"] == "px"
    source["scale"]["calibration"] = {"status": "calibrated", "method": "two_color_markers",
                                       "distance_mm": 1000, "distance_px": 100}
    assert build_vector_model(source)["units"] == "m"
    source["scale"]["calibration"]["distance_mm"] = 10000
    assert build_vector_model(source)["units"] == "px"


def test_hint_coordinates_cannot_silently_use_a_different_image_resolution():
    with pytest.raises(ValueError, match="must match"):
        build_vector_model(plan([wall("w", [20, 100], [250, 100])]), {"image_size_px": [1000, 800]})


def test_drawing_bounds_include_furniture_but_wall_dimensions_do_not():
    source = plan([wall("w", [20, 100], [250, 100], 10)], calibrated=True)
    model = build_vector_model(source, {"furniture": [{"id": "external", "polylines_px": [[[350, 200], [400, 250]]]}]})
    assert model["wall_bounds"] == [0.2, 2.95, 2.5, 3.05]
    assert model["bounds"] == [0.2, 1.5, 4.0, 3.05]


def test_nonfinite_oversized_remote_and_duplicate_geometry_are_reported():
    source = plan([wall("w", [20, 100], [250, 100]), wall("duplicate", [250, 100], [20, 100]),
                   wall("invalid", [float("nan"), 100], [250, 100]),
                   wall("thick", [20, 100], [250, 100], thickness=1000)],
                  doors=[{"id": "remote", "center_px": [100, 300], "width_px": 40, "wall_id": "w"},
                         {"id": "giant", "center_px": [100, 100], "width_px": 400, "wall_id": "w"}])
    hints = {"furniture": [{"id": "chair", "label": "Chair", "confidence": 0.9,
                            "evidence": "Source outline", "polylines_px": [
                                [[50, 200], [70, 200], [70, 220]],
                                [[70, 220], [70, 200], [50, 200]],
                                [[20, 20], [float("inf"), 20]]]}]}
    model = build_vector_model(source, hints)
    assert len(model["wall_axes"]) == 1
    assert model["openings"] == []
    assert model["furniture"][0]["polylines"] == [[[50, 200], [70, 200], [70, 180]]]
    assert model["qa"]["duplicate_walls_removed"] == 1
    assert model["qa"]["rejected_walls"] == 2
    assert model["qa"]["rejected_openings"] == 2
    assert model["qa"]["duplicate_furniture_lines_removed"] == 1
    assert model["qa"]["rejected_furniture_lines"] == 1
    json.dumps(model, allow_nan=False)


def test_parallel_nearby_axes_are_not_snapped_sideways():
    source = plan([wall("a", [20, 100], [200, 100], 4), wall("b", [20, 103], [200, 103], 4)])
    model = build_vector_model(source, snap_tolerance_px=4)
    assert model["qa"]["snapped_endpoints"] == 0
    assert model["wall_axes"][0]["points"] == [[20, 300], [200, 300]]
    assert model["wall_axes"][1]["points"] == [[20, 297], [200, 297]]


def test_explicit_wall_classes_override_sampling_noise_without_changing_axes():
    source = plan([wall("a", [20, 100], [120, 100], 5.2, wall_class="partition"),
                   wall("b", [120, 100], [250, 100], 7.3, wall_class="partition"),
                   wall("c", [20, 200], [250, 200], 9.2, wall_class="party")])
    source["wall_classes"] = {"partition": {"thickness_px": 6, "evidence": "Sampled hatch"},
                              "party": {"thickness_px": 10, "estimated": True}}
    original = copy.deepcopy(source)
    model = build_vector_model(source, {"normalize_wall_thickness": False}, snap_tolerance_px=0)
    assert [w["thickness"] for w in model["wall_axes"]] == [6, 6, 10]
    assert [w["source_thickness_px"] for w in model["wall_axes"]] == [5.2, 7.3, 9.2]
    assert model["qa"]["normalized_wall_thicknesses"] == 3
    assert polygons(model).intersection(LineString([[70, 290], [70, 310]])).length == pytest.approx(6)
    assert polygons(model).intersection(LineString([[180, 290], [180, 310]])).length == pytest.approx(6)
    assert source == original
    overridden = build_vector_model(source, {"wall_classes": {"party": {"thickness_px": 12}},
                                             "wall_assignments": {"b": "party"}})
    assert [w["thickness"] for w in overridden["wall_axes"]] == [6, 12, 12]
    with pytest.raises(ValueError, match="thickness_px"):
        build_vector_model(source, {"wall_classes": {"partition": {"thickness_px": float("nan")}}})


def test_default_thickness_families_bound_whole_span_and_can_be_disabled():
    source = plan([wall(str(i), [20, 30 + i * 40], [250, 30 + i * 40], width)
                   for i, width in enumerate([6, 6.8, 7.7, 8.4, 16])])
    model = build_vector_model(source, snap_tolerance_px=0)
    assert [w["thickness"] for w in model["wall_axes"]] == pytest.approx([6.4, 6.4, 8.05, 8.05, 16])
    assert all(w["wall_class"] is None for w in model["wall_axes"])
    for family in model["qa"]["thickness_families"]:
        assert family["source_max_px"] - family["source_min_px"] <= max(1, family["thickness_px"] * .1)
    source["geometry_options"] = {"normalize_wall_thickness": False}
    unchanged = build_vector_model(source, snap_tolerance_px=0)
    assert [w["thickness"] for w in unchanged["wall_axes"]] == [6, 6.8, 7.7, 8.4, 16]
    assert unchanged["qa"]["normalized_wall_thicknesses"] == 0


def test_bathroom_door_leaf_arc_and_cut_share_the_same_grouped_wall_datum():
    # A synthetic source hinge is 3 px above the rebuilt partition axis.
    # Keeping it independently leaves a leaf/jamb mismatch.
    source = {"image_size_px": [500, 400],
              "walls": [wall("bath", [70, 200], [230, 200], 8, wall_class="partition")],
              "wall_classes": {"partition": {"thickness_px": 6}},
              "doors": [{"id": "synthetic_door", "center_px": [172, 200], "width_px": 44, "wall_id": "bath"}]}
    hint = {"opening_id": "synthetic_door", "door_type": "single", "hinge_px": [194, 197],
            "closed_tip_px": [150, 197], "leaf_tip_px": [155, 218], "confidence": .95,
            "evidence": "Visible source hinge, diagonal leaf and swing arc"}
    model = build_vector_model(source, {"doors": [hint]})
    door = model["openings"][0]
    assert door["hinge"] == door["end"] == [194, 200]
    assert door["closed_tip"] == door["start"] == [150, 200]
    assert math.dist(door["hinge"], door["leaf_tip"]) == pytest.approx(door["width"])
    assert math.dist(door["hinge"], door["closed_tip"]) == pytest.approx(door["width"])
    assert door["jamb_status"] == "connected" and door["jamb_distances"] == [0, 0]
    assert all(polygons(model).distance(Point(door[key])) == 0 for key in ("hinge", "closed_tip"))
    assert model["qa"]["aligned_door_geometries"] == 1
    assert hint["hinge_px"] == [194, 197]
    # A missing source wall end cannot be repaired by inventing a tiny wall.
    source["walls"][0]["start_px"] = [150, 200]
    unconnected = build_vector_model(source, {"doors": [hint]})
    assert unconnected["openings"][0]["swing_status"] == "unresolved"
    assert unconnected["openings"][0]["hinge"] is None
    assert unconnected["qa"]["jamb_connection_failures"] == 1


def test_door_alignment_rejects_inconsistent_source_closed_tip():
    source = plan([wall("w", [20, 100], [250, 100], 6)],
                  doors=[{"id": "d", "center_px": [100, 100], "width_px": 40, "wall_id": "w"}])
    hint = {"opening_id": "d", "door_type": "single", "hinge_px": [80, 100],
            "leaf_tip_px": [80, 60], "closed_tip_px": [145, 100],
            "confidence": .95, "evidence": "Source leaf"}
    door = build_vector_model(source, {"doors": [hint]})["openings"][0]
    assert door["swing_status"] == "unresolved" and door["closed_tip"] is None


def test_source_gap_preserves_short_door_jamb_and_real_cupboard_front():
    source = plan([wall("jamb", [200, 179], [200, 187], 6),
                   wall("closet", [200, 184], [250, 184], 6)])
    hints = {"protected_gaps": [{"start_px": [200, 140], "end_px": [200, 179],
                                  "evidence": "Source doorway ends at the short jamb"}]}
    model = build_vector_model(source, hints)
    jamb = model["wall_axes"][0]
    assert jamb["points"][0] == [200, 221]
    assert model["qa"]["protected_gap_count"] == 1
    assert polygons(model).covers(Point(200, 221))
    # Recognized door limits receive the same protection without a separate
    # caller-supplied gap list; the short jamb must not retreat 179 -> 184.
    source["walls"].insert(0, wall("host", [200, 50], [200, 230], 6))
    source["doors"] = [{"id": "d", "wall_id": "host", "center_px": [200, 159.5], "width_px": 39}]
    automatic = build_vector_model(source)
    assert next(w for w in automatic["wall_axes"] if w["id"] == "jamb")["points"][0] == [200, 221]
    assert automatic["qa"]["protected_gap_count"] == 1
    source = plan([wall("left", [20, 100], [100, 100], 6),
                   wall("right", [104, 100], [200, 100], 6)])
    protected = build_vector_model(source, {"protected_gaps": [
        {"start_px": [100, 100], "end_px": [104, 100], "evidence": "Visible open cupboard front"}]})
    assert protected["qa"]["snapped_endpoints"] == 0
    assert not polygons(protected).covers(Point(102, 300))


def test_synthetic_semantic_rectangle_skeleton_retreat_joins_all_four_corners():
    # Extract output from a generated 800 x 600 rectangular semantic image:
    # simplification retreats the upper corner axes by 7--10 px on 12 px walls.
    source = {"image_size_px": [800, 600], "walls": [
        wall("w1", [114, 105], [400, 105], 12),
        wall("w2", [400, 105], [687, 105], 12),
        wall("w3", [106, 494], [400, 494], 12),
        wall("w4", [400, 494], [693, 494], 12),
        wall("w5", [105, 115], [105, 493], 12),
        wall("w6", [400, 106], [400, 493], 12),
        wall("w7", [694, 113], [694, 493], 12)],
        "doors": [{"id": "d1", "wall_id": "w6", "center_px": [400, 320], "width_px": 61}],
        "windows": [{"id": "win1", "wall_id": "w1", "center_px": [235, 105.5], "width_px": 111}]}
    model = build_vector_model(source)
    axes = {axis["id"]: axis for axis in model["wall_axes"]}
    assert model["qa"]["snap_tolerance_px"] == 12
    for horizontal, vertical, corner in [
        ("w1", "w5", [105, 495]), ("w2", "w7", [694, 495]),
        ("w3", "w5", [105, 106]), ("w4", "w7", [694, 106])]:
        assert corner in axes[horizontal]["points"] and corner in axes[vertical]["points"]
        assert polygons(model).covers(Point(*corner))
    assert len(model["wall_polygons"]) == 1
    assert len(model["openings"]) == 2
    assert not polygons(model).covers(Point(400, 280))
    assert not polygons(model).covers(Point(235, 495))
    # A gap larger than wall thickness stays open even on a much larger image.
    separated = {"image_size_px": [2000, 2000], "walls": [
        wall("a", [100, 100], [250, 100], 12),
        wall("b", [270, 100], [450, 100], 12)]}
    assert build_vector_model(separated)["qa"]["snapped_endpoints"] == 0


def test_curved_polyline_is_preserved_and_corner_opening_rejected():
    source = plan([wall("curve", [20, 100], [200, 250], polyline_px=[[20, 100], [100, 100], [150, 150], [200, 250]])],
                  doors=[{"id": "corner", "center_px": [100, 100], "width_px": 60, "wall_id": "curve"}])
    model = build_vector_model(source)
    assert model["wall_axes"][0]["points"] == [[20, 300], [100, 300], [150, 250], [200, 150]]
    assert model["openings"] == []
    assert any("corner/curve" in warning for warning in model["qa"]["warnings"])


def parse_obj(path):
    vertices, groups = [], {}
    group = "default"
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            vertices.append(tuple(float(n) for n in line.split()[1:]))
        elif line.startswith("g "):
            group = line[2:]
        elif line.startswith("f "):
            groups.setdefault(group, []).append(tuple(int(n) - 1 for n in line.split()[1:]))
    return vertices, groups


def mesh_volume(vertices, faces):
    volume = 0
    for face in faces:
        a = vertices[face[0]]
        for i in range(1, len(face) - 1):
            b, c = vertices[face[i]], vertices[face[i + 1]]
            cross = (b[1] * c[2] - b[2] * c[1], b[2] * c[0] - b[0] * c[2], b[0] * c[1] - b[1] * c[0])
            volume += sum(a[j] * cross[j] for j in range(3)) / 6
    return volume


def test_obj_has_watertight_union_true_door_window_voids_and_no_invented_leaf(tmp_path):
    source = plan([wall("h", [20, 100], [420, 100], 20), wall("t", [300, 100], [300, 300], 20)],
                  doors=[{"id": "d", "center_px": [100, 100], "width_px": 80, "wall_id": "h"}],
                  windows=[{"id": "win", "center_px": [220, 100], "width_px": 60, "wall_id": "h"}], calibrated=True)
    model = build_vector_model(source)
    path = tmp_path / "walls.obj"
    report = export_obj(model, path)
    vertices, groups = parse_obj(path)
    base_area = unary_union([LineString(w["points"]).buffer(w["thickness"] / 2, cap_style=2, join_style=2) for w in model["wall_axes"]]).area
    expected_volume = base_area * 2.8 - 0.8 * 0.2 * 2.1 - 0.6 * 0.2 * 1.2
    assert report["wall_volume_m3"] == pytest.approx(expected_volume)
    assert mesh_volume(vertices, groups["wall_shell"]) == pytest.approx(expected_volume, abs=1e-8)
    assert report["wall_shell_non_manifold_edges"] == 0
    assert report["door_leaf_count"] == 0
    assert list(groups) == ["wall_shell"]
    # Actual jamb/sill/head vertices must occur at the aperture boundary heights.
    for point in [(0.6, 2.9, 0), (0.6, 2.9, 2.1), (1.9, 2.9, 0.9), (2.5, 2.9, 2.1)]:
        assert point in vertices


def test_obj_evidenced_leaf_and_source_furniture_linework(tmp_path):
    source = plan([wall("w", [20, 100], [250, 100], 10)],
                  doors=[{"id": "d", "center_px": [100, 100], "width_px": 80, "wall_id": "w"}], calibrated=True)
    hints = {"doors": [{"opening_id": "d", "door_type": "single", "hinge_px": [60, 100],
                        "leaf_tip_px": [60, 20], "confidence": 0.95, "evidence": "Visible source leaf"}],
             "furniture": [{"id": "desk", "label": "Desk", "polylines_px": [[[160, 200], [220, 200], [220, 240]]]}]}
    model = build_vector_model(source, hints)
    path = tmp_path / "supported.obj"
    report = export_obj(model, path)
    assert report["door_leaf_count"] == 1
    assert report["furniture_line_count"] == 1
    text = path.read_text(encoding="utf-8")
    assert "g door_d\n" in text
    assert "g furniture_desk\nl " in text


def test_obj_sloped_intersections_share_nodes_across_height_bands(tmp_path):
    source = plan([wall("slope", [25, 130.25], [460, 115.25], 9.7),
                   wall("diagonal", [50.5, 310.4], [410.5, 35.4], 13.2),
                   wall("vertical", [310, 20], [310, 340], 8.5)],
                  doors=[{"id": "d", "center_px": [100, 127.6637931], "width_px": 38.7, "wall_id": "slope"}],
                  windows=[{"id": "a", "center_px": [360, 118.6982759], "width_px": 48.4, "wall_id": "slope"},
                           {"id": "b", "center_px": [230.5, 172.9], "width_px": 50.1, "wall_id": "diagonal"}], calibrated=True)
    model = build_vector_model(source)
    path = tmp_path / "sloped.obj"
    report = export_obj(model, path, window_sill_m=0.85, window_head_m=2.2, door_head_m=2.05)
    vertices, groups = parse_obj(path)
    assert report["wall_shell_non_manifold_edges"] == 0
    assert report["wall_volume_m3"] == pytest.approx(mesh_volume(vertices, groups["wall_shell"]), abs=1e-7)
    assert report["opening_count"] == 3
