"""Écriture sûre d'un fichier : à côté, puis mis à la place d'un seul geste. Une interruption (panne, disque
plein, arrêt de QGIS) laisse l'ancien fichier entier, jamais un fichier à moitié écrit."""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_TRIES = 5          # sous Windows, un antivirus ou un aperçu tient parfois le fichier un instant


def _mode_for(path: Path) -> int:
    """Droits du fichier remplacé ; pour un fichier neuf, ceux qu'une écriture ordinaire lui donnerait."""
    try:
        return stat.S_IMODE(path.stat().st_mode)
    except OSError:
        mask = os.umask(0)
        os.umask(mask)
        return 0o666 & ~mask


def _put(temporary: str, path: Path) -> None:
    for attempt in range(_TRIES):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == _TRIES - 1:
                raise
            time.sleep(0.1 * (attempt + 1))


@contextmanager
def replacing(path: str | os.PathLike) -> Iterator[Path]:
    """Donne un chemin provisoire à écrire ; il prend la place de `path` si le bloc se termine sans erreur,
    et il est effacé sinon. Si le bloc l'efface lui-même, rien n'est remplacé."""
    path = Path(path)
    if path.is_symlink():                    # on écrit le fichier désigné, le lien reste un lien
        path = path.resolve()
    # le provisoire garde l'extension : QGIS s'y fie pour savoir quoi écrire
    handle, temporary = tempfile.mkstemp(prefix=f".{path.stem[:40]}.", suffix=f".tmp{path.suffix}",
                                         dir=path.parent)
    os.close(handle)
    try:
        yield Path(temporary)
        if not os.path.exists(temporary):
            return
        os.chmod(temporary, _mode_for(path))
        with open(temporary, "rb+") as written:
            os.fsync(written.fileno())       # sur le disque avant de prendre la place de l'ancien
        _put(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def write_bytes(path: str | os.PathLike, data: bytes) -> None:
    with replacing(path) as temporary:
        temporary.write_bytes(data)


def write_text(path: str | os.PathLike, text: str, encoding: str = "utf-8") -> None:
    """Sans traduction des fins de ligne : le même fichier sur tous les systèmes."""
    write_bytes(path, text.encode(encoding))


def copy(source: str | os.PathLike, path: str | os.PathLike) -> None:
    with replacing(path) as temporary:
        shutil.copyfile(source, temporary)
