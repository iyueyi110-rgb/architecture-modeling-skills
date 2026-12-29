"""Local PDF and DXF regressions; no AutoCAD engine or project drawing required."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import dxf_table
import merge_pdfs
from merge_pdfs import fitz


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.result = self.root / "merged.pdf"

    def pdf(self, name, labels, hidden=False):
        path = self.root / name
        with fitz.open() as doc:
            for label in labels:
                page = doc.new_page(width=200, height=120)
                page.insert_text((20, 20), label)
            if hidden:
                layer = doc.add_ocg("OFF", on=0)
                page.draw_rect((15, 40, 100, 90), fill=(1, 0, 0), oc=layer)
            doc.save(str(path))
        return path

    def test_merge_tracks_all_pages_and_rejects_existing_output(self):
        sheets = [self.pdf("a.pdf", ["A1", "A2"]), self.pdf("b.pdf", ["B"])]
        self.result = self.root / "出图" / "新图集" / "merged.pdf"
        self.assertEqual(merge_pdfs.build(sheets, self.result), [])
        self.assertEqual(list(self.result.parent.iterdir()), [self.result])
        with fitz.open(str(self.result)) as merged:
            self.assertEqual([page.get_text().strip() for page in merged], ["A1", "A2", "B"])
        before = self.result.read_bytes()
        with self.assertRaises(FileExistsError):
            merge_pdfs.build(sheets[::-1], self.result)
        self.assertEqual(before, self.result.read_bytes())

    def test_hidden_layer_on_second_page_cannot_silently_reappear(self):
        sheet = self.pdf("layers.pdf", ["A", "B"], hidden=True)
        bad = merge_pdfs.build([sheet], self.result)
        if bad:  # insert_pdf drops OFF state on affected PyMuPDF versions
            self.assertIn("page 2", bad[0])
            self.assertEqual(list(self.root.iterdir()), [sheet])
        else:
            with fitz.open(str(self.result)) as doc:
                self.assertEqual(doc[1].get_pixmap().pixel(50, 50), (255, 255, 255))

    def test_dxf_exclusive_output_and_line_endings(self):
        pairs = [("0", "SECTION"), ("2", "ENTITIES"), ("0", "ENDSEC"), ("0", "EOF")]
        path = self.root / "drawing.dxf"
        dxf_table.save(path, pairs, "\r\n")
        self.assertEqual(dxf_table.load(path), (pairs, "\r\n"))
        with self.assertRaises(FileExistsError):
            dxf_table.save(path, [], "\n")
        self.assertEqual(dxf_table.load(path), (pairs, "\r\n"))

    def test_overlay_rejects_existing_output(self):
        sheet = self.pdf("sheet.pdf", ["Overview"])
        args = [sys.executable, "-B", str(SCRIPTS / "pdf_overlay.py"), str(sheet),
                "1", str(sheet), str(self.root)]
        subprocess.run(args, check=True, capture_output=True)
        out = self.root / "diff.png"
        self.assertTrue(out.read_bytes().startswith(b"\x89PNG"))
        out.write_bytes(b"keep")
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertEqual(out.read_bytes(), b"keep")

    @unittest.skipUnless(Path(os.getenv("WINDIR", "C:/Windows"), "Fonts/arial.ttf").is_file(),
                         "requires Arial for the table renderer")
    def test_failed_table_audit_is_not_published_and_existing_proof_is_kept(self):
        # Readable legacy table fragment, but no surrounding DXF sections.
        src = self.root / "table.dxf"
        dst = self.root / "out.dxf"
        dxf_table.save(src, [("0", "ACAD_TABLE"), ("5", "AB"), ("10", "0"), ("20", "0"),
                             ("91", "1"), ("92", "1"), ("140", "3"), ("40", "1"),
                             ("141", "8"), ("142", "30"), ("302", "Old"), ("0", "EOF")], "\n")
        data = self.root / "rows.json"
        data.write_text('{"rows":[["New"]],"font":"arial.ttf"}', encoding="utf8")
        tool = [sys.executable, "-B", str(SCRIPTS / "dxf_table.py")]
        fail = subprocess.run([*tool, "fill", src, dst, "--handle", "AB", "--data", data],
                              capture_output=True)
        self.assertNotEqual(fail.returncode, 0)
        self.assertIn(b"DXF verification failed", fail.stderr)
        self.assertFalse(dst.exists())
        proof = self.root / "proof.png"
        args = [*tool, "proof", src, "--handle", "AB", "--font", "arial.ttf", "--out", proof]
        subprocess.run(args, check=True, capture_output=True)
        proof.write_bytes(b"keep")
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertEqual(proof.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
