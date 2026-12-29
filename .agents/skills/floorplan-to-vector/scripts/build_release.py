#!/usr/bin/env python3
"""Verify official wheels and build deterministic releases using only stdlib.

Run --metadata-only while preparing the repository. Run without that switch
only after README, installers, examples, tests, CI and native sources are ready.
No wheel code is imported or executed by this program.
"""
from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from email.parser import BytesParser
from email.policy import default
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
TOP = "floorplan-to-vector"
PINS = "requirements-win-py312-pins.txt"
LOCK = "requirements-win-py312.lock"
GENERATED = (LOCK, "DEPENDENCIES.json", "THIRD_PARTY_NOTICES.md")
ROOT_FILES = frozenset({"README.md", "LICENSE", "VERSION", "SKILL.md",
    "requirements.txt", "requirements-dev.txt", PINS, LOCK, "DEPENDENCIES.json",
    "THIRD_PARTY_NOTICES.md", ".gitignore", ".gitattributes"})
SCRIPT_FILES = frozenset({"scripts/vectorize_plan.py", "scripts/install.py",
    "scripts/build_release.py", "scripts/requirements.txt"})
ENGINE_FILES = frozenset({"__init__.py", "colors.json", "engine_manifest.json",
    "exporters.py", "geometry.py", "mask_extraction.py", "scaling.py", "source_evidence.py"})
EXAMPLE_FILES = frozenset({"examples/generate_synthetic.py", "examples/README.md",
    "examples/synthetic/calibration.json", "examples/synthetic/floorplan.json",
    "examples/synthetic/geometry-options.json", "examples/synthetic/hints.json",
    "examples/synthetic/semantic.png", "examples/synthetic/source.png"})
REQUIRED = ("README.md", "LICENSE", "VERSION", "SKILL.md", "requirements.txt",
    "requirements-dev.txt", PINS, *GENERATED, "agents/openai.yaml",
    "references/schema.md", "references/cli.md", "references/bps-integration.md",
    "scripts/install.py", "scripts/vectorize_plan.py", "scripts/build_release.py",
    ".github/workflows/ci.yml", "tests/conftest.py", "tests/test_vector_geometry.py",
    "tests/test_vector_exporters.py", "tests/test_source_evidence.py",
    "tests/test_floorplan_thickness_sampling.py")
FORBIDDEN = frozenset({".git", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "dist", "output", "outputs", "node_modules"})
ENV = {"python_version": "3.12", "python_full_version": "3.12.0",
    "implementation_name": "cpython", "implementation_version": "3.12.0",
    "os_name": "nt", "sys_platform": "win32", "platform_machine": "AMD64",
    "platform_python_implementation": "CPython", "platform_system": "Windows",
    "platform_release": "10", "platform_version": "10.0", "extra": ""}
VERSION_MARKERS = {"python_version", "python_full_version", "implementation_version"}
PERSONAL_PATH = re.compile(r"(?i)(?:[a-z]:[/\\]Users[/\\]|/Users/|/home/)[A-Za-z0-9][^\s/\\\"']*")
LICENSE_NAME = re.compile(r"^(?:licen[sc]e|copying|notice|authors)(?:[0-9._-].*)?$", re.I)
SOURCE_HOSTS = frozenset({"download.osgeo.org", "github.com", "codeload.github.com",
    "raw.githubusercontent.com", "ffmpeg.org", "www.ffmpeg.org", "files.pythonhosted.org",
    "aomedia.googlesource.com", "chromium.googlesource.com"})
