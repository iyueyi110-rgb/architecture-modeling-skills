#!/usr/bin/env python
"""
core.py — drive AutoCAD's headless engine (accoreconsole.exe) to read / edit / plot DWG files
without opening the AutoCAD window and without COM. Full AutoCAD is preferred (it can NETLOAD
dynblock.dll for dynamic blocks and tables); AutoCAD LT 2024+ also ships accoreconsole and works for plain LISP.

    python core.py info      <dwg>                         # layouts, units, entity counts, xrefs
    python core.py survey    <dwg> [--type MULTILEADER|TEXT|MTEXT|INSERT|DIMENSION|ALL] [--layer L] [--out f.txt]
    python core.py run       <dwg> --cmd '(…lisp…)' [--cmd …] [--file cmds.txt] [--save] [--readonly]
    python core.py plot      <dwg> --layout NAME [--out f.pdf] [--all] [--ctb monochrome.ctb]
    python core.py dxf       <dwg> [--out f.dxf]           # DXFOUT (so no one has to SAVEAS by hand)
    python core.py ctb       <dwg>                         # plot style per layout, whether it's installed, what's available
    python core.py exe                                     # which accoreconsole will be used

Every subcommand builds a .scr (CRLF), loads lisp/lib.lsp, runs accoreconsole from a SHORT temp dir,
and prints the filtered console. Only run --save opens the input DWG directly.
For isolated reads, repeat --xref FILE or --xref-map RELATIVE FILE to stage approved references.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(os.path.dirname(HERE), "lisp", "lib.lsp")
WORK = os.path.join(tempfile.gettempdir(), "cadcore")   # short path on purpose (AutoCAD chokes past ~260 chars)
MAXPATH = 240
TIMEOUT_OVERRIDE = None

PREFER_LT = False
DYNBLOCK_DLL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dotnet", "dynblock", "bin", "dynblock.dll")

CONFIG = os.path.join(os.path.dirname(HERE), "cadcore.json")   # optional configuration: {"accoreconsole": [paths], "prefer_lt": bool}

def load_config():
    if not os.path.exists(CONFIG):
        return {}
    try:
        with open(CONFIG, encoding="utf-8-sig") as src:
            return json.load(src)
    except Exception as e:
        print(f"WARN: could not read {CONFIG}: {e}")
        return {}

def find_exe():
    cfg = load_config()
    cands = [p for p in cfg.get("accoreconsole", []) if os.path.exists(p)]
    for root in (r"C:\Program Files\Autodesk", r"C:\Program Files (x86)\Autodesk"):
        cands += glob.glob(os.path.join(root, "*", "accoreconsole.exe"))
    cands = list({os.path.normcase(os.path.abspath(c)): os.path.abspath(c) for c in cands}.values())
    if not cands:
        sys.exit("accoreconsole.exe not found. Check the AutoCAD installation or configure the executable in cadcore.json.")
    # prefer full AutoCAD (its console can NETLOAD .NET plugins such as dynblock.dll), newest year first;
    # --lt, or "prefer_lt" in cadcore.json, flips that (e.g. to keep a full-version trial license untouched)
    lt = PREFER_LT or bool(cfg.get("prefer_lt"))
    def key(p):
        year = int((re.findall(r"(\d{4})", p) or ["0"])[-1])
        is_lt = "LT" in p.upper()
        return ((0 if is_lt else 1) if lt else (1 if is_lt else 0), -year)
    cands.sort(key=key)
    return cands[0]

def win(p):
    """absolute Windows path with forward slashes (what AutoCAD + LISP strings like)."""
    return os.path.abspath(p).replace("\\", "/")

def check_path(p, what):
    if len(os.path.abspath(p)) > MAXPATH:
        sys.exit(f"{what} path is {len(os.path.abspath(p))} chars; AutoCAD fails past ~260. Copy it somewhere short (e.g. {WORK}).")

def build_scr(lines, save=False):
    body = list(lines)
    if save:
        body.append("QSAVE")
    body.append(r'(princ "\nHL-COMMANDS-DONE\n")')
    return "\r\n".join(body) + "\r\n"


def new_file(path):
    path = Path(path)
    if os.path.lexists(path):
        sys.exit(f"Output exists, choose a new path: {path}")
    return path

def copy_new(src, dst):
    # 'xb' also protects a target created after preflight.
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(src, "rb") as f, dst.open("xb") as out:
        shutil.copyfileobj(f, out)

def stage_drawing(source, refs, root, mappings=()):
    # Keys model the DWG's relative directory tree. Values are the actual files to copy.
    files = {source: source}
    for xref in refs:
        ref = Path(os.path.abspath(source.parent / xref))
        if not ref.is_file():
            sys.exit(f"Missing reference: {ref}")
        files[ref] = ref
    for relative, filename in mappings:
        rel, original = Path(relative), Path(filename)
        if rel.anchor or not rel.name or rel.name == ".." or re.search(r'[<>:"|?*\x00-\x1f]', relative):
            sys.exit(f"Expected a relative DWG reference path: {relative}")
        if not original.is_file():
            sys.exit(f"Missing reference: {original}")
        logical = source.parent
        for part in rel.parts:
            if part == ".." and logical != logical.parent:
                logical = logical.parent
            elif part.endswith((".", " ")) or Path(part).is_reserved():
                sys.exit(f"Unsafe DWG reference path: {relative}")
            else:
                logical /= part
        if logical in files:
            sys.exit(f"Conflicting input path: {relative}")
        files[logical] = original
    try:
        common = Path(os.path.commonpath([p.parent for p in files]))
    except ValueError:
        sys.exit("For a file on another volume use --xref-map RELATIVE FILE with the DWG's relative path")
    for logical, original in files.items():
        target = root / logical.relative_to(common)
        if not target.resolve().is_relative_to(root.resolve()):
            sys.exit(f"Reference outside staging directory: {logical}")
        check_path(target, "Isolated input")
        copy_new(original, target)
    return root / source.relative_to(common)

def identity(source):
    stat = source.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns

def check_locks(source):
    for ext in (".dwl", ".dwl2"):
        lock = source.with_suffix(ext)
        if os.path.lexists(lock):
            sys.exit(f"DWG lock present, do not delete it: {lock}")

def lisp_value(text):
    # Data arguments are not executable expressions. --cmd, --file and --pre remain trusted inputs.
    if any(ch in text for ch in '\r\n\x00'):
        sys.exit("Unexpected line break in a script argument")
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'

def decode_console(data):
    # Decode each stream independently. Stripping NUL bytes corrupts non-ASCII layout names.
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    if b"\n\x00" in data or b"\r\x00" in data:
        return data.decode("utf-16-le", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Some localized Windows engines write the active ANSI code page, not UTF-8.
        return data.decode("mbcs" if os.name == "nt" else "gb18030", "replace")

def run_core(a, scr_text, timeout=600, tag="job"):
    timeout = TIMEOUT_OVERRIDE or timeout
    exe = find_exe()
    print("engine:", exe)
    if "LT" in exe.upper() and "NETLOAD" in scr_text:
        print("WARN: --dyn needs full AutoCAD; AutoCAD LT cannot NETLOAD dynblock.dll")
    check_path(a.dwg, "DWG")
    scr = a.work / (tag + ".scr")
    # accoreconsole can continue after a rejected LOAD. Dispatch commands (including
    # QSAVE) only if this library finished loading in this very process.
    commands = a.work / (tag + "-commands.scr")
    bootstrap = ["FILEDIA 0", "CMDECHO 0", "(setq hl-lib-ready nil)",
                 f'(load "{win(LIB)}" nil)',
                 f'(if hl-lib-ready (command "_.SCRIPT" "{win(commands)}"))']
    # Without a BOM, localized accoreconsole reads .scr as ANSI and corrupts Chinese paths.
    for script, contents in ((scr, "\r\n".join(bootstrap) + "\r\n"), (commands, scr_text)):
        check_path(script, "Script")
        with script.open("x", encoding="utf-8-sig", newline="") as f:
            f.write(contents)
    args = [exe, "/i", win(a.dwg), "/s", win(scr), "/l", "en-US"]
    if a.save:
        check_locks(a.source)
        if not a.no_backup:
            bak = new_file(str(a.source) + time.strftime(".%y%m%d_%H%M%S.bak.dwg"))
            copy_new(a.source, bak)
            print("backup ->", bak)
        check_locks(a.source)
        if identity(a.source) != a.initial_stat:
            sys.exit("Source changed before save. Inspect the DWG and retry only after verification.")
    else:
        args.append("/readonly")
    t0 = time.monotonic()
    # No sweeping or truncating logs in the source directory, including on timeout.
    p = subprocess.Popen(args, cwd=a.work, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        so, se = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        p.communicate()
        sys.exit(f"accoreconsole timed out after {timeout}s. Verify the drawing before retrying.")
    out = decode_console(so) + "\n" + decode_console(se)
    if p.returncode:
        show(out, a.verbose)
        sys.exit(f"accoreconsole exited with {p.returncode}. Verify the drawing before retrying.")
    if not re.search(r"(?m)^HL-LIB LOADED\r?$", out):
        show(out, a.verbose)
        sys.exit(f"Helper library did not load. Check file encoding and approved TRUSTEDPATHS for {Path(LIB).parent}. Verify the drawing before retrying.")
    if not re.search(r"(?m)^HL-COMMANDS-DONE\r?$", out):
        show(out, a.verbose)
        sys.exit("Command script did not finish. Inspect the drawing before retrying.")
    return out, time.monotonic() - t0

NOISE = re.compile(r"^(CoreHeartBeat|Loading AEC|Substituting \[|Regenerating|AutoCAD menu|Redirect stdout|AcCoreConsole:|AutoCAD Core Engine|Execution Path|Current Directory|Version Number|LogFilePath|\*\*\*\* System Variable|\d+ of the monitored|Command: *$|Command: Enter BACKSPACE|Enter new value for (FILEDIA|CMDECHO)|C:\\Program Files|Command: \(load |Command: FILEDIA|Command: CMDECHO|Command: 0$)")

CONSOLE_ERROR = re.compile(r"ErrorStatus|Improper drawing name|;\s*错误[:：]|未知命令|error:|; error|Unknown command|\bInvalid\b|\*Cancel\*|\bUnable to\b|timed out| FAIL\r?$", re.I | re.M)

def show(out, verbose=False):
    bad = False
    for ln in out.splitlines():
        s = ln.strip()
        if not s:
            continue
        if not verbose and NOISE.match(s):
            continue
        if CONSOLE_ERROR.search(s):
            bad = True
        if re.search(r"cannot be found|is unloaded", s):
            s = "WARN xref: " + s
        print(s)
    return bad

# ---------- subcommands ----------
def cmd_exe(a):
    print(find_exe())

def cmd_info(a):
    out, dt = run_core(a, build_scr(['(hl-info)']), tag="info")
    bad = show(out, a.verbose)
    print(f"[{dt:.1f}s]")
    sys.exit(1 if bad or "ENTITIES|" not in out or "XREF-CHECK-DONE" not in out else 0)

def cmd_survey(a):
    dest = new_file(a.out or Path(WORK) / (a.work.name + "-survey.txt"))
    report = a.work / "survey.txt"
    args = map(lisp_value, (win(report), a.type.upper(), a.layer or "*"))
    out, dt = run_core(a, build_scr([f'(hl-survey {" ".join(args)})']), tag="survey")
    if show(out, a.verbose) or not report.is_file() or not re.search(r"(?m)^SURVEY ", out):
        sys.exit("Survey failed or incomplete")
    # Legacy AutoLISP uses the Windows ANSI code page. Normalize in staging first.
    charset = ("mbcs" if os.name == "nt" else "gb18030") if "SURVEY-ANSI" in out.splitlines() else "utf-8"
    normalized = a.work / "survey-utf8.txt"
    with report.open(encoding=charset, newline="") as src, normalized.open("x", encoding="utf-8", newline="") as dst:
        n = 0
        for line in src:
            dst.write(line)
            n += 1
    copy_new(normalized, dest)
    print(f"[{dt:.1f}s] -> {dest} ({n} rows)  columns: handle|type|layer|space|xmin,ymin,xmax,ymax|name|attrs|text")
    if a.print:
        print(dest.read_text(encoding="utf-8"))

def cmd_run(a):
    lines = list(a.cmd or [])
    if a.file:
        with open(a.file, encoding="utf-8-sig") as f:
            lines += [l.rstrip("\r\n") for l in f if l.strip()]
    if not lines:
        sys.exit("nothing to run: give --cmd '(…)' or --file")
    if a.dyn:
        if not os.path.isfile(DYNBLOCK_DLL):
            sys.exit("--dyn requires a local build for your AutoCAD version. See dotnet/dynblock/README.md.")
        lines.insert(0, f'(command "_.NETLOAD" "{win(DYNBLOCK_DLL)}")')      # dynamic-block helper; full AutoCAD only
    if a.no_backup and not a.save:
        sys.exit("--no-backup applies only to an explicitly authorized --save")
    if a.save and a.readonly:
        sys.exit("--save and --readonly contradict")

    out, dt = run_core(a, build_scr(lines, save=a.save), tag="run")
    bad = show(out, a.verbose)
    print(f"[{dt:.1f}s]", "QSAVE requested; verify on disk" if a.save else "isolated copy only")
    sys.exit(1 if bad else 0)

def ctb_info(a):
    out, _ = run_core(a, build_scr(['(hl-ctb-report)', '(hl-xrefs)']), tag="ctb")
    directory = re.search(r"^CTBDIR\|([^\r\n]*)", out, re.M)
    if CONSOLE_ERROR.search(out) or not directory or not re.search(r"^XREF-CHECK-DONE\b", out, re.M):
        show(out, a.verbose)
        sys.exit("Layout / reference check failed")
    d = directory[1].strip()
    lays = {m[1].strip(): m[2].strip() for m in re.finditer(r"^CTB\|([^|\r\n]+)\|([^\r\n]*)", out, re.M)}
    # BLOCK flag 32 indicates resolution only. Never infer an intentional unload from its absence.
    confirmed = {name.lower() for name in a.confirmed_unloaded}
    missing = []
    for line in out.splitlines():
        if not line.startswith("XREF|"):
            continue
        # A nested block name can contain '|'. A Windows filename cannot.
        parts = line[5:].rsplit("|", 2)
        if len(parts) != 3 or not parts[0] or parts[2] not in ("resolved", "NOT-resolved"):
            sys.exit(f"Incomplete reference record: {line}")
        name, path, status = parts
        if status == "resolved":
            continue
        if name.lower() in confirmed:
            confirmed.remove(name.lower())
            print("Unresolved xref (confirmed intentionally unloaded):", name, path)
        else:
            missing.append(name)
            print("Unresolved xref:", name, path)
    if confirmed:
        sys.exit("Not found among unresolved xrefs: " + ", ".join(sorted(confirmed)))
    avail = sorted(f for f in (os.listdir(d) if d and os.path.isdir(d) else []) if f.lower().endswith((".ctb", ".stb")))
    return {"dir": d, "layouts": lays, "available": avail, "unresolved": missing}

def has_style(name, avail):
    return (not name) or name.lower() == "none" or name.lower() in (x.lower() for x in avail)

def cmd_ctb(a):
    info = ctb_info(a)
    print("Plot Styles folder:", info["dir"] or "(unknown)")
    missing = bool(info["unresolved"])
    for lay, st in info["layouts"].items():
        ok = has_style(st, info["available"])
        missing = missing or not ok
        print(f"  {lay}  ->  {st or '(none)'}" + ("" if ok else "   MISSING on this machine"))
    print("available:", ", ".join(info["available"]) or "(none found)")
    sys.exit(1 if missing else 0)

def cmd_plot(a):
    info = ctb_info(a)        # one quick read: layout names + their plot styles + what is installed
    if info["unresolved"]:
        sys.exit("Plot stopped: supply unresolved references with --xref or --xref-map and check again")
    if a.all and (a.layout or a.out):
        sys.exit("Use --all with --outdir, not --layout or --out")
    if a.all:
        layouts = list(info["layouts"])
        if not layouts:
            sys.exit("no paper-space layouts found")
        print("layouts:", layouts)
    else:
        if not a.layout:
            sys.exit("give --layout NAME or --all (see `info` for names)")
        if a.layout not in info["layouts"]:
            sys.exit("Unknown layout. Use the full name reported by ctb.")
        layouts = [a.layout]
    if a.ctb:
        if not has_style(a.ctb, info["available"]):
            sys.exit(f"plot style '{a.ctb}' is not in {info['dir']}. Available: {', '.join(info['available'])}")
        print(f"plot style for this plot: {a.ctb} (drawing not changed)")
    else:
        miss = [(l, info["layouts"].get(l, "")) for l in layouts if not has_style(info["layouts"].get(l, ""), info["available"])]
        for l, st in miss:
            print(f"MISSING plot style: layout '{l}' uses '{st}', which is not in {info['dir']}")
        if miss and not a.allow_missing_ctb:
            sys.exit("Stopped: line weights / colors would be wrong. Copy the CTB into the Plot Styles folder, "
                     "or pass --ctb <name> (available: " + ", ".join(info["available"]) + "), or --allow-missing-ctb.")

    outdir = Path(a.outdir) if a.outdir else a.source.parent
    outputs = []
    lines = ["BACKGROUNDPLOT 0", *(a.pre or [])]
    if lines[-1].strip() != "(freeze-off-layers)":
        lines.append("(freeze-off-layers)")
    for i, lay in enumerate(layouts):
        if not a.out and re.search(r'[<>:"/\\|?*\x00-\x1f]', lay):
            sys.exit("Layout needs a safe filename. Plot it separately with --out.")
        dst = new_file(a.out or outdir / f"{a.source.stem}-{lay}.pdf")
        if dst.suffix.lower() != ".pdf":
            sys.exit("Expected a .pdf output")
        tmp = a.work / f"sheet-{i}.pdf"
        outputs.append((tmp, dst))
        plot = f'(command "-PLOT" "N" {lisp_value(lay)} "" {lisp_value(a.device)} "{win(tmp)}" "N" "Y")'
        if a.ctb:
            plot = f'(if (hl-set-ctb {lisp_value(lay)} {lisp_value(a.ctb)}) {plot})'
        lines.append(plot)
    if len({dst for tmp, dst in outputs}) < len(outputs):
        sys.exit("Duplicate plot filenames")
    out, dt = run_core(a, build_scr(lines), timeout=1200, tag="plot")
    if show(out, a.verbose) or "HL-FREEZE-FAILED" in out or not re.search(r"(?m)^HL-FREEZE-OK\b", out):
        sys.exit("Plot, style or OFF-layer verification failed. No PDF published.")
    for tmp, dst in outputs:
        if not tmp.is_file() or tmp.stat().st_size == 0:
            sys.exit(f"Missing or empty plot for {dst}")
        with tmp.open("rb") as sheet:
            if sheet.read(5) != b"%PDF-":
                sys.exit(f"Not a PDF: {dst}")
    for tmp, dst in outputs:
        copy_new(tmp, dst)
        print("OK", dst)
    print(f"[{dt:.1f}s]")

def cmd_dxf(a):
    dest = new_file(a.out or a.source.with_suffix(".dxf"))
    if dest.suffix.lower() != ".dxf":
        sys.exit("Expected a .dxf output")
    tmp = a.work / "drawing.dxf"
    lines = [f'(command "_.DXFOUT" "{win(tmp)}" "16")']
    out, dt = run_core(a, build_scr(lines), timeout=900, tag="dxf")
    if show(out, a.verbose) or not tmp.is_file() or not tmp.stat().st_size:
        sys.exit("DXF export failed or empty")
    copy_new(tmp, dest)
    print(f"[{dt:.1f}s] OK", dest)

def execute(a):
    if a.sub == "exe":
        return cmd_exe(a)
    a.source = Path(os.path.abspath(a.dwg))
    if not a.source.is_file():
        sys.exit(f"Drawing not found: {a.source}")
    a.save = getattr(a, "save", False)
    if a.save and (a.xref or a.xref_map):
        sys.exit("--xref and --xref-map are for isolated reads only; --save uses the original references")
    a.initial_stat = identity(a.source)
    os.makedirs(WORK, exist_ok=True)
    job = tempfile.TemporaryDirectory(dir=WORK, prefix="job-")
    a.work = Path(job.name)
    try:
        a.dwg = a.source if a.save else stage_drawing(a.source, a.xref, a.work / "input", a.xref_map)
        print("source:", a.source, "(in place)" if a.save else "(isolated copy)")
        a.fn(a)
    finally:
        # A background Autodesk component may briefly retain a handle to its working directory.
        for delay in (0, 0.2, 0.8):
            if delay:
                time.sleep(delay)
            try:
                job.cleanup()
                break
            except PermissionError:
                if delay == 0.8:
                    print(f"WARN: AutoCAD still holds temporary files. Inspect {a.work}", file=sys.stderr)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="sub", required=True)
    sub.add_parser("exe").set_defaults(fn=cmd_exe)
    def common(p):
        p.add_argument("--full", action="store_true", help="use full AutoCAD's accoreconsole (the default; kept for old scripts)")
        p.add_argument("--lt", action="store_true", help="prefer AutoCAD LT's accoreconsole (plain LISP only; no --dyn)")
        p.add_argument("--dyn", action="store_true", help="NETLOAD dotnet/dynblock/bin/dynblock.dll first (full AutoCAD only): (dynget h) (dynallowed h prop) (dynset h prop val)")
        p.add_argument("--xref", action="append", default=[], help="stage one approved relative reference alongside the DWG, repeatable; relative to the source drawing")
        p.add_argument("--xref-map", action="append", nargs=2, default=[], metavar=("RELATIVE", "FILE"),
                       help="stage FILE at a stored relative DWG reference path, repeatable; no absolute references rewritten")
        p.add_argument("dwg"); p.add_argument("-v", "--verbose", action="store_true", help="show AutoCAD's full console")
        p.add_argument("--timeout", type=int, help="seconds before accoreconsole is killed (default 600, plot/dxf longer)")
    p = sub.add_parser("info"); common(p); p.set_defaults(fn=cmd_info)
    p = sub.add_parser("survey"); common(p)
    p.add_argument("--type", default="ALL"); p.add_argument("--layer"); p.add_argument("--out"); p.add_argument("--print", action="store_true")
    p.set_defaults(fn=cmd_survey)
    p = sub.add_parser("run"); common(p)
    p.add_argument("--cmd", action="append", help="one LISP expression or command line; repeatable")
    p.add_argument("--file", help="text file, one script line per row")
    p.add_argument("--save", action="store_true", help="QSAVE at the end (makes a timestamped backup copy first)")
    p.add_argument("--no-backup", action="store_true", help="skip the DWG backup only with explicit authorization for this edit")
    p.add_argument("--readonly", action="store_true")
    p.set_defaults(fn=cmd_run)
    def plot_options(p):
        common(p)
        p.add_argument("--confirmed-unloaded", action="append", default=[], metavar="NAME",
                       help="accept one unresolved xref by exact block name only after confirming intentional unload; repeatable")
    p = sub.add_parser("plot"); plot_options(p)
    p.add_argument("--layout"); p.add_argument("--all", action="store_true"); p.add_argument("--out"); p.add_argument("--outdir")
    p.add_argument("--device", default="DWG To PDF.pc3")
    p.add_argument("--pre", action="append", help="LISP line(s) executed before -PLOT, e.g. (command \"_.-LAYER\" \"_F\" \"A-ANNO-REVS-*\" \"\"); repeatable; nothing is saved")
    p.add_argument("--ctb", help="plot style table for this plot only (e.g. monochrome.ctb); the drawing is not changed")
    p.add_argument("--allow-missing-ctb", action="store_true", help="plot even if the layout's plot style file is missing on this machine")
    p.set_defaults(fn=cmd_plot)
    p = sub.add_parser("ctb"); plot_options(p); p.set_defaults(fn=cmd_ctb)
    p = sub.add_parser("dxf"); common(p); p.add_argument("--out"); p.set_defaults(fn=cmd_dxf)
    a = ap.parse_args()
    global TIMEOUT_OVERRIDE
    TIMEOUT_OVERRIDE = getattr(a, "timeout", None)
    global PREFER_LT
    PREFER_LT = getattr(a, "lt", False) and not getattr(a, "dyn", False)
    try:
        execute(a)
    except (OSError, UnicodeError) as exc:
        sys.exit(f"File or process error: {exc}")

if __name__ == "__main__":
    main()
