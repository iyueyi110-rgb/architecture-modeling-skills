from __future__ import annotations

import copy
import math
import re
import xml.etree.ElementTree as ET

import ezdxf
import pytest
from pypdf import PdfReader

from vector_engine.exporters import (
    PT_PER_MM, export_artifacts, write_dxf, write_pdf, write_svg,
)


def filled_path_bounds(page):
    """Read native vector path extents with pypdf, without a raster renderer."""
    points, bounds, stack = [], [], []
    matrix = [1, 0, 0, 1, 0, 0]
    def point(x, y):
        return (x * matrix[0] + y * matrix[2] + matrix[4],
                x * matrix[1] + y * matrix[3] + matrix[5])
    for operands, operator in page.get_contents().operations:
        if operator == b"q":
            stack.append(matrix[:])
        elif operator == b"Q":
            matrix = stack.pop()
        elif operator == b"cm":
            a, b, c, d, e, f = map(float, operands)
            A, B, C, D, E, F = matrix
            matrix = [a*A+b*C, a*B+b*D, c*A+d*C, c*B+d*D, e*A+f*C+E, e*B+f*D+F]
        elif operator in (b"m", b"l"):
            points.append(point(*(float(value) for value in operands[:2])))
        elif operator == b"re":
            x, y, width, height = map(float, operands)
            points.extend(point(a, b) for a, b in ((x, y), (x+width, y), (x+width, y+height), (x, y+height)))
        elif operator in (b"f", b"f*", b"B", b"B*", b"b", b"b*"):
            if points:
                bounds.append((min(p[0] for p in points), min(p[1] for p in points),
                               max(p[0] for p in points), max(p[1] for p in points)))
            points = []
        elif operator in (b"S", b"s", b"n"):
            points = []
    return bounds


def text_origins(page):
    origins = {}
    def visit(text, current, text_matrix, font, size):
        text = text.strip()
        if text:
            x, y = text_matrix[4:6]
            origins[text] = (x * current[0] + y * current[2] + current[4],
                             x * current[1] + y * current[3] + current[5])
    page.extract_text(visitor_text=visit)
    return origins


def example_model():
    return {
        "schema_version": "floorplan-vector-v1", "units": "m", "image_size_px": [1000, 600],
        "meters_per_px": .01, "scale": {"status": "verified"}, "bounds": [0, 0, 10, 6],
        "wall_axes": [{"id": "wall_s", "points": [[0, 0], [10, 0]], "thickness": .2}],
        "wall_polygons": [{"exterior": [[0, 0], [10, 0], [10, 6], [0, 6]],
                           "holes": [[[.2, .2], [.2, 5.8], [9.8, 5.8], [9.8, .2]]]}],
        "openings": [
            {"id": "door_1", "type": "door", "wall_id": "wall_s", "start": [2, 0], "end": [3, 0],
             "width": 1, "thickness": .2, "door_type": "single", "hinge": [2, 0], "leaf_tip": [2, 1],
             "confidence": .99, "evidence": "source arc", "swing_status": "source_supported"},
            {"id": "door_unknown", "type": "door", "wall_id": "wall_s", "start": [5, 0], "end": [5.912345, 0],
             "width": .912345, "thickness": .2, "hinge": None, "leaf_tip": None,
             "confidence": .2, "evidence": "gap only", "swing_status": "unresolved"},
            {"id": "window_1", "type": "window", "wall_id": "wall_e", "start": [10, 2], "end": [10, 3.5],
             "width": 1.5, "thickness": .2, "swing_status": "unresolved"},
        ],
        "furniture": [{"id": "table_1", "label": "table", "polylines": [[[4, 3], [6, 3], [6, 4], [4, 4], [4, 3]]],
                       "confidence": .9, "evidence": "source outline"}], "qa": {"warnings": []},
    }