NATIVE_NOTES = {
    "shapely": "Includes dynamically linked GEOS (LGPL-2.1) and a Microsoft runtime notice; retain LICENSE_GEOS and LICENSE_win32. GEOS corresponding source/build evidence is in the offline archive's third_party_sources directory.",
    "opencv-python-headless": "The wheel includes OpenCV and a separately loaded FFmpeg DLL. Preserve both LICENSE.txt and the complete LICENSE-3RD-PARTY.txt. FFmpeg corresponding source/build evidence is supplied under third_party_sources in the offline archive; this is not an MIT-only binary.",
    "numpy": "The wheel license also covers OpenBLAS, LAPACK, GCC runtime material and the GCC Runtime Library Exception. Retain the entire license, including the exception; the Python project's headline license is not the complete native-library notice.",
    "scipy": "The wheel includes OpenBLAS/LAPACK and GCC runtime notices with the GCC Runtime Library Exception, plus component licenses for pocketfft, ARPACK, Qhull and uarray.",
    "pillow": "The wheel license includes native image/font library notices (including FreeType and libjpeg-turbo). Preserve its full bundled license, not only the MIT-CMU heading.",
    "fonttools": "LICENSE.external contains additional third-party/font licensing notices and accompanies the main license.",
    "certifi": "The CA bundle is distributed under MPL-2.0. The exact official source distribution URL and SHA256 are recorded in DEPENDENCIES.json; any mirrored source is indexed in third_party_sources/SOURCES.json.",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def safe_relative(name: str) -> str:
    """Accept a portable relative file path, including on Windows."""
    p = PurePosixPath(name)
    if not name or "\\" in name or ":" in name or p.is_absolute() or any(part in {"", ".", ".."} for part in name.split("/")):
        raise ValueError(f"Unsafe relative archive path: {name!r}")
    if any(part.rstrip(" .") != part for part in p.parts):
        raise ValueError(f"Ambiguous Windows archive path: {name!r}")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
    if any(part.split(".")[0].upper() in reserved for part in p.parts):
        raise ValueError(f"Windows reserved archive path: {name!r}")
    return p.as_posix()


def checked_path(root: Path, name: str) -> Path:
    name = safe_relative(name)
    p = root / name
    for ancestor in [p, *p.parents]:
        if ancestor == root.parent:
            break
        if ancestor.is_symlink() or (hasattr(ancestor, "is_junction") and ancestor.is_junction()):
            raise ValueError(f"Symlink/junction is not distributable: {name}")
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes repository: {name}")
    if not p.is_file():
        raise ValueError(f"Required file is missing: {name}")
    return p


def read_pins() -> dict[str, str]:
    pins = {}
    for raw in checked_path(ROOT, PINS).read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+!-]+)", line)
        if not match:
            raise ValueError(f"Only exact name==version pins are supported: {line}")
        name, version = canonical(match[1]), match[2]
        if name in pins:
            raise ValueError(f"Duplicate dependency pin: {name}")
        pins[name] = version
    if not pins:
        raise ValueError("Dependency pins are empty")
    return pins


def compatible_tag(tag: str) -> bool:
    python, abi, platform = tag.strip().split("-")
    if platform == "any" and abi == "none":
        return bool({"py3", "py312"} & set(python.split(".")))
    if platform != "win_amd64":
        return False
    if python == abi == "cp312":
        return True
    match = re.fullmatch(r"cp3([0-9]+)", python)
    return bool(abi == "abi3" and match and int(match[1]) <= 12)


