"""Un fichier de description : reconnaît son format d'après son contenu et le lit."""

from __future__ import annotations

from pathlib import Path

from . import datapackage, iso19110, sdmx
from .model import Description, DescriptionError
from .xmlfile import local, parse

MAX_BYTES = 60 * 1024 * 1024
FILE_FILTER = "Descriptions de données (*.xml *.json)"


def read_file(path: str | Path) -> Description:
    """La description du fichier ; `DescriptionError` avec un message lisible si elle ne peut être lue."""
    try:
        return _read(Path(path))
    except DescriptionError:
        raise
    except (AttributeError, TypeError, KeyError, ValueError, IndexError, RecursionError) as exc:
        raise DescriptionError(f"structure inattendue dans ce fichier ({type(exc).__name__}).") from exc


def _read(path: Path) -> Description:
    try:
        if path.stat().st_size > MAX_BYTES:
            raise DescriptionError("fichier de plus de 60 Mo : trop gros pour une description.")
        data = path.read_bytes()
    except OSError as exc:
        raise DescriptionError(f"fichier illisible : {exc.strerror or exc}") from exc
    start = data[:200].lstrip(b"\xef\xbb\xbf \t\r\n")
    if start.startswith((b"{", b"[")):
        return datapackage.read(data, path.name)
    if not start.startswith(b"<") and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise DescriptionError("ni XML (SDMX, ISO 19110) ni JSON (Data Package).")
    root = parse(data)
    if local(root) in ("Structure", "RegistryInterface"):
        return sdmx.read(data)
    if any(local(e) in ("FC_FeatureCatalogue", "FC_FeatureType") for e in root.iter()):
        return iso19110.read(data)
    raise DescriptionError("XML non reconnu : attendu une structure SDMX ou un catalogue ISO 19110.")