def test_real_svg_dxf_pdf_scale_and_editable_layers(tmp_path):
    report = export_artifacts(example_model(), tmp_path, paper="A3", scale_denominator=100, title="Verified plan")
    assert report["physical_size_mm"] == [420, 297]
    assert report["drawing_size_mm"] == [100, 60]
    assert report["scale"]["denominator"] == 100
    svg = ET.parse(report["artifacts"]["svg"]).getroot()
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert svg.attrib["width"] == "420mm" and svg.attrib["height"] == "297mm"
    assert {g.attrib["id"] for g in svg.findall("s:g", ns)} == {"WALL", "DOOR", "WINDOW", "FURNITURE", "DIMENSION"}
    wall = svg.find("s:g[@id='WALL']/s:path", ns)
    values = list(map(float, re.findall(r"-?\d+(?:\.\d+)?", wall.attrib["d"])))
    assert max(values[::2])-min(values[::2]) == pytest.approx(100)
    assert max(values[1::2])-min(values[1::2]) == pytest.approx(60)
    assert wall.attrib["fill-rule"] == "evenodd"
    content = (tmp_path / "plan.svg").read_text(encoding="utf-8")
    assert "Legend" in content and ">912<" in content and "912.345" not in content
    assert "Dimensions from calibration; verify on site." in content
    assert "north" not in content.lower()
    doc = ezdxf.readfile(report["artifacts"]["dxf"])
    assert doc.header["$INSUNITS"] == 6
    assert not doc.audit().has_errors
    walls = list(doc.modelspace().query('LWPOLYLINE[layer=="WALL"]'))
    xs = [v[0] for v in walls[0].get_points()]
    assert max(xs)-min(xs) == pytest.approx(10)
    arcs = list(doc.modelspace().query('ARC[layer=="DOOR"]'))
    assert len(arcs) == 1
    assert tuple(arcs[0].dxf.center) == pytest.approx((2, 0, 0))
    assert arcs[0].dxf.radius == pytest.approx(1)
    assert arcs[0].dxf.start_angle == pytest.approx(0)
    assert arcs[0].dxf.end_angle == pytest.approx(90)
    assert any(e.dxf.linetype == "DASHED" for e in doc.modelspace().query('LINE[layer=="DOOR"]'))
    pdf = PdfReader(report["artifacts"]["pdf"])
    assert len(pdf.pages) == 1
    page = pdf.pages[0]
    assert float(page.mediabox.width) == pytest.approx(420*PT_PER_MM, abs=.001)
    assert float(page.mediabox.height) == pytest.approx(297*PT_PER_MM, abs=.001)
    assert "1:100" in page.extract_text() and "912" in page.extract_text()
    assert "912.345" not in page.extract_text()
    assert not list(page.images)  # true vector PDF, no embedded raster plan
    assert any(bounds[2] - bounds[0] == pytest.approx(100*PT_PER_MM, abs=.01)
               for bounds in filled_path_bounds(page))


def test_uncalibrated_does_not_claim_metric_dimensions_or_print_pdf(tmp_path):
    model = example_model()
    model.update(units="px", meters_per_px=None, scale={"status": "unresolved"})
    report = export_artifacts(model, tmp_path)
    assert not report["pdf_generated"] and "pdf" not in report["artifacts"]
    assert not (tmp_path / "plan.pdf").exists()
    assert report["scale"]["label"] == "NTS"
    assert report["dimension_units"] is None
    assert ezdxf.readfile(report["artifacts"]["dxf"]).header["$INSUNITS"] == 0
    svg = (tmp_path / "plan.svg").read_text(encoding="utf-8")
    assert "NTS" in svg and "1:100" not in svg and "10000" not in svg
    with pytest.raises(ValueError, match="calibration"):
        write_pdf(model, tmp_path / "unsafe.pdf")
    model["units"] = "m"
    with pytest.raises(ValueError, match="calibration"):
        write_pdf(model, tmp_path / "inconsistent-scale.pdf")


def test_overflow_fails_before_any_export_and_suggests_scale(tmp_path):
    model = example_model()
    model["bounds"] = [0, 0, 100, 70]
    target = tmp_path / "oversize"
    with pytest.raises(ValueError, match="No automatic rescaling"):
        export_artifacts(model, target, paper="A3", scale_denominator=100)
    assert not target.exists()


def test_door_arc_requires_supported_valid_source_geometry(tmp_path):
    model = example_model()
    model["openings"][0]["leaf_tip"] = [9, 9]
    export_artifacts(model, tmp_path)
    doc = ezdxf.readfile(tmp_path / "plan.dxf")
    assert len(list(doc.modelspace().query('ARC[layer=="DOOR"]'))) == 0