def inspect_wheel(path: Path) -> tuple[dict, dict[str, bytes]]:
    checked_path(ROOT, path.relative_to(ROOT).as_posix())
    licenses = {}
    with ZipFile(path) as archive:
        names = []
        lowered = set()
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = safe_relative(info.filename)
            if name.casefold() in lowered or stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f"Duplicate/case-colliding path or symlink in {path.name}: {name}")
            lowered.add(name.casefold())
            names.append(name)
        metadata = [n for n in names if n.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise ValueError(f"Expected one wheel METADATA: {path.name}")
        prefix = metadata[0].rsplit("/", 1)[0]
        m = BytesParser(policy=default).parsebytes(archive.read(metadata[0]))
        w = BytesParser(policy=default).parsebytes(archive.read(prefix + "/WHEEL"))
        tags = w.get_all("Tag", [])
        if not tags or not any(compatible_tag(t) for t in tags):
            raise ValueError(f"Wheel is not Windows x64 / CPython 3.12 compatible: {path.name}")
        name, version = canonical(str(m["Name"])), str(m["Version"])
        destination_prefix = f"THIRD_PARTY_LICENSES/{name}-{version}"
        for member in names:
            if LICENSE_NAME.fullmatch(PurePosixPath(member).name) or member.startswith(prefix + "/licenses/"):
                data = archive.read(member)
                if len(data) > 8 * 1024 * 1024 or b"\x00" in data:
                    raise ValueError(f"Unexpected binary or oversized license: {path.name}:{member}")
                licenses[f"{destination_prefix}/{member}"] = data
        if not licenses:
            raise ValueError(f"No original license/notice found in {path.name}")
        classifiers = [str(c) for c in m.get_all("Classifier", []) if str(c).startswith("License ::")]
        result = {"name": name, "metadata_name": str(m["Name"]), "version": version,
            "wheel": "wheelhouse/" + path.name, "filename": path.name,
            "size_bytes": path.stat().st_size, "sha256": file_digest(path), "tags": tags,
            "requires_python": str(m.get("Requires-Python", "")),
            "requires_dist": [str(v) for v in m.get_all("Requires-Dist", [])],
            "license_expression": str(m.get("License-Expression", "")),
            "license_metadata": str(m.get("License", "")), "license_classifiers": classifiers,
            "license_files": [{"path": n, "sha256": digest(data), "size_bytes": len(data)} for n, data in sorted(licenses.items())],
            "project_urls": [str(v) for v in m.get_all("Project-URL", [])],
            "native_library_notice": NATIVE_NOTES.get(name, "")}
    return result, licenses


def verify_pypi(package: dict) -> dict:
    url = f"https://pypi.org/pypi/{quote(package['name'])}/{quote(package['version'])}/json"
    request = Request(url, headers={"User-Agent": "floorplan-to-vector-release/0.1.0", "Accept": "application/json"})
    with urlopen(request, timeout=60) as response:
        if urlparse(response.url).hostname != "pypi.org":
            raise ValueError("PyPI metadata redirected outside pypi.org")
        data = json.load(response)
    matches = [p for p in data.get("urls", []) if p["filename"] == package["filename"] and p["packagetype"] == "bdist_wheel"]
    if len(matches) != 1 or matches[0]["digests"]["sha256"] != package["sha256"]:
        raise ValueError(f"Official PyPI SHA256 mismatch/missing file: {package['filename']}")
    match = matches[0]
    if match.get("yanked"):
        raise ValueError(f"Refusing yanked wheel: {package['filename']}")
    if match["size"] != package["size_bytes"] or urlparse(match["url"]).hostname != "files.pythonhosted.org":
        raise ValueError(f"Unexpected official wheel size or download host: {package['filename']}")
    return {**package, "pypi_json_url": url, "official_url": match["url"],
        "official_sha256_verified": True,
        "source_distributions": [{"filename": item["filename"], "url": item["url"],
            "sha256": item["digests"]["sha256"], "size_bytes": item["size"]}
            for item in data.get("urls", []) if item["packagetype"] == "sdist"],
        "pypi_project_urls": data.get("info", {}).get("project_urls") or {}}


def numeric_version(value: str) -> tuple[int, ...]:
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
        raise ValueError(f"Unsupported version syntax in locked closure: {value}")
    parts = tuple(map(int, value.split(".")))
    return parts + (0,) * (8 - len(parts))


def marker_applies(expression: str) -> bool:
    """Evaluate the limited PEP 508 marker grammar used by this exact release.

    AST nodes are interpreted explicitly; no eval(), calls or attributes. Any
    unsupported marker fails closed instead of silently dropping a dependency.
    """
    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name) and node.id in ENV:
            return ENV[node.id]
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            values = [bool(visit(v)) for v in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = visit(node.left), visit(node.comparators[0])
            operator = node.ops[0]
            if isinstance(operator, ast.In): return left in right
            if isinstance(operator, ast.NotIn): return left not in right
            if any(isinstance(n, ast.Name) and n.id in VERSION_MARKERS for n in (node.left, node.comparators[0])):
                left, right = numeric_version(left), numeric_version(right)
            if isinstance(operator, ast.Eq): return left == right
            if isinstance(operator, ast.NotEq): return left != right
            if isinstance(operator, ast.Lt): return left < right
            if isinstance(operator, ast.LtE): return left <= right
            if isinstance(operator, ast.Gt): return left > right
            if isinstance(operator, ast.GtE): return left >= right
        raise ValueError(f"Unsupported dependency marker: {expression}")
    return bool(visit(ast.parse(expression.strip(), mode="eval")))


def satisfies(version: str, specifiers: str) -> bool:
    for spec in specifiers.strip().strip("()").split(","):
        spec = spec.strip()
        if not spec: continue
        match = re.fullmatch(r"(===|==|!=|>=|<=|~=|>|<)\s*([0-9]+(?:\.[0-9]+)*(?:\.\*)?)", spec)
        if not match: raise ValueError(f"Unsupported locked dependency specifier: {spec}")
        op, expected = match.groups()
        if expected.endswith(".*"):
            if op not in {"==", "!="}: raise ValueError(spec)
            equal = version == expected[:-2] or version.startswith(expected[:-1])
            if equal != (op == "=="): return False
            continue
        actual_v, expected_v = numeric_version(version), numeric_version(expected)
        okay = {"==": actual_v == expected_v, "===": version == expected, "!=": actual_v != expected_v,
                ">=": actual_v >= expected_v, "<=": actual_v <= expected_v,
                ">": actual_v > expected_v, "<": actual_v < expected_v}
        if op == "~=":
            pieces = list(map(int, expected.split(".")))
            if len(pieces) < 2: raise ValueError(spec)
            ceiling = pieces[:-1]; ceiling[-1] += 1
            passed = expected_v <= actual_v < numeric_version(".".join(map(str, ceiling)))
        else: passed = okay[op]
        if not passed: return False
    return True


def validate_closure(packages: list[dict], pins: dict[str, str]) -> None:
    for package in packages:
        if package["requires_python"] and not satisfies(ENV["python_full_version"], package["requires_python"]):
            raise ValueError(f"Python 3.12 violates Requires-Python: {package['name']}")
        active = []
        for requirement in package["requires_dist"]:
            base, _, marker = requirement.partition(";")
            if marker and not marker_applies(marker): continue
            match = re.fullmatch(r"\s*([A-Za-z0-9_.-]+)(\[[^]]+\])?\s*(.*?)\s*", base)
            if not match or match[2]:
                raise ValueError(f"Unsupported active dependency/extras: {requirement}")
            name, spec = canonical(match[1]), match[3]
            if name not in pins or not satisfies(pins[name], spec):
                raise ValueError(f"Incomplete/incompatible closure: {package['name']} requires {requirement}")
            active.append({"name": name, "version": pins[name], "requirement": requirement})
        package["active_requirements_for_target"] = active


def source_index() -> tuple[dict | list, list[dict]]:
    data = json.loads(checked_path(ROOT, "third_party_sources/SOURCES.json").read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("sources", [])
    if not isinstance(entries, list): raise ValueError("SOURCES.json requires a sources array")
    seen = set()
    for item in entries:
        name = safe_relative(item["file"])
        if name.casefold() in seen: raise ValueError(f"Duplicate source path: {name}")
        seen.add(name.casefold())
        if not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]): raise ValueError(f"Invalid pinned source SHA256: {name}")
        url = urlparse(item["url"])
        if url.scheme != "https" or url.hostname not in SOURCE_HOSTS or url.username or url.password:
            raise ValueError(f"Source URL must be an allowlisted official HTTPS URL: {name}")
    return data, entries


