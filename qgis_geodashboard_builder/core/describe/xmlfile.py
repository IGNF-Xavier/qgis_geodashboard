"""Lecture prudente d'un fichier XML, et parcours par nom local (sans dépendre des préfixes)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator

from ..i18n import tr
from .model import DescriptionError

LANGUAGES = ("fr", "en")
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def parse(data: bytes) -> ET.Element:
    """Racine du document. Les DTD et entités sont refusées : une description n'en a pas besoin."""
    head = data.replace(b"\x00", b"")
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", head):
        raise DescriptionError(tr("fichier XML avec DTD ou entités : refusé par précaution."))
    try:
        return ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError) as exc:
        raise DescriptionError(tr("XML illisible : {0}").format(exc)) from exc


def local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def children(element: ET.Element | None, *names: str) -> Iterator[ET.Element]:
    for child in element if element is not None else ():
        if local(child) in names:
            yield child


def child(element: ET.Element | None, *names: str) -> ET.Element | None:
    return next(children(element, *names), None)


def every(element: ET.Element, *names: str) -> Iterator[ET.Element]:
    for item in element.iter():
        if local(item) in names:
            yield item


def text_of(element: ET.Element | None) -> str:
    """Tout le texte d'un élément et de ses descendants, en une ligne."""
    return " ".join(" ".join(element.itertext()).split()) if element is not None else ""


def localised(element: ET.Element, name: str) -> str:
    """`<Name xml:lang="…">` : le français, sinon l'anglais, sinon le premier."""
    named = reversed(list(children(element, name)))
    found = {c.get(XML_LANG, "").split("-")[0].lower(): text_of(c) for c in named}
    return next((found[lang] for lang in LANGUAGES if found.get(lang)), next(iter(found.values()), ""))