def test_paper_scale_is_exact_for_different_denominators(tmp_path):
    for n in (50, 200):
        report = write_svg(example_model(), tmp_path / f"scale-{n}.svg", paper="A2", scale_denominator=n)
        assert report["drawing_size_mm"] == [10000/n, 6000/n]
    with pytest.raises(ValueError, match="positive"):
        write_svg(example_model(), tmp_path / "invalid.svg", scale_denominator=math.nan)


def test_dxf_model_geometry_is_never_clipped_to_print_page(tmp_path):
    model = example_model()
    model["bounds"] = [0, 0, 100, 70]
    model["furniture"][0]["polylines"] = [[[1, -500], [2, -500]], [[1, 500], [2, 500]]]
    path = tmp_path / "unclipped.dxf"
    write_dxf(model, path, paper="A4", scale_denominator=100)
    doc = ezdxf.readfile(path)
    ys = [line.dxf.start.y for line in doc.modelspace().query('LINE[layer=="FURNITURE"]')]
    assert sorted(ys) == pytest.approx([-500, 500])


def test_overall_dimensions_use_wall_bounds_not_furniture_envelope(tmp_path):
    model = example_model()
    model["wall_bounds"] = [0, 0, 10, 6]
    model["bounds"] = [-3, -1, 13, 7]
    model["furniture"][0]["polylines"] = [[[-3, -1], [13, 7]]]
    report = export_artifacts(model, tmp_path)
    assert report["drawing_size_mm"] == [160, 80]
    assert report["wall_bounds"] == [0, 0, 10, 6]
    content = (tmp_path / "plan.svg").read_text(encoding="utf-8")
    assert ">10000<" in content and ">6000<" in content
    assert ">16000<" not in content and ">8000<" not in content
    doc = ezdxf.readfile(tmp_path / "plan.dxf")
    xs = [v[0] for v in list(doc.modelspace().query('LWPOLYLINE[layer=="WALL"]'))[0].get_points()]
    assert min(xs) == pytest.approx(0) and max(xs) == pytest.approx(10)


@pytest.mark.parametrize("kind,tip", [("double", [2, .5]), ("sliding", [3, 0])])
def test_non_single_doors_keep_source_leaf_without_invented_arc(tmp_path, kind, tip):
    model = example_model()
    model["openings"] = [model["openings"][0]]
    model["openings"][0].update(door_type=kind, leaf_tip=tip)
    report = export_artifacts(model, tmp_path)
    assert any("leaf line only" in warning for warning in report["warnings"])
    doc = ezdxf.readfile(tmp_path / "plan.dxf")
    assert not list(doc.modelspace().query('ARC[layer=="DOOR"]'))
    lines = list(doc.modelspace().query('LINE[layer=="DOOR"]'))
    assert len(lines) == 1
    assert tuple(lines[0].dxf.start) == pytest.approx((2, 0, 0))
    assert tuple(lines[0].dxf.end) == pytest.approx((*tip, 0))


def test_exterior_window_labels_are_outside_glazing_in_all_exports(tmp_path):
    model = example_model()
    model["wall_bounds"] = [0, 0, 10, 6]
    model["openings"] = [
        {"id": "left", "type": "window", "start": [0, 1], "end": [0, 2.8], "thickness": .2},
        {"id": "right", "type": "window", "start": [10, 2], "end": [10, 3.6], "thickness": .2},
    ]
    report = export_artifacts(model, tmp_path)
    svg = ET.parse(tmp_path / "plan.svg").getroot()
    ns = {"s": "http://www.w3.org/2000/svg"}
    text = {p.text: p for p in svg.findall("s:g[@id='DIMENSION']/s:text", ns)}
    assert text["1800"].attrib["transform"].startswith("rotate(-90 ")
    assert text["1600"].attrib["transform"].startswith("rotate(-90 ")
    assert len(svg.findall("s:g[@id='DIMENSION']/s:rect[@data-dimension-background='true']", ns)) == 4
    doc = ezdxf.readfile(tmp_path / "plan.dxf")
    labels = {p.dxf.text: p for p in doc.modelspace().query('TEXT[layer=="DIMENSION"]')}
    assert labels["1800"].dxf.align_point.x < -.3
    assert labels["1600"].dxf.align_point.x > 10.3
    assert labels["1800"].dxf.rotation == labels["1600"].dxf.rotation == 90
    positions = text_origins(PdfReader(tmp_path / "plan.pdf").pages[0])
    left = report["origin_paper_mm"][0] * PT_PER_MM
    right = left + report["drawing_size_mm"][0] * PT_PER_MM
    assert positions["1800"][0] < left
    assert positions["1600"][0] > right


