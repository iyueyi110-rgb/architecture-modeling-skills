"""Isolated file staging and xref decisions. No AutoCAD process or real drawings."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import core


class XrefTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "plans" / "site.dwg"
        self.source.parent.mkdir()
        self.source.write_bytes(b"original")
        self.stage = self.root / "input"

    def test_map_keeps_dwg_relative_tree_independent_of_file_volume(self):
        # This test file is a harmless byte source, on another drive when TEMP and repo differ.
        external = Path(__file__).resolve()
        logo = self.source.parent / "logo.png"
        logo.write_bytes(b"logo")
        staged = core.stage_drawing(self.source, ["logo.png"], self.stage,
                                    [("../refs/base.dwg", external), ("图框/title.dwg", external)])
        for relative in "../refs/base.dwg", "图框/title.dwg":
            path = (staged.parent / relative).resolve()
            self.assertTrue(path.is_relative_to(self.stage.resolve()))
            self.assertEqual(path.read_bytes(), external.read_bytes())
        self.assertEqual((staged.parent / "logo.png").read_bytes(), b"logo")
        self.assertEqual(staged.read_bytes(), b"original")
        self.assertFalse((self.root / "refs").exists())

    def test_rejects_escape_absolute_paths_and_overlapping_targets(self):
        for name in ("../" * 32 + "escape.dwg", str(self.root / "abs.dwg"), "site.dwg",
                     "site.dwg:alias", "bad. /site.dwg"):
            with self.subTest(name=name), self.assertRaises(SystemExit):
                core.stage_drawing(self.source, [], self.stage, [(name, self.source)])
        with self.assertRaises(SystemExit):
            core.stage_drawing(self.source, [], self.stage,
                               [("title.dwg", self.source), ("./title.dwg", self.source)])
        self.assertFalse(self.stage.exists())
        self.assertEqual(self.source.read_bytes(), b"original")

    def invoke(self, command, records, *args):
        output = io.StringIO()
        argv = ["core.py", command, str(self.source), *args]
        report = "CTBDIR|\nCTB|Plan|\n" + records + "\nXREF-CHECK-DONE\n"
        with patch.object(core, "WORK", str(self.root / "jobs")), patch.object(sys, "argv", argv), \
                patch.object(core, "run_core", return_value=(report, 0)) as console, \
                contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as result:
            core.main()
        return result.exception.code, output.getvalue(), console.call_count

    def test_map_option_rejected_before_in_place_save(self):
        code, _, calls = self.invoke("run", "", "--xref-map", "base.dwg", str(self.source),
                                     "--save", "--cmd", "(princ)")
        self.assertIn("--xref-map", str(code))
        self.assertEqual(calls, 0)

    def test_confirmed_unloaded_requires_complete_name_and_reports_each_item(self):
        records = "XREF|A|Base|base.dwg|NOT-resolved\nXREF|二期|future.dwg|NOT-resolved"
        self.assertEqual(self.invoke("ctb", records)[0], 1)
        for name in "Base", "*", "missing":
            self.assertNotEqual(self.invoke("ctb", records, "--confirmed-unloaded", name)[0], 0)
        approved = ["--confirmed-unloaded", "a|base"]
        code, output, calls = self.invoke("plot", records, "--layout", "Plan", *approved)
        self.assertIn("Plot stopped", str(code))
        self.assertIn("二期", output)
        self.assertEqual(calls, 1)
        code, output, _ = self.invoke("ctb", records, *approved, "--confirmed-unloaded", "二期")
        self.assertEqual(code, 0)
        self.assertIn("A|Base", output)
        self.assertIn("二期", output)
        self.assertEqual(output.count("confirmed intentionally unloaded"), 2)

    def test_stale_approval_and_incomplete_records_stop_before_plot(self):
        for record in "XREF|Base|base.dwg|resolved", "XREF|Base|base.dwg|unknown", "XREF|Base":
            code, _, calls = self.invoke("plot", record, "--layout", "Plan", "--confirmed-unloaded", "Base")
            self.assertNotEqual(code, 0)
            self.assertEqual(calls, 1)


if __name__ == "__main__":
    unittest.main()
