"""Disposition des composants sur une grille, commune à l'éditeur natif et à l'export HTML.

La grille a 12 colonnes ; une ligne vaut `ROW` unités de document, l'espace entre tuiles `GAP`.
La page HTML garde les colonnes proportionnelles à la largeur de la fenêtre et la hauteur des lignes ;
l'éditeur dessine la même grille sur une page de `PAGE_WIDTH` unités.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from .i18n import tr
from .model import Dashboard, Frame, Page

COLUMNS = 12
ROW = 40                     # hauteur d'une ligne (px dans la page HTML)
GAP = 10                     # espace entre tuiles (px)
PAGE_WIDTH = 1200            # largeur de référence de l'éditeur
MAX_ROWS = 1200           # une page longue reste permise (jusqu'à 60 graphiques empilés)
MAX_HEIGHT = 40
PLACEABLE = ("map", "indicator", "chart", "table", "sources", "text", "image", "filter", "group")

# taille par défaut (largeur, hauteur) : à côté d'une carte, puis sans carte
_BESIDE_MAP = {"indicator": (2, 2), "chart": (4, 7), "table": (4, 8), "sources": (4, 5), "text": (4, 2),
               "image": (2, 2), "filter": (4, 1), "group": (6, 6), "map": (4, 8)}
_FULL = {"indicator": (3, 2), "chart": (6, 8), "table": (12, 8), "sources": (12, 5), "text": (12, 2),
         "image": (3, 3), "filter": (12, 1), "group": (12, 6), "map": (6, 10)}
MIN_SIZE = {"map": (3, 4), "indicator": (1, 2), "chart": (2, 4), "table": (2, 3), "sources": (2, 2),
            "text": (1, 1), "image": (1, 1), "filter": (2, 1), "group": (2, 2)}


def frame_problem(frame: Frame) -> str:
    if not 0 <= frame.x < COLUMNS or not 1 <= frame.w <= COLUMNS - frame.x:
        return tr("colonnes hors de la grille ({0} colonnes)").format(COLUMNS)
    if not 0 <= frame.y <= MAX_ROWS or not 1 <= frame.h <= MAX_HEIGHT:
        return tr("lignes hors limites (hauteur de 1 à {0})").format(MAX_HEIGHT)
    return ""


def clamp(frame: Frame, kind: str | None = None) -> Frame:
    """Ramène un cadre dans la grille en respectant la taille minimale du type de composant."""
    min_w, min_h = MIN_SIZE.get(kind or "", (1, 1))
    w = max(min_w, min(COLUMNS, frame.w))
    h = max(min_h, min(MAX_HEIGHT, frame.h))
    x = max(0, min(COLUMNS - w, frame.x))
    y = max(0, min(MAX_ROWS, frame.y))
    return Frame(x, y, w, h, frame.locked)


def _flow(items: Sequence[tuple[str, str, int, int]], x0: int, width: int, y0: int = 0) -> dict[str, Frame]:
    """Range les tuiles de gauche à droite dans la bande [x0, x0 + width), ligne après ligne ;
    les cartes de chiffres forment leurs propres rangées."""
    frames: dict[str, Frame] = {}
    x, y, line, previous = x0, y0, 0, None
    for cid, kind, w, h in items:
        w = min(w, width)
        new_group = previous is not None and (kind == "indicator") != (previous == "indicator")
        if x + w > x0 + width or (new_group and x > x0):
            x, y, line = x0, y + line, 0
        previous = kind
        frames[cid] = Frame(x, y, w, h)
        x += w
        line = max(line, h)
    return frames


def default_frames(page: Page, types: Mapping[str, str]) -> dict[str, Frame]:
    """Disposition de départ : la carte à gauche, le reste en colonne à droite ; sans carte, en rangées."""
    placed = [c for c in page.components if types.get(c) in PLACEABLE]
    if "map" in placed and types.get("map") == "map":
        others = [c for c in placed if c != "map"]
        frames = _flow([(c, types[c], *_BESIDE_MAP[types[c]]) for c in others], 8, 4)
        frames["map"] = Frame(0, 0, 8 if others else 12, 12)
        return frames
    return _flow([(c, types[c], *_FULL[types[c]]) for c in placed], 0, COLUMNS)


def frames_of(dashboard: Dashboard, page: Page) -> dict[str, Frame]:
    """Cadres effectifs d'une page : ceux enregistrés, les autres par défaut sous les premiers."""
    types = {c.id: c.type for c in dashboard.components}
    placed = [c for c in page.components if types.get(c) in PLACEABLE]
    kept = {c: clamp(page.frames[c], types[c]) for c in placed if c in page.frames}
    if not kept:
        return default_frames(page, types)
    missing = [c for c in placed if c not in kept]
    if missing:
        bottom = max(f.y + f.h for f in kept.values())
        extra = Page(page.id, page.title, missing)
        for cid, frame in default_frames(extra, types).items():
            kept[cid] = replace(frame, y=frame.y + bottom)
    return {c: kept[c] for c in placed}


