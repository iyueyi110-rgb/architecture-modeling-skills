"""Source-mask wall widths must not include neighbouring walls or their cavity."""
import numpy as np
import pytest

from vector_engine.mask_extraction import estimate_thickness, extract_wall_segments


@pytest.mark.parametrize("orientation", ["horizontal", "vertical"])
@pytest.mark.parametrize("foreground", [1, 255])
def test_parallel_wall_sections_keep_individual_widths_and_empty_gap(orientation, foreground):
    mask = np.zeros((220, 240), dtype=np.uint8)
    mask[50:58, 20:220] = foreground
    mask[90:102, 20:220] = foreground
    if orientation == "vertical":
        mask = mask.T
    # Former broad-strip occupancy returned 52 for both walls and for the gap.
    assert estimate_thickness(mask, orientation, 53, 20, 219) == 8
    assert estimate_thickness(mask, orientation, 95, 20, 219) == 12
    assert estimate_thickness(mask, orientation, 74, 20, 219) == 1


def test_local_junction_and_door_gap_do_not_distort_the_supported_wall_width():
    mask = np.zeros((200, 260), dtype=bool)
    mask[80:88, 20:240] = True
    mask[20:150, 45:55] = True  # A local T/X junction, not the typical width.
    mask[80:88, 115:155] = False  # Door opening samples are excluded.
    assert estimate_thickness(mask, "horizontal", 83, 20, 239) == 8
    # One perpendicular wall crossing alone must not create a phantom axis.
    mask[80:88, :] = False
    mask[20:150, 45:55] = True
    assert estimate_thickness(mask, "horizontal", 83, 20, 239) == 1


def test_border_wall_and_one_pixel_cavity_are_not_expanded_across_background():
    mask = np.zeros((80, 160), dtype=np.uint8)
    mask[0:6, 10:150] = 1
    mask[7:19, 10:150] = 1
    assert estimate_thickness(mask, "horizontal", 2, 10, 149) == 6
    assert estimate_thickness(mask, "horizontal", 11, 10, 149) == 12
    assert estimate_thickness(mask, "horizontal", 6, 10, 149) == 1


def test_full_wall_extraction_preserves_separated_parallel_wall_widths():
    mask = np.zeros((220, 260), dtype=np.uint8)
    mask[50:58, 20:240] = 1
    mask[90:102, 20:240] = 1
    walls = extract_wall_segments(mask)
    horizontal = [wall for wall in walls if wall["orientation"] == "horizontal"]
    assert len(horizontal) == 2
    horizontal.sort(key=lambda wall: wall["start_px"][1])
    assert [wall["thickness_px"] for wall in horizontal] == [8, 12]
    assert all(wall["thickness_px"] < 20 for wall in walls)
