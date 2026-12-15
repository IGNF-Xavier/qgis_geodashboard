"""Construit le ZIP installable du plugin : python tools/package.py [--release] [--out dist]

Le ZIP contient un seul dossier `qgis_geodashboard_builder/` (ce que QGIS attend), sans tests,
sans caches, avec la licence. `--release` refuse les valeurs de remplacement de metadata.txt.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "qgis_geodashboard_builder"
REQUIRED = ("name", "qgisMinimumVersion", "description", "about", "version", "author", "email", "repository")
PLACEHOLDERS = ("example.invalid", "A renseigner")
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def read_metadata(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith(("#", "[")):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def check_metadata(values: dict[str, str], release: bool) -> list[str]:
    problems = [f"champ manquant ou vide : {k}" for k in REQUIRED if not values.get(k)]
    if release:
        problems += [f"valeur de remplacement dans « {k} »" for k, v in values.items()
                     if any(p in v for p in PLACEHOLDERS)]
        if values.get("experimental", "").lower() == "true":
            problems.append("l'extension est encore marquée expérimentale")
    return problems


def package_files() -> list[Path]:
    return sorted(p for p in PACKAGE.rglob("*")
                  if p.is_file() and not SKIP_DIRS & set(p.parts) and p.suffix not in SKIP_SUFFIXES)


def build(out: Path, release: bool = False) -> Path:
    values = read_metadata(PACKAGE / "metadata.txt")
    problems = check_metadata(values, release)
    if problems:
        raise SystemExit("Empaquetage refusé :\n- " + "\n- ".join(problems))
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{PACKAGE.name}-{values['version']}.zip"
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in package_files():
            archive.write(path, Path(PACKAGE.name) / path.relative_to(PACKAGE))
        archive.write(ROOT / "LICENSE", Path(PACKAGE.name) / "LICENSE")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    target = build(args.out, args.release)
    print(f"{target} ({target.stat().st_size / 1e3:.0f} ko)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
