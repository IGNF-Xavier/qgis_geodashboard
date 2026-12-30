"""Copie ZIP d'un dossier exporté."""

from __future__ import annotations

import zipfile
from pathlib import Path

from ..core import files
from ..core.i18n import tr


def zip_folder(folder: Path, target: Path | None = None) -> Path:
    """Crée `<dossier>.zip` à côté du dossier. N'écrase jamais un fichier existant."""
    folder = Path(folder)
    target = Path(target) if target else Path(f"{folder}.zip")
    if target.exists():
        raise FileExistsError(tr("{0} existe déjà").format(target))
    with files.replacing(target) as temporary, \
            zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            archive.write(path, Path(folder.name) / path.relative_to(folder))
    return target