def fetch_sources() -> None:
    _, entries = source_index()
    for item in entries:
        rel = "third_party_sources/" + safe_relative(item["file"])
        target = ROOT / rel
        if target.exists():
            checked_path(ROOT, rel)
            if file_digest(target) != item["sha256"]:
                raise ValueError(f"Existing source hash mismatch; refusing overwrite: {rel}")
            continue
        for parent in [target.parent, *target.parents]:
            if parent == ROOT.parent: break
            if parent.is_symlink() or (hasattr(parent, "is_junction") and parent.is_junction()):
                raise ValueError(f"Unsafe source destination: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".download")
        request = Request(item["url"], headers={"User-Agent": "floorplan-to-vector-release/0.1.0"})
        # Exclusive creation also prevents an unexpected link or stale file
        # from being overwritten. Downloads are never executed or extracted.
        with urlopen(request, timeout=120) as response, temporary.open("xb") as stream:
            final = urlparse(response.url)
            if final.scheme != "https" or final.hostname not in SOURCE_HOSTS:
                raise ValueError(f"Source redirected outside official host allowlist: {rel}")
            shutil.copyfileobj(response, stream, length=1024 * 1024)
        if file_digest(temporary) != item["sha256"]:
            raise ValueError(f"Downloaded source SHA256 mismatch: {rel}; untrusted .download file retained, not packaged")
        temporary.replace(target)
        print(f"Fetched verified source: {item['file']}")


def read_native_sources(required: bool) -> tuple[list[dict], dict[str, bytes]]:
    index = ROOT / "third_party_sources/SOURCES.json"
    if not index.exists():
        if required: raise ValueError("Missing third_party_sources/SOURCES.json with GEOS/FFmpeg corresponding sources")
        return [], {}
    data, entries = source_index()
    if required and isinstance(data, dict) and data.get("unresolved"):
        raise ValueError("Native source manifest has unresolved items")
    files = {"third_party_sources/SOURCES.json": index.read_bytes()}
    source_readme = ROOT / "third_party_sources/README.md"
    if source_readme.exists():
        files["third_party_sources/README.md"] = checked_path(ROOT, "third_party_sources/README.md").read_bytes()
    for item in entries:
        rel = "third_party_sources/" + safe_relative(item["file"])
        if not (ROOT / rel).exists() and not required: continue
        path = checked_path(ROOT, rel)
        if file_digest(path) != item["sha256"]: raise ValueError(f"Source SHA256 mismatch: {rel}")
        if urlparse(item["url"]).scheme != "https": raise ValueError(f"Source URL must use HTTPS: {rel}")
        files[rel] = path.read_bytes()
    if required:
        components = {str(i.get("component", "")).lower() for i in entries if re.search(r"\.(?:zip|tar\.(?:gz|bz2|xz))$", i["file"])}
        if not {"geos", "ffmpeg"}.issubset(components):
            raise ValueError("GEOS and FFmpeg corresponding source packages must accompany offline wheels")
    return entries, files


def license_summary(package: dict) -> str:
    if package["license_expression"]: return package["license_expression"]
    license = package["license_metadata"].strip()
    if license and len(license) < 100: return license
    if package["license_classifiers"]:
        return "; ".join(c.rsplit(" :: ", 1)[-1] for c in package["license_classifiers"])
    return "See original license text"


def write_metadata(packages: list[dict], licenses: dict[str, bytes], sources: list[dict]) -> dict:
    version = checked_path(ROOT, "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version): raise ValueError("VERSION must be a release x.y.z")
    manifest = {"schema_version": 1, "project": TOP, "version": version,
        "target": {"os": "Windows", "architecture": "AMD64", "python": "CPython 3.12", "environment_markers": ENV},
        "scope": "Pinned runtime plus offline regression-test dependencies; Python itself is not bundled.",
        "verification": "Every wheel SHA256 and size verified against the official per-version PyPI JSON over HTTPS; target dependency closure validated.",
        "project_license": "MIT covers this project's own material only. Third-party packages retain their respective licenses.",
        "packages": packages, "third_party_sources": sources}
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if PERSONAL_PATH.search(text): raise ValueError("Personal absolute path found in dependency manifest")
    (ROOT / "DEPENDENCIES.json").write_text(text, encoding="utf-8", newline="\n")
    lines = ["# Windows x64 / CPython 3.12; runtime and offline validation closure.",
             "# Generated from official PyPI-verified wheels. Install with --require-hashes."]
    lines += [f"{p['name']}=={p['version']} --hash=sha256:{p['sha256']}" for p in packages]
    (ROOT / LOCK).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    notices = ["# Third-party notices", "", "The MIT license in `LICENSE` applies only to this project's own material. It does not relicense third-party wheels, native libraries, certificate data or fonts.", "",
        "The Windows offline archive contains unmodified official PyPI wheels. SHA256 hashes and source-distribution URLs are recorded in `DEPENDENCIES.json`; `requirements-win-py312.lock` pins the exact wheel hashes. Original license and notice bytes are preserved under `THIRD_PARTY_LICENSES/<package>-<version>/`, retaining each path from its wheel.", "",
        "## Dependency inventory", "", "| Package | Version | Metadata license summary | Official release |", "| --- | --- | --- | --- |"]
    for p in packages:
        notices.append(f"| {p['name']} | {p['version']} | {license_summary(p).replace('|', '/')} | [PyPI](https://pypi.org/project/{p['name']}/{p['version']}/) |")
    notices += ["", "License summaries are metadata, not a replacement for the complete original texts. A Python package's main license may differ from licenses of its bundled native components.", "", "## Bundled native libraries and corresponding sources", ""]
    for p in packages:
        if p["native_library_notice"]: notices.append(f"- **{p['name']}**: {p['native_library_notice']}")
    notices += ["", "The offline archive includes `third_party_sources/SOURCES.json` and the source/build materials it indexes, with individual SHA256 hashes. The small source-only skill archive omits these archives and all wheel binaries; obtain the offline archive for the bundled corresponding sources.", "",
        "GEOS and FFmpeg remain separately supplied libraries under their upstream licenses. This project does not prohibit replacement or modification of those libraries, or reverse engineering for debugging such modifications. Consult the preserved LGPL texts for the applicable terms.", "",
        "No personal drawing, local account path, API key, model weight or user-installed font is part of this release. Optional recognition services are not dependencies of the offline vector workflow.", "",
        "## Original license files", ""]
    for p in packages:
        notices.append(f"### {p['name']} {p['version']}")
        notices.append("")
        notices.extend(f"- [{PurePosixPath(item['path']).name}]({item['path']})" for item in p["license_files"])
        notices.append("")
    (ROOT / "THIRD_PARTY_NOTICES.md").write_text("\n".join(notices), encoding="utf-8", newline="\n")
    for rel, data in sorted(licenses.items()):
        target = ROOT / safe_relative(rel)
        for parent in [target, *target.parents]:
            if parent == ROOT.parent: break
            if parent.is_symlink() or (hasattr(parent, "is_junction") and parent.is_junction()):
                raise ValueError(f"Unsafe license destination: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() == data: continue
        if target.is_symlink(): raise ValueError(f"Refusing license symlink: {rel}")
        target.write_bytes(data)
    return manifest


def allow_source(rel: str) -> bool:
    p = PurePosixPath(rel)
    if any(part in FORBIDDEN or part.startswith(".env") for part in p.parts): return False
    if rel in ROOT_FILES or rel in SCRIPT_FILES or rel == ".github/workflows/ci.yml": return True
    if p.parent.as_posix() == "scripts/vector_engine": return p.name in ENGINE_FILES
    if p.parent.as_posix() == "references": return p.suffix == ".md"
    if rel == "agents/openai.yaml": return True
    if p.parent.as_posix() == "tests": return p.suffix == ".py" and (p.name.startswith("test_") or p.name == "conftest.py")
    if rel in EXAMPLE_FILES: return True
    return False


def source_entries(licenses: dict[str, bytes]) -> dict[str, bytes]:
    for name in REQUIRED: checked_path(ROOT, name)
    for name in ENGINE_FILES: checked_path(ROOT, "scripts/vector_engine/" + name)
    for name in EXAMPLE_FILES: checked_path(ROOT, name)
    files = {}
    # Only these roots are traversed; arbitrary repository files are not added.
    paths = [ROOT / p for p in ROOT_FILES]
    for directory in ("agents", "references", "scripts", "tests", "examples", ".github/workflows"):
        base = ROOT / directory
        if not base.is_dir(): raise ValueError(f"Required distribution directory missing: {directory}")
        for current, dirs, names in os.walk(base, followlinks=False):
            dirs[:] = [d for d in dirs if d not in FORBIDDEN and not (Path(current)/d).is_symlink()]
            paths.extend(Path(current)/name for name in names)
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        if not allow_source(rel): continue
        data = checked_path(ROOT, rel).read_bytes()
        if path.suffix.lower() in {".py", ".json", ".md", ".txt", ".yaml", ".yml"}:
            text = data.decode("utf-8")
            if PERSONAL_PATH.search(text): raise ValueError(f"Personal local path in distributable source: {rel}")
        files[rel] = data
    if not any(n.startswith("examples/") and n.endswith(".json") for n in files):
        raise ValueError("At least one synthetic example JSON must be included")
    files.update(licenses)
    for name in ("third_party_sources/SOURCES.json", "third_party_sources/README.md"):
        if (ROOT / name).exists(): files[name] = checked_path(ROOT, name).read_bytes()
    return files


def write_zip(path: Path, entries: dict[str, bytes]) -> None:
    sums = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(entries.items()))
    entries = {**entries, "SHA256SUMS": sums.encode("utf-8")}
    temporary = path.with_suffix(path.suffix + ".tmp")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(entries.items()):
            safe_relative(name)
            info = ZipInfo(TOP + "/" + name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, data)
    with ZipFile(temporary) as archive:
        bad = archive.testzip()
        if bad: raise ValueError(f"Archive CRC failure: {bad}")
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-only", action="store_true", help="Verify wheels and write lock/manifest/notices/licenses; do not build release ZIPs")
    parser.add_argument("--fetch-sources", action="store_true", help="Download missing official sources from SOURCES.json and enforce its pre-recorded SHA256 hashes before continuing")
    args = parser.parse_args()
    if args.fetch_sources: fetch_sources()
    pins = read_pins()
    wheel_paths = sorted((ROOT / "wheelhouse").glob("*.whl"))
    if len(wheel_paths) != len(pins): raise ValueError(f"Expected {len(pins)} wheels; found {len(wheel_paths)}")
    inspected, licenses = [], {}
    for path in wheel_paths:
        package, texts = inspect_wheel(path)
        if pins.get(package["name"]) != package["version"]: raise ValueError(f"Unpinned wheel: {path.name}")
        inspected.append(package); licenses.update(texts)
    if len({p['name'] for p in inspected}) != len(pins): raise ValueError("Duplicate or missing pinned wheel")
    with ThreadPoolExecutor(max_workers=8) as pool:
        packages = sorted(pool.map(verify_pypi, inspected), key=lambda p: p["name"])
    validate_closure(packages, pins)
    sources, source_files = read_native_sources(required=not args.metadata_only)
    manifest = write_metadata(packages, licenses, sources)
    print(f"Verified {len(packages)} official PyPI wheels; target closure complete; preserved {len(licenses)} license/notice files.")
    print("Wrote " + ", ".join(GENERATED))
    if args.metadata_only: return 0
    entries = source_entries(licenses)
    dist = ROOT / "dist"; dist.mkdir(exist_ok=True)
    if dist.is_symlink() or (hasattr(dist, "is_junction") and dist.is_junction()): raise ValueError("dist cannot be a symlink/junction")
    version = manifest["version"]
    source_zip = dist / f"{TOP}-{version}-source.zip"
    offline_zip = dist / f"{TOP}-{version}-windows-py312-offline.zip"
    write_zip(source_zip, entries)
    offline = {**entries, **source_files}
    for package in packages:
        path = checked_path(ROOT, package["wheel"])
        data = path.read_bytes()
        if digest(data) != package["sha256"]: raise ValueError(f"Wheel changed after verification: {path.name}")
        offline[package["wheel"]] = data
    write_zip(offline_zip, offline)
    for name in GENERATED: shutil.copyfile(ROOT / name, dist / name)
    outputs = [source_zip, offline_zip, *(dist / n for n in GENERATED)]
    (dist / "SHA256SUMS").write_text("".join(f"{file_digest(p)}  {p.name}\n" for p in outputs), encoding="utf-8", newline="\n")
    print("Created " + ", ".join(p.name for p in outputs) + ", SHA256SUMS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as error:
        print(f"Release build failed: {error}", file=sys.stderr)
        raise SystemExit(1)