def test_internal_door_dimension_is_on_opposite_side_from_swing(tmp_path):
    model = example_model()
    model["openings"] = [{"id": "internal", "type": "door", "door_type": "single",
                           "start": [5, 2], "end": [5, 3], "thickness": .2,
                           "hinge": [5, 2], "leaf_tip": [4, 2], "swing_status": "source_supported"}]
    export_artifacts(model, tmp_path)
    doc = ezdxf.readfile(tmp_path / "plan.dxf")
    label = next(p for p in doc.modelspace().query('TEXT[layer=="DIMENSION"]') if p.dxf.text == "1000")
    assert label.dxf.align_point.x > 5.3  # leaf/arc lie to the left of x=5
    assert label.dxf.rotation == 90


def test_dxf_preserves_editable_hidden_wall_baselines(tmp_path):
    model = example_model()
    model['wall_axes'][0]['wall_class'] = 'external'
    write_dxf(model, tmp_path / 'baseline.dxf')
    doc = ezdxf.readfile(tmp_path / 'baseline.dxf')
    assert doc.layers.get('WALL_BASELINE').is_off()
    axis = next(iter(doc.modelspace().query('LWPOLYLINE[layer=="WALL_BASELINE"]')))
    assert [(p[0], p[1]) for p in axis.get_points()] == [(0, 0), (10, 0)]
    metadata = axis.get_xdata('BPS_VECTOR')
    assert [tag.value for tag in metadata][:3] == ['wall_s', 'external', .2]
    assert not doc.audit().has_errors


def test_authorized_estimate_stays_labelled_and_cannot_be_used_as_calibration(tmp_path):
    from vector_engine.scaling import apply_estimated_scale
    from vector_engine.geometry import export_obj
    model = example_model()
    model.update(units='px', meters_per_px=None, scale={'status': 'uncalibrated'})
    original = copy.deepcopy(model)
    with pytest.raises(ValueError, match='explicitly requested'):
        apply_estimated_scale(model, 1, basis='Synthetic fixture')
    result = apply_estimated_scale(model, 1, basis='Synthetic test estimate; not surveyed', user_authorized=True)
    assert model == original
    assert result['scale']['calibrated'] is False and result['scale']['status'] == 'estimated'
    dimensional = copy.deepcopy(model)
    dimensional['wall_classes'] = {'external': {'thickness_px': 20, 'thickness': 20}}
    dimensional['openings'][0]['jamb_distances'] = [.5, 0]
    reduced = apply_estimated_scale(dimensional, .025, basis='Synthetic fixture', user_authorized=True)
    assert reduced['wall_classes']['external']['thickness'] == pytest.approx(.5)
    assert reduced['wall_classes']['external']['thickness_px'] == 20
    assert reduced['openings'][0]['jamb_distances'] == pytest.approx([.0125, 0])
    report = export_artifacts(result, tmp_path)
    assert report['scale']['status'] == 'estimated' and report['pdf_generated']
    assert 'estimated' in report['scale']['label']
    assert ezdxf.readfile(tmp_path / 'plan.dxf').header['$INSUNITS'] == 6
    svg = (tmp_path / 'plan.svg').read_text(encoding='utf-8')
    assert '≈10000' in svg and 'Estimated dimensions; not surveyed' in svg
    assert 'Dimensions from calibration' not in svg
    assert 'estimated' in PdfReader(tmp_path / 'plan.pdf').pages[0].extract_text()
    with pytest.raises(ValueError, match='[Cc]alibrat'):
        export_obj(result, tmp_path / 'must-not-create.obj')
    with pytest.raises(ValueError, match='existing calibration'):
        apply_estimated_scale(example_model(), 1, basis='guess', user_authorized=True)


def test_estimated_label_requires_recorded_user_authorization(tmp_path):
    model = example_model()
    model['scale'] = {'status': 'estimated', 'basis': 'an unsupported guess'}
    report = export_artifacts(model, tmp_path)
    assert not report['pdf_generated']
    assert report['dxf_insunits'] == 0
