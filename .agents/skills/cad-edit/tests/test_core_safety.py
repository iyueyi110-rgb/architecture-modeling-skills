"""Filesystem and process-boundary tests. Only the AutoCAD executable is substituted."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import core


# Use a separate process so working directory, quoting, permissions and cleanup are exercised.
ENGINE = r'''
import json, re, sys
from pathlib import Path
root, scenario = Path(sys.argv[1]), sys.argv[2]
source = Path(sys.argv[sys.argv.index("/i") + 1])
scr = Path(sys.argv[sys.argv.index("/s") + 1])
raw = scr.read_bytes()
assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
assert raw.startswith(b"\xef\xbb\xbf")
loader = raw.decode("utf-8-sig")
assert "QSAVE" not in loader and "SECURELOAD" not in loader
command_path = Path(re.search(r'\(if hl-lib-ready \(command "_\.SCRIPT" "([^"]+)"\)\)', loader)[1])
body = command_path.read_text(encoding="utf-8-sig")
assert source.read_bytes() == b"fixture"
assert Path.cwd() == scr.parent
assert "SECURELOAD" not in body
with (root / "calls").open("a", encoding="utf8") as f:
    f.write(json.dumps([scr.stem, str(source), str(Path.cwd()), "/readonly" in sys.argv, body]) + "\n")
if scenario == "references":
    assert (source.parent / "../refs/base.dwg").read_bytes() == b"base"
    assert (source.parent / "logo.png").read_bytes() == b"logo"
    assert not (source.parent / "other.dwg").exists()
for parent in [Path.cwd(), source.parent] if "/readonly" in sys.argv else [Path.cwd()]:
    (parent / "ErrorReports").mkdir(exist_ok=True)
    (parent / "ErrorReports/cer.log").write_bytes(b"new")
    (parent / "plot.log").write_bytes(b"new")
if scenario == "no-library":
    sys.exit(0)
sys.stdout.reconfigure(encoding="utf-16-le" if scenario == "utf16" else "utf-8")
print("HL-LIB LOADED")
if scr.stem in ("ctb", "info"):
    if scr.stem == "ctb":
        assert "(hl-xrefs)" in body
        print("CTBDIR|\nCTB|总图|\nCTB|Sheet 2|" + ("missing.ctb" if scenario == "style" else ""))
    else:
        print("ENTITIES|3")
    if scenario == "missing":
        print("XREF|base|../refs/base.dwg|NOT-resolved")
    if scenario != "incomplete":
        print("XREF-CHECK-DONE")
elif scr.stem == "plot":
    assert body.index("(freeze-off-layers)") < body.index('"-PLOT"')
    if scenario != "unverified":
        print("HL-FREEZE-OK")
    if scenario == "unfrozen":
        print("HL-FREEZE-FAILED")
    for name in re.findall(r'"([^"]+\.pdf)"', body):
        if scenario == "partial" and "sheet-1" in name:
            continue
        Path(name).write_bytes(b"%PDF-1.7\n" + (b"x" * 64) if scenario != "invalid" else b"empty")
elif scr.stem == "survey":
    path = Path(re.search(r'hl-survey "([^"]+)"', body)[1])
    if scenario == "ansi":
        print("SURVEY-ANSI")
        path.write_bytes("5|TEXT|测量\r\n".encode("gbk"))
    else:
        path.write_bytes("5|TEXT|测量\r\n".encode("utf-8"))
    print("SURVEY ALL on layer *: 1 rows")
elif scr.stem == "dxf":
    path = Path(re.search(r'DXFOUT" "([^"]+)"', body)[1])
    path.write_bytes(b"0\nEOF\n")
    if scenario == "race":
        (root / "new.dxf").write_bytes(b"other process")
elif scr.stem == "run":
    if "QSAVE" in body:
        assert "/readonly" not in sys.argv
        source.write_bytes(b"edited")
    else:
        assert "/readonly" in sys.argv
        source.write_bytes(b"discard this change")
if scenario == "exit":
    sys.exit(7)
if scenario == "error":
    print("; error: fake engine error")
if scenario != "stopped":
    print("HL-COMMANDS-DONE")
'''


class CoreSafetyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "原图 01" / "site.dwg"
        self.source.parent.mkdir()
        self.source.write_bytes(b"fixture")
        self.log = self.source.parent / "plot.log"
        self.report = self.source.parent / "ErrorReports" / "cer.log"
        self.report.parent.mkdir()
        for item in self.log, self.report:
            item.write_bytes(b"retain")
        self.work = self.root / "work"
        self.calls = self.root / "calls"

    def call(self, sub, *args, scenario="ok", success=True):
        popen = subprocess.Popen

        def launch(cmd, **kwargs):
            self.assertEqual(cmd[0], "test-engine")
            return popen([sys.executable, "-I", "-B", "-c", ENGINE, str(self.root), scenario, *cmd[1:]], **kwargs)

        output = io.StringIO()
        argv = ["core.py", sub, str(self.source), *map(str, args)]
        with patch.object(core, "WORK", str(self.work)), patch.object(core, "find_exe", return_value="test-engine"), \
                patch.object(core.subprocess, "Popen", side_effect=launch), patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(output):
            try:
                core.main()
                status = 0
            except SystemExit as exc:
                status = exc.code
        self.assertEqual(status == 0, success, f"{argv}: {status}\n{output.getvalue()}")
        self.assertEqual(self.log.read_bytes(), b"retain")
        self.assertEqual(self.report.read_bytes(), b"retain")
        self.assertFalse(any(p.is_dir() for p in self.work.glob("job-*")))
        return output.getvalue()

    def history(self):
        return [json.loads(line) for line in self.calls.read_text("utf8").splitlines()]

    def test_read_only_copies_keep_original_and_logs_intact(self):
        for sub in "info", "ctb", "survey":
            self.call(sub)
        self.call("run", "--cmd", "(princ)", "--readonly")
        self.call("run", "--cmd", "(princ)")
        self.call("dxf", "--out", self.root / "new.dxf")
        self.assertEqual((self.root / "new.dxf").read_bytes(), b"0\nEOF\n")
        self.assertEqual(len(list(self.work.glob("*-survey.txt"))), 1)
        history = self.history()
        self.assertEqual(len({row[2] for row in history}), 6)
        for _, drawing, cwd, readonly, _ in history:
            self.assertTrue(readonly and Path(drawing).is_relative_to(cwd))
        self.assertEqual(self.source.read_bytes(), b"fixture")
        self.assertFalse(list(self.source.parent.glob("*.bak.dwg")))

    def test_only_explicit_relative_references_are_copied(self):
        (self.root / "refs").mkdir()
        (self.root / "refs/base.dwg").write_bytes(b"base")
        (self.source.parent / "logo.png").write_bytes(b"logo")
        (self.source.parent / "other.dwg").write_bytes(b"private")
        self.call("info", "--xref", "../refs/base.dwg", "--xref", "logo.png", scenario="references")
        self.call("info", "--xref", "absent.dwg", success=False)
        self.assertEqual(len(self.history()), 1)

    def test_existing_and_concurrent_outputs_survive(self):
        for sub, filename, extra in [("dxf", "old.dxf", []), ("survey", "old.txt", []),
                                     ("plot", "old.pdf", ["--layout", "总图"])]:
            path = self.root / filename
            path.write_bytes(b"keep")
            self.call(sub, "--out", path, *extra, success=False)
            self.assertEqual(path.read_bytes(), b"keep")
        self.assertEqual([row[0] for row in self.history()], ["ctb"])
        path = self.root / "new.dxf"
        self.call("dxf", "--out", path, scenario="race", success=False)
        self.assertEqual(path.read_bytes(), b"other process")

    def test_preflight_stops_before_plot_for_missing_data(self):
        for scenario in "missing", "style", "incomplete", "error", "no-library":
            self.call("plot", "--all", "--outdir", self.root, success=False, scenario=scenario)
        self.assertTrue(all(row[0] == "ctb" for row in self.history()))
        self.assertFalse(list(self.root.glob("*.pdf")))

    def test_unverified_or_partial_set_does_not_publish(self):
        for scenario in "unverified", "unfrozen", "partial", "invalid":
            self.call("plot", "--all", "--outdir", self.root, success=False, scenario=scenario)
            self.assertFalse(list(self.root.glob("*.pdf")))

    def test_all_layouts_and_freeze_after_custom_pre(self):
        for i, args in enumerate([[], ["--pre", "(freeze-off-layers)"]]):
            dest = self.root / str(i)
            self.call("plot", "--all", "--outdir", dest, "--pre", "(princ)", *args)
            self.assertEqual({p.name for p in dest.iterdir()}, {"site-总图.pdf", "site-Sheet 2.pdf"})
            body = self.history()[-1][-1]
            self.assertEqual(body.count("(freeze-off-layers)"), 1)
            self.assertLess(body.index("(princ)"), body.index("(freeze-off-layers)"))
            self.assertNotIn("QSAVE", body)

    def test_localized_console_and_error(self):
        message = "CTB|总图|样式.ctb\n"
        for encoding in ("utf-16", "utf-16-le", "utf-8-sig", "utf-8"):
            self.assertEqual(core.decode_console(message.encode(encoding)), message)
        if sys.platform != "win32" or "总图".encode("mbcs", "replace") == "总图".encode("gbk"):
            self.assertEqual(core.decode_console(message.encode("gbk")), message)
        self.assertIsNotNone(core.CONSOLE_ERROR.search("; 错误: LOAD 失败"))

    def test_survey_normalizes_localized_layer_names(self):
        modes = ["ok"]
        if sys.platform != "win32" or "测量".encode("mbcs", "replace") == "测量".encode("gbk"):
            modes.append("ansi")
        for mode in modes:
            out = self.root / (mode + ".txt")
            result = self.call("survey", "--print", "--out", out, scenario=mode)
            self.assertIn("5|TEXT|测量", result)
            self.assertEqual(out.read_bytes(), "5|TEXT|测量\r\n".encode("utf8"))

    def test_utf16_console_preserves_chinese_layout(self):
        path = self.root / "总图.pdf"
        self.call("plot", "--layout", "总图", "--out", path, scenario="utf16")
        self.assertTrue(path.is_file())
        self.assertIn('"总图"', self.history()[-1][-1])

    def test_engine_errors_never_publish_staged_dxf(self):
        for scenario in "error", "exit", "no-library", "stopped":
            self.call("dxf", success=False, scenario=scenario)
            self.assertFalse(self.source.with_suffix(".dxf").exists())

    def test_unloaded_library_cannot_reach_edit_or_save(self):
        self.call("run", "--save", "--cmd", "(princ)", scenario="no-library", success=False)
        self.assertEqual(self.source.read_bytes(), b"fixture")
        self.assertEqual(len(self.history()), 1)

    def test_missing_optional_plugin_stops_before_edit(self):
        with patch.object(core, "DYNBLOCK_DLL", str(self.root / "missing.dll")):
            self.call("run", "--save", "--dyn", "--cmd", "(princ)", success=False)
        self.assertFalse(self.calls.exists())
        self.assertFalse(list(self.source.parent.glob("*.bak.dwg")))
        self.assertEqual(self.source.read_bytes(), b"fixture")

    def test_locks_and_conflicting_flags_stop_before_save(self):
        args = ["--save", "--cmd", "(princ)"]
        self.call("run", *args, "--readonly", success=False)
        for ext in ".dwl", ".dwl2":
            lock = self.source.with_suffix(ext)
            lock.write_bytes(b"busy")
            self.call("run", *args, success=False)
            self.assertEqual(lock.read_bytes(), b"busy")
            lock.unlink()
        self.assertFalse(self.calls.exists())
        self.assertFalse(list(self.source.parent.glob("*.bak.dwg")))

    def test_only_explicit_save_uses_original_and_backs_up(self):
        self.call("run", "--save", "--cmd", "(princ)")
        backup, = self.source.parent.glob("*.bak.dwg")
        self.assertEqual(backup.read_bytes(), b"fixture")
        self.assertEqual(self.source.read_bytes(), b"edited")
        row, = self.history()
        self.assertEqual(Path(row[1]), self.source)
        self.assertFalse(row[3])

    def test_source_change_during_backup_cancels_save(self):
        copy = core.copy_new

        def change(src, dst):
            copy(src, dst)
            self.source.write_bytes(b"manual edit")

        with patch.object(core, "copy_new", side_effect=change):
            self.call("run", "--save", "--cmd", "(princ)", success=False)
        self.assertEqual(self.source.read_bytes(), b"manual edit")
        self.assertFalse(self.calls.exists())


if __name__ == "__main__":
    unittest.main()
