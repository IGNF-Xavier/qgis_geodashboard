"""Style d'une couche QGIS tel que la carte le reprend : des classes (libellé, couleurs, taille) et,
pour chaque entité, la classe dans laquelle QGIS la dessine. Python pur : la lecture du rendu QGIS
est dans `qgis_io/layer_style.py`."""

from __future__ import annotations

from dataclasses import dataclass

from .i18n import tr
from .palettes import NO_DATA

MAX_STYLE_CLASSES = 100
NOT_DRAWN = tr("Hors des classes du style")


@dataclass(frozen=True)
class StyleClass:
    label: str
    fill: str                       # « #RRGGBB »
    opacity: float = 1.0            # 0 : sans remplissage
    stroke: str | None = None       # None : sans contour
    width: float = 0.5              # contour, en pixels
    radius: float | None = None     # points : rayon du symbole, en pixels


@dataclass(frozen=True)
class LayerStyle:
    label: str                              # titre de la légende
    classes: tuple[StyleClass, ...]
    members: tuple[int | None, ...]         # classe de chaque entité, dans l'ordre de lecture
    warnings: tuple[str, ...] = ()
    ranges: tuple[tuple[float, float], ...] = ()   # rendu gradué : réutilisables sur une autre variable

    def block(self) -> dict:
        """Bloc « carte » de l'export pour le modèle `qgis`."""
        counts = [0] * (len(self.classes) + 1)
        for member in self.members:
            counts[len(self.classes) if member is None else member] += 1
        return {"template": "qgis", "label": self.label, "values": list(self.members),
                "categories": [c.label for c in self.classes], "colors": [c.fill for c in self.classes],
                "opacities": [c.opacity for c in self.classes],
                "strokes": [c.stroke for c in self.classes], "widths": [c.width for c in self.classes],
                "radii": [c.radius for c in self.classes], "counts": counts, "noData": NO_DATA,
                "notDrawn": NOT_DRAWN, "warnings": list(self.warnings)}
