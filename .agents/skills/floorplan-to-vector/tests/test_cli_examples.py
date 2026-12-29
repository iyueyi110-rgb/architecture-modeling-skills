"""Exercise the public CLI against only original synthetic repository inputs."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import ezdxf
from PIL import Image
from pypdf import PdfReader
import pytest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
RUNNER = ROOT / "scripts" / "vectorize_plan.py"


def run_cli(*arguments):
    return subprocess.run([sys.executable, str(RUNNER), *(str(arg) for arg in arguments)],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=90)


@pytest.mark.parametrize("calibrated", [False, True])
def test_reviewed_example_cli_exports_and_never_overwrites(tmp_path, calibrated):
    output = tmp_path / "run"
    arguments = ["--floorplan", EXAMPLE / "floorplan.json", "--source", EXAMPLE / "source.png",
                 "--hints", EXAMPLE / "hints.json", "--out", output, "--paper", "A3", "--scale", "100"]
    if calibrated:
        arguments.extend(["--calibration", EXAMPLE / "calibration.json"])
    result = run_cli(*arguments)
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["walls"] == 5 and summary["openings"] == 5
    model = json.loads((output / "vector_model.json").read_text(encoding="utf-8"))
    assert model["units"] == ("m" if calibrated else "px")
    assert model["qa"]["supported_door_count"] == 2
    assert model["qa"]["jamb_connection_failures"] == 0
    assert len(model["furniture"]) == 2
    source_hints = json.loads((output / "source_hints.json").read_text(encoding="utf-8"))
    assert source_hints["vision_enabled"] is False
    assert (output / "source_overlay.png").is_file()
    document = ezdxf.readfile(output / "plan.dxf")
    assert document.header["$INSUNITS"] == (6 if calibrated else 0)
    assert not document.audit().has_errors
    assert len(document.modelspace().query('ARC[layer=="DOOR"]')) == 2
    assert len(document.modelspace().query('*[layer=="WALL_BASELINE"]')) == 5
    if calibrated:
        assert model["meters_per_px"] == pytest.approx(.02)
        pdf = PdfReader(output / "plan.pdf")
        assert "1:100" in pdf.pages[0].extract_text()
        assert not list(pdf.pages[0].images)
    else:
        assert not (output / "plan.pdf").exists()
    snapshot = (output / "vector_model.json").read_bytes()
    repeat = run_cli(*arguments)
    assert repeat.returncode == 2 and "already exists" in repeat.stderr
    assert (output / "vector_model.json").read_bytes() == snapshot


def test_json_run_rejects_directory_claimed_during_processing(tmp_path, monkeypatch):
    import vectorize_plan

    output = tmp_path / "run"
    build = vectorize_plan.build_vector_model

    def claim_during_build(*args):
        model = build(*args)
        output.mkdir()
        (output / "floorplan.json").write_bytes(b"other run")
        return model

    monkeypatch.setattr(vectorize_plan, "build_vector_model", claim_during_build)
    monkeypatch.setattr(sys, "argv", [str(RUNNER), "--floorplan", str(EXAMPLE / "floorplan.json"),
                                      "--out", str(output)])
    assert vectorize_plan.main() == 2
    assert list(output.iterdir()) == [output / "floorplan.json"]
    assert (output / "floorplan.json").read_bytes() == b"other run"


def test_semantic_mask_cli_uses_same_canvas_and_local_evidence(tmp_path):
    output = tmp_path / "mask-run"
    result = run_cli("--mask", EXAMPLE / "semantic.png", "--source", EXAMPLE / "source.png",
                     "--calibration", EXAMPLE / "calibration.json", "--out", output)
    assert result.returncode == 0, result.stderr
    model = json.loads((output / "vector_model.json").read_text(encoding="utf-8"))
    assert model["image_size_px"] == [800, 600]
    assert model["scale"]["status"] == "calibrated"
    assert model["qa"]["door_count"] == 2 and model["qa"]["window_count"] == 3
    assert model["qa"]["wall_count"] >= 5
    assert max(wall["thickness"] for wall in model["wall_axes"]) < .4
    hints = json.loads((output / "source_hints.json").read_text(encoding="utf-8"))
    assert hints["vision_enabled"] is False


def test_ordinary_source_cannot_be_misrepresented_as_semantic_mask(tmp_path):
    output = tmp_path / "must-not-exist"
    result = run_cli("--mask", EXAMPLE / "source.png", "--out", output)
    assert result.returncode == 2 and "strict semantic mask" in result.stderr
    assert not output.exists()


def test_synthetic_generator_is_self_contained_and_preserves_existing_directory(tmp_path):
    output = tmp_path / "generated"
    command = [sys.executable, str(ROOT / "examples" / "generate_synthetic.py"), "--out", str(output)]
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    plan = json.loads((output / "floorplan.json").read_text(encoding="utf-8"))
    assert plan["metadata"]["synthetic"] is True and plan["metadata"]["license"] == "MIT"
    with Image.open(output / "source.png") as source, Image.open(output / "semantic.png") as mask:
        assert list(source.size) == plan["image_size_px"] == list(mask.size)
        assert {color for count, color in mask.getcolors(mask.width * mask.height)} == {
            (255, 255, 255), (122, 74, 36), (255, 212, 0), (0, 109, 255)}
    original = (output / "floorplan.json").read_bytes()
    repeat = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert repeat.returncode != 0
    assert (output / "floorplan.json").read_bytes() == original
