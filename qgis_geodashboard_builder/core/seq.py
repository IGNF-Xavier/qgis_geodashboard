"""Parcours de séquences, compatible avec Python 3.9 (version minimale du plugin).

``zip(strict=True)`` n'existe que depuis Python 3.10 : certains QGIS (macOS notamment)
embarquent encore Python 3.9.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from itertools import zip_longest

from .i18n import tr


def zip_strict(*iterables: Iterable) -> Iterator[tuple]:
    """Comme ``zip``, mais lève ``ValueError`` si les longueurs diffèrent."""
    end = object()
    for row in zip_longest(*iterables, fillvalue=end):
        if any(value is end for value in row):
            raise ValueError(tr("Les séquences parcourues ensemble n'ont pas la même longueur."))
        yield row
