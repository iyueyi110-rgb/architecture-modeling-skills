"""Merge PDFs into a new file and verify every page before publishing it.

    python merge_pdfs.py out.pdf sheet1.pdf sheet2.pdf ...

DWG To PDF exports OFF layers as *hidden* PDF layers (OCG /OFF). insert_pdf drops that hidden state,
so geometry you switched off reappears in the merged set. After merging, each page is rendered at low
dpi and compared with its source; a mismatch means that sheet must be re-plotted with
(freeze-off-layers) in core.py plot --pre. Exit code 1 on mismatch."""
import hashlib
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

try:
    import pymupdf as fitz
except ImportError:
    import fitz  # PyMuPDF < 1.24


def sig(page):
    pix = page.get_pixmap(dpi=30)
    return tuple(page.rect), page.rotation, hashlib.sha256(pix.samples).digest()


def build(sheets, out):
    if os.path.lexists(out):
        raise FileExistsError(f"Output already exists: {out}")
    parent = Path(out).parent
    parent.mkdir(parents=True, exist_ok=True)
    expected = []
    with TemporaryDirectory(dir=parent) as staging:
        tmp = Path(staging) / "merged.pdf"
        with fitz.open() as target:
            for path in sheets:
                with fitz.open(path) as source:
                    if not source.is_pdf or not source.page_count:
                        raise ValueError(f"Expected a non-empty PDF: {path}")
                    expected.extend((path, page.number + 1, sig(page)) for page in source)
                    target.insert_pdf(source)
            target.save(str(tmp))
        with fitz.open(str(tmp)) as merged:
            if merged.page_count != len(expected):
                raise ValueError(f"Expected {len(expected)} pages; found {merged.page_count}")
            bad = [f"{path} page {number}" for i, (path, number, signature) in enumerate(expected)
                   if sig(merged[i]) != signature]
        if bad:
            print("MISMATCH; output not published:", bad, file=sys.stderr)
            return bad
        # Never replace a file created by another process during the merge.
        if os.name == "nt":
            os.rename(tmp, out)
        else:
            os.link(tmp, out)
    print("OK", len(expected), "pages ->", out)
    return []


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.exit(1 if build(sys.argv[2:], sys.argv[1]) else 0)
