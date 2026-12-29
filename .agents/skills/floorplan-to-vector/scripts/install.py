"""Install the standalone skill and an isolated Python environment.

No existing skill or virtual environment is overwritten. --offline uses only
the release wheelhouse, with SHA256 verification and no package index access.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
SKILL_FILES = ('SKILL.md', 'LICENSE', 'VERSION', 'README.md', 'requirements.txt',
               'requirements-dev.txt', 'requirements-win-py312-pins.txt',
               'requirements-win-py312.lock', 'DEPENDENCIES.json', 'THIRD_PARTY_NOTICES.md')
SKILL_DIRS = ('agents', 'references', 'scripts', 'examples', 'tests')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='Use release wheels; requires Windows x64 and CPython 3.12.')
    parser.add_argument('--env-only', action='store_true', help='Create an environment in this checkout without installing the skill.')
    parser.add_argument('--target', type=Path, help='New skill directory; defaults to CODEX_HOME/skills/floorplan-to-vector.')
    parser.add_argument('--venv', type=Path, help='New environment directory; defaults to TARGET/.venv or checkout/.venv.')
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error('Python 3.10 or newer is required.')
    if args.offline and not (platform.system() == 'Windows' and platform.machine().lower() in ('amd64', 'x86_64')
                             and sys.version_info[:2] == (3, 12) and platform.python_implementation() == 'CPython'):
        parser.error('This offline wheel bundle is for Windows x64 / CPython 3.12. Use online installation on other platforms.')
    if args.env_only and args.target:
        parser.error('--target cannot be combined with --env-only.')
    target = (args.target or Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))) / 'skills' / 'floorplan-to-vector').resolve()
    env_dir = (args.venv or (ROOT if args.env_only else target) / '.venv').resolve()
    if not args.env_only and target.exists():
        parser.error(f'Target already exists: {target}. Back it up or choose a new --target; this installer never replaces an existing skill.')
    if env_dir.exists():
        parser.error(f'Environment already exists: {env_dir}. Choose a new --venv directory.')
    if args.offline and not ((ROOT / 'wheelhouse').is_dir() and (ROOT / 'requirements-win-py312.lock').is_file()):
        parser.error('Download and extract the offline release archive first; its wheelhouse and lock file are required.')
    if not args.env_only:
        target.mkdir(parents=True, exist_ok=False)
        for name in SKILL_FILES:
            if (ROOT / name).is_file():
                shutil.copy2(ROOT / name, target / name)
        for name in SKILL_DIRS:
            if (ROOT / name).is_dir():
                shutil.copytree(ROOT / name, target / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.pytest_cache'))
    venv.EnvBuilder(with_pip=True, system_site_packages=False).create(env_dir)
    interpreter = env_dir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    pip = [str(interpreter), '-m', 'pip', '--isolated', '--disable-pip-version-check', 'install']
    if args.offline:
        pip += ['--no-index', '--find-links', str(ROOT / 'wheelhouse'), '--require-hashes', '-r', str(ROOT / 'requirements-win-py312.lock')]
    else:
        pip += ['--index-url', 'https://pypi.org/simple', '-r', str(ROOT / 'requirements.txt')]
    subprocess.run(pip, check=True)
    subprocess.run([str(interpreter), '-m', 'pip', 'check'], check=True)
    installed_root = ROOT if args.env_only else target
    subprocess.run([str(interpreter), str(installed_root / 'scripts/vectorize_plan.py'), '--help'], check=True, stdout=subprocess.DEVNULL)
    print(f'Installed root: {installed_root}\nPython: {interpreter}')
    print('The CLI runs locally. Existing files were preserved. Use this Python executable for vectorize_plan.py.')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f'Installation command failed (exit {exc.returncode}). Partial output is preserved; inspect it before retrying in a new directory.', file=sys.stderr)
        raise SystemExit(exc.returncode)