def inside(frame: Frame, box: Frame) -> bool:
    """La tuile `frame` est-elle entièrement dans le cadre `box` (un groupe) ?"""
    return box.x <= frame.x and frame.x + frame.w <= box.x + box.w and \
        box.y <= frame.y and frame.y + frame.h <= box.y + box.h


def members(frames: Mapping[str, Frame], group: str) -> list[str]:
    """Tuiles posées dans un groupe : elles le suivent quand on le déplace."""
    box = frames[group]
    return [cid for cid, f in frames.items() if cid != group and inside(f, box)]


def overlaps(frames: Mapping[str, Frame], groups: set[str] | frozenset = frozenset()
             ) -> list[tuple[str, str]]:
    """Tuiles qui se chevauchent ; une tuile posée entièrement dans un groupe ne compte pas."""
    items = list(frames.items())
    out = []
    for k, (a, fa) in enumerate(items):
        for b, fb in items[k + 1:]:
            if (a in groups and inside(fb, fa)) or (b in groups and inside(fa, fb)):
                continue
            if fa.x < fb.x + fb.w and fb.x < fa.x + fa.w and fa.y < fb.y + fb.h and fb.y < fa.y + fa.h:
                out.append((a, b))
    return out


def top_slot(frames: Mapping[str, Frame], w: int, h: int) -> tuple[Frame, dict[str, Frame]]:
    """Place d'une nouvelle tuile en haut de page (un filtre doit se voir) : une place libre sur la
    première rangée, sinon tout descend d'autant. Une tuile verrouillée ne bouge pas : la nouvelle va
    alors en bas. Renvoie son cadre et les cadres à déplacer."""
    for x in range(COLUMNS - w + 1):
        if not any(f.y < h and f.x < x + w and x < f.x + f.w for f in frames.values()):
            return Frame(x, 0, w, h), {}
    if any(f.locked for f in frames.values()):
        return Frame(0, page_rows(frames), w, h), {}
    return Frame(0, 0, w, h), {cid: replace(f, y=f.y + h) for cid, f in frames.items()}


def page_rows(frames: Mapping[str, Frame]) -> int:
    return max((f.y + f.h for f in frames.values()), default=0)


ALIGNMENTS = {"left": tr("À gauche"), "right": tr("À droite"), "top": tr("En haut"), "bottom": tr("En bas"),
              "width": tr("Même largeur"), "height": tr("Même hauteur"),
              "spread_x": tr("Répartir horizontalement"), "spread_y": tr("Répartir verticalement")}


def align(frames: Mapping[str, Frame], how: str, anchor: str | None = None,
          kinds: Mapping[str, str] | None = None) -> dict[str, Frame]:
    """Nouveaux cadres des tuiles choisies. `anchor` : tuile de référence pour les tailles
    (par défaut la première). Répartir garde la première et la dernière tuile en place."""
    if len(frames) < 2:
        return dict(frames)
    kinds = kinds or {}
    items = dict(frames)
    ref = items.get(anchor) or next(iter(items.values()))
    out: dict[str, Frame] = {}
    if how in ("spread_x", "spread_y"):
        axis_x = how == "spread_x"
        order = sorted(items, key=lambda c: (items[c].x, items[c].y) if axis_x else (items[c].y, items[c].x))
        if len(order) < 3:
            return dict(items)
        first, last = items[order[0]], items[order[-1]]
        start = first.x if axis_x else first.y
        end = (last.x + last.w) if axis_x else (last.y + last.h)
        sizes = sum(items[c].w if axis_x else items[c].h for c in order)
        gap = max(0, (end - start - sizes) / (len(order) - 1))
        position = float(start)
        for cid in order:
            f = items[cid]
            at = round(position)
            out[cid] = replace(f, x=at) if axis_x else replace(f, y=at)
            position += (f.w if axis_x else f.h) + gap
        out[order[-1]] = items[order[-1]]
    else:
        left = min(f.x for f in items.values())
        right = max(f.x + f.w for f in items.values())
        top = min(f.y for f in items.values())
        bottom = max(f.y + f.h for f in items.values())
        for cid, f in items.items():
            out[cid] = {
                "left": replace(f, x=left),
                "right": replace(f, x=right - f.w),
                "top": replace(f, y=top),
                "bottom": replace(f, y=bottom - f.h),
                "width": replace(f, w=ref.w),
                "height": replace(f, h=ref.h),
            }[how]
    return {cid: clamp(f, kinds.get(cid)) for cid, f in out.items()}


def shift(frames: Mapping[str, Frame], dx: int, dy: int) -> tuple[int, int]:
    """Déplacement possible d'un groupe de tuiles, réduit pour qu'aucune ne sorte de la grille."""
    if not frames:
        return 0, 0
    dx = max(dx, -min(f.x for f in frames.values()))
    dx = min(dx, min(COLUMNS - f.x - f.w for f in frames.values()))
    dy = max(dy, -min(f.y for f in frames.values()))
    dy = min(dy, min(MAX_ROWS - f.y for f in frames.values()))
    return dx, dy
