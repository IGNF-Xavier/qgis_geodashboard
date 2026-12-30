"""Mise en page native : les tuiles du dashboard sur la grille de `core/layout.py`, sans moteur web.

Mode édition : la souris sélectionne, déplace et redimensionne les tuiles (magnétisme sur la grille,
flèches du clavier, annuler/rétablir). Mode consultation : les tuiles sont fixes ; la carte se déplace
et se zoome, un clic sur une entité la sélectionne et les chiffres, graphiques et tableau suivent.

Les valeurs viennent des mêmes calculs que l'export (`core.indicators`, `core.charts`, `core.present`)
et la carte des mêmes couleurs (`exporters.manifest.map_block`) ; seul le dessin diffère du navigateur.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from qgis.core import Qgis, QgsGeometry
from qgis.PyQt.QtCore import QDate, QEvent, QPoint, QPointF, QRectF, QSizeF, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTextDocument,
    QTextOption,
)

try:                                                     # Qt 5 : QtWidgets ; Qt 6 : QtGui
    from qgis.PyQt.QtWidgets import QShortcut
except ImportError:                                      # pragma: no cover - dépend de la version de Qt
    from qgis.PyQt.QtGui import QShortcut
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

try:                                                     # Qt 5 : QtWidgets ; Qt 6 : QtGui
    from qgis.PyQt.QtWidgets import QUndoCommand, QUndoStack
except ImportError:                                      # pragma: no cover - dépend de la version de Qt
    from qgis.PyQt.QtGui import QUndoCommand, QUndoStack

from ..core import journal
from ..core.charts import compute_chart, default_title
from ..core.config import MAX_PAGES
from ..core.decor import IMAGE_TYPES, MAX_ALT, MAX_TEXT, TEXT_STYLES
from ..core.filters import Filter, build_filters, counts, key_of, label_of
from ..core.filters import visible as visible_rows
from ..core.header import header_of
from ..core.i18n import colon, tr
from ..core.indicators import compute
from ..core.layout import (
    ALIGNMENTS,
    COLUMNS,
    GAP,
    PAGE_WIDTH,
    PLACEABLE,
    ROW,
    align,
    clamp,
    frames_of,
    members,
    overlaps,
    page_rows,
    shift,
    top_slot,
)
from ..core.maps import MAIN_MAP, MAX_EXTRA_MAPS, comparable, is_category
from ..core.markup import facts, first_line, to_html
from ..core.model import Component, Dashboard, Frame, Page
from ..core.present import color_of, format_number, radius_of, rows_for
from ..core.seq import zip_strict
from ..core.templates import MAX_FILTERS
from ..core.thematic import BAR_WIDTH, STACK_WIDTH, TEXT_LINE, TEXT_WIDTH, scatter_points
from ..core.units import chart_annotation, evolution_line, field_meta, indicator_meta, titled
from ..core.wizard import DECOR_TYPES
from ..exporters.manifest import field_labels

CELL = (PAGE_WIDTH - (COLUMNS - 1) * GAP) / COLUMNS
FIELD_MIME = "application/x-geodashboard-field"          # un champ glissé depuis la liste des champs
HANDLE = 14
_POINT, _POLYGON = Qgis.GeometryType.Point, Qgis.GeometryType.Polygon
TITLE_HEIGHT = 22
PALETTE = ["#2f6db5", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#9c755f",
           "#ff9da7", "#bab0ac", "#4e79a7", "#a0cbe8"]
TEXT, MUTED, BORDER, SELECTED = QColor("#1d2430"), QColor("#6a7280"), QColor("#d5d9e0"), QColor("#1f4e8c")


def frame_rect(frame: Frame) -> QRectF:
    """Cadre en unités de grille → rectangle en unités de document (mêmes règles que la page HTML)."""
    return QRectF(frame.x * (CELL + GAP), frame.y * (ROW + GAP),
                  frame.w * CELL + (frame.w - 1) * GAP, frame.h * ROW + (frame.h - 1) * GAP)


def rect_frame(rect: QRectF, kind: str) -> Frame:
    """Rectangle de document → cadre sur la grille la plus proche (magnétisme)."""
    x = round(rect.x() / (CELL + GAP))
    y = round(rect.y() / (ROW + GAP))
    w = round((rect.width() + GAP) / (CELL + GAP))
    h = round((rect.height() + GAP) / (ROW + GAP))
    return clamp(Frame(x, y, w, h), kind)


OVERLAYS = ("colored_symbols", "pie", "bars", "stacked", "text", "dots")


def circle_radius(block: dict, i: int) -> float:
    value = block["values"][i]
    if value is None or value <= 0 or not block["maxValue"]:
        return 0.0
    return max(2.0, block["maxRadius"] * (value / block["maxValue"]) ** block.get("exponent", 0.5))


def class_color(block: dict, value) -> str:
    if value is not None:
        for color, (low, high) in zip(block["colors"], block["ranges"]):
            if low <= value <= high:
                return color
    return block["noData"]


def shape_of(geometry) -> QPainterPath | QPointF | None:
    """Géométrie QGIS (Web Mercator) → chemin à dessiner (polygones) ou point ; None sinon."""
    if geometry is None or geometry.isEmpty():
        return None
    if geometry.type() == _POINT:
        point = geometry.centroid().asPoint()
        return QPointF(point.x(), point.y())
    if geometry.type() != _POLYGON:
        return None
    if geometry.constGet().hasCurvedSegments():          # arcs : en segments, comme à l'export
        geometry = QgsGeometry(geometry.constGet().segmentize())
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    for part in geometry.constParts():                   # conversion native : sans un objet par sommet
        for ring in [part.exteriorRing(), *map(part.interiorRing, range(part.numInteriorRings()))]:
            path.addPolygon(ring.asQPolygonF())
            path.closeSubpath()
    return path


def entity_of(geometry) -> list | None:
    """Géométrie QGIS → polygones en listes de points, pour l'anamorphose ; None sinon."""
    if geometry is None or geometry.isEmpty():
        return None
    if geometry.type() == _POINT:
        point = geometry.centroid().asPoint()
        return [[[(point.x(), point.y())]]]
    if geometry.type() != _POLYGON:
        return None
    polygons = geometry.asMultiPolygon() if geometry.isMultipart() else [geometry.asPolygon()]
    return [[[(p.x(), p.y()) for p in ring] for ring in polygon] for polygon in polygons]


def path_of(entity: list | None) -> QPainterPath | None:
    if not entity:
        return None
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    for polygon in entity:
        for ring in polygon:
            path.addPolygon(QPolygonF([QPointF(x, y) for x, y in ring]))
            path.closeSubpath()
    return path


def _text(painter: QPainter, rect: QRectF, text: str, align=Qt.AlignmentFlag.AlignLeft) -> None:
    metrics = QFontMetrics(painter.font())
    shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(rect.width())))
    painter.drawText(rect, shown, QTextOption(align | Qt.AlignmentFlag.AlignVCenter))


def _font(size: float, bold: bool = False) -> QFont:
    font = QFont()
    font.setPointSizeF(size)
    font.setBold(bold)
    return font


@dataclass
class Content:
    """Ce que le canevas affiche : le dashboard construit et les données déjà lues et nettoyées."""

    dashboard: Dashboard
    columns: dict                                    # couche principale
    tables: dict = field(default_factory=dict)       # tables complémentaires, par identifiant de source
    map_block: dict | None = None                    # couleurs de la carte, comme dans l'export
    shapes: list | None = None                       # QPainterPath ou QPointF par entité (Web Mercator)
    extra_blocks: dict = field(default_factory=dict)  # cartes supplémentaires, par identifiant
    remap: Callable | None = None                    # recalcule les cartes après une modification
    suggestions: dict = field(default_factory=dict)  # champs utiles par source (None : principale)
    overlays: list = field(default_factory=list)     # (couleur, nom, formes) posées sur les cartes
    map_message: str = ""                            # pourquoi la carte principale n'est pas dessinée

    def names(self, dataset: str | None = None) -> dict[str, str]:
        """Libellés saisis pour les champs d'une source (la couche principale par défaut)."""
        source = dataset or (self.dashboard.sources[0].id if self.dashboard.sources else "")
        return field_labels(self.dashboard).get(source, {})

    def block(self, cid: str) -> dict | None:
        return self.map_block if cid == MAIN_MAP else self.extra_blocks.get(cid)

    @property
    def count(self) -> int:
        return len(next(iter(self.columns.values()))) if self.columns else 0


class FrameCommand(QUndoCommand):
    def __init__(self, canvas: LayoutCanvas, page: str, cid: str, before: Frame, after: Frame) -> None:
        super().__init__(tr("Déplacer {0}").format(cid))
        self.canvas, self.page, self.cid, self.before, self.after = canvas, page, cid, before, after

    def redo(self) -> None:
        self.canvas.set_frame(self.page, self.cid, self.after)

    def undo(self) -> None:
        self.canvas.set_frame(self.page, self.cid, self.before)


class DecorCommand(QUndoCommand):
    """Ajout (ou, à rebours, suppression) d'une tuile titre / texte / image : annulable."""

    def __init__(self, canvas: LayoutCanvas, page: str, component: Component, frame: Frame,
                 adding: bool) -> None:
        super().__init__((tr("Ajouter ") if adding else tr("Supprimer ")) + component.id)
        self.canvas, self.page, self.component = canvas, page, component
        self.frame, self.adding = frame, adding

    def redo(self) -> None:
        (self.canvas.insert_decor if self.adding else self.canvas.drop_decor)(self.page, self.component,
                                                                               self.frame)

    def undo(self) -> None:
        (self.canvas.drop_decor if self.adding else self.canvas.insert_decor)(self.page, self.component,
                                                                               self.frame)


class Tile(QGraphicsObject):
    """Une tuile : fond, titre et contenu dessinés à la main (aucun widget embarqué)."""

    def __init__(self, canvas: LayoutCanvas, cid: str, kind: str, frame: Frame) -> None:
        super().__init__()
        self.canvas, self.cid, self.kind, self.frame = canvas, cid, kind, frame
        self.size = QSizeF()
        self.place(frame)
        self._drag: tuple | None = None
        self.scroll = 0                                  # tableau : première ligne affichée
        self.extent: QRectF | None = None                # carte : emprise propre (Web Mercator)
        self._image: QImage | None = None
        self._image_key: tuple | None = None
        self.setAcceptHoverEvents(True)
        if kind == "group":                              # cadre de groupe : sous ses tuiles
            self.setZValue(-1)
        self.set_editing(True)

    # ---- géométrie
    def place(self, frame: Frame) -> None:
        self.prepareGeometryChange()
        self.frame = frame
        rect = frame_rect(frame)
        self.size = rect.size()
        self.setPos(rect.topLeft())
        self._image = None

    def boundingRect(self) -> QRectF:  # noqa: N802 - nom imposé par Qt
        return QRectF(QPointF(0, 0), self.size).adjusted(-2, -2, 2, 2)

    def body(self) -> QRectF:
        top = 8 if self.kind in ("indicator", "text", "image") else TITLE_HEIGHT + 6
        return QRectF(10, top, self.size.width() - 20, self.size.height() - top - 8)

    def handle(self) -> QRectF:
        return QRectF(self.size.width() - HANDLE, self.size.height() - HANDLE, HANDLE, HANDLE)

    def set_editing(self, on: bool) -> None:
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, on)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, on)
        self.setCursor(Qt.CursorShape.SizeAllCursor if on else Qt.CursorShape.ArrowCursor)
        if not on:
            self.setSelected(False)
        self.update()

    # ---- dessin
    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        selected = self.isSelected()
        bare = self.kind == "text" and self.canvas.option(self.cid, "style") == "title"
        pen = QPen(SELECTED if selected else BORDER, 2 if selected else 1)
        if bare:                                          # titre : sans fond, contour en édition seulement
            pen.setStyle(Qt.PenStyle.DashLine)
            if not (self.canvas.editing or selected):
                pen = QPen(Qt.PenStyle.NoPen)
        painter.setPen(pen)
        background = QColor("#f3f6fa") if self.kind == "group" else QColor("#ffffff")
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush if bare else QBrush(background)))
        painter.drawRoundedRect(QRectF(QPointF(0, 0), self.size), 8, 8)
        content = self.canvas.content
        try:
            if content is None:
                self._message(painter, tr("Données non disponibles"))
            else:
                self.canvas.scope = self.cid              # lignes retenues par les filtres de cette tuile
                getattr(self, f"_paint_{self.kind}")(painter, content)
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as error:
            journal.failure(f"dessin de la tuile {self.cid}", error)
            self._message(painter, tr("Affichage impossible : {0}").format(error))
        self.canvas.scope = None
        if self.canvas.editing and self.frame.locked:     # cadenas : ni déplacement ni poignée
            x, y = self.size.width() - 18, 5.0
            painter.setPen(QPen(MUTED, 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(x + 2, y, 8, 9), 0, 180 * 16)
            painter.setBrush(QBrush(MUTED))
            painter.drawRect(QRectF(x, y + 5, 12, 8))
        elif self.canvas.editing:
            painter.setPen(QPen(SELECTED if selected else MUTED, 1))
            painter.setBrush(QBrush(SELECTED if selected else QColor("#c9ced6")))
            h = self.handle()
            path = QPainterPath(h.bottomRight())
            path.lineTo(h.topRight())
            path.lineTo(h.bottomLeft())
            path.closeSubpath()
            painter.drawPath(path)

    def _title(self, painter: QPainter, text: str) -> None:
        painter.setPen(TEXT)
        painter.setFont(_font(9, True))
        _text(painter, QRectF(10, 4, self.size.width() - 20, TITLE_HEIGHT), text)

    def _message(self, painter: QPainter, text: str) -> None:
        painter.setPen(MUTED)
        painter.setFont(_font(9))
        painter.drawText(QRectF(10, 0, self.size.width() - 20, self.size.height()), text,
                         QTextOption(Qt.AlignmentFlag.AlignCenter))

    def _paint_indicator(self, painter: QPainter, content: Content) -> None:
        options = self.canvas.component(self.cid).options
        indicator = next((i for i in content.dashboard.indicators if i.id == options.get("indicator")), None)
        if indicator is None:
            self._message(painter, tr("Indicateur inconnu"))
            return
        value = self.canvas.indicator_value(indicator)
        body = self.body()
        painter.setPen(MUTED)
        painter.setFont(_font(9, True))
        unit, year = indicator_meta(content.dashboard, indicator)
        _text(painter, QRectF(body.x(), body.y(), body.width(), 18), titled(indicator.label, "", year))
        painter.setPen(TEXT)
        painter.setFont(_font(17, True))
        _text(painter, QRectF(body.x(), body.y() + 18, body.width(), 30),
              format_number(value, unit or None, indicator.decimals))
        top = body.y() + 48
        trend = self.canvas.indicator_evolution(indicator)
        if trend:
            painter.setFont(_font(8, True))
            _text(painter, QRectF(body.x(), top, body.width(), 16), trend)
            top += 15
        if indicator.subtitle:
            painter.setPen(MUTED)
            painter.setFont(_font(8))
            _text(painter, QRectF(body.x(), top, body.width(), 16), indicator.subtitle)

    def _paint_chart(self, painter: QPainter, content: Content) -> None:
        options = self.canvas.component(self.cid).options
        labels = {i.id: i.label for i in content.dashboard.indicators}
        title = default_title(options, labels.get(options.get("indicator")),
                              content.names(options.get("dataset")))
        self._title(painter, titled(title, chart_annotation(content.dashboard, options, title)))
        data = self.canvas.chart_data(options)
        body = self.body()
        if not data.categories:
            self._message(painter, tr("Aucune donnée"))
            return
        unit = "%" if options.get("percent") else options.get("unit")
        decimals = options.get("decimals", 1 if options.get("percent") else None)
        series = len(data.series)
        top = body.y()
        painter.setFont(_font(8))
        kind = options.get("kind") or "bar"
        if kind == "scatter":
            self._paint_scatter(painter, body, data, options)
            return
        if kind == "time":
            self._paint_line(painter, body, data)
            return
        if kind == "histogram":
            self._paint_histogram(painter, body, data, unit, decimals)
            return
        if kind == "box":
            self._paint_boxes(painter, body, data, options.get("unit"))
            return
        if kind in ("sankey", "matrix"):
            painter.setFont(_font(8))
            getattr(self, f"_paint_{kind}")(painter, body, data)
            return
        if kind == "ternary":
            self._paint_ternary(painter, body, data)
            return
        if kind in ("lorenz", "rank"):
            self._paint_curve(painter, body, data, kind)
            return
        if series > 1:                                        # légende des séries
            x = body.x()
            for k, name in enumerate(data.series):
                painter.fillRect(QRectF(x, top + 3, 9, 9), QColor(PALETTE[k % len(PALETTE)]))
                painter.setPen(TEXT)
                width = QFontMetrics(painter.font()).horizontalAdvance(name) + 22
                _text(painter, QRectF(x + 12, top, width, 15), name)
                x += width
            top += 18
        if options.get("display") == "pie":
            area = QRectF(body.x(), top, body.width(), body.bottom() - top)
            self._paint_pie(painter, area, data, unit, decimals)
            return
        if options.get("display") == "line":
            self._paint_line(painter, QRectF(body.x(), top, body.width(), body.bottom() - top), data)
            return
        pyramid = (options.get("kind") or "bar") == "pyramid"
        line = min(18.0, (body.bottom() - top) / max(1, len(data.categories)))
        if line < 6:
            self._message(painter, tr("{0} catégories : agrandissez la tuile").format(
                                       len(data.categories)))
            return
        label_w = min(110.0, body.width() * 0.3)
        values = [[v or 0 for v in row] for row in data.values]
        if pyramid:
            peak = max([abs(v) for row in values for v in row] or [1]) or 1
            half = (body.width() - label_w) / 2
            for k, (name, row) in enumerate(zip(data.categories, values)):
                y = top + k * line
                painter.setPen(TEXT)
                _text(painter, QRectF(body.x() + half, y, label_w, line), name, Qt.AlignmentFlag.AlignHCenter)
                left = half * row[0] / peak
                right = half * row[1] / peak
                start = body.x() + half
                painter.fillRect(QRectF(start - left, y + 2, left, line - 4), QColor(PALETTE[0]))
                painter.fillRect(QRectF(start + label_w, y + 2, right, line - 4), QColor(PALETTE[1]))
                if len(row) == 4:                        # seconde pyramide en contour
                    painter.setPen(QPen(QColor("#111111"), 1))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    left2, right2 = half * row[2] / peak, half * row[3] / peak
                    painter.drawRect(QRectF(start - left2, y + 2, left2, line - 4))
                    painter.drawRect(QRectF(start + label_w, y + 2, right2, line - 4))
            return
        stacked = (options.get("kind") or "bar") == "stacked"
        totals = [sum(row) for row in values] if stacked else [max(row) for row in values]
        peak = max(totals or [1]) or 1
        track = body.width() - label_w - 60
        for k, (name, row) in enumerate(zip(data.categories, values)):
            y = top + k * line
            painter.setPen(TEXT)
            _text(painter, QRectF(body.x(), y, label_w - 4, line), name)
            x = body.x() + label_w
            for s, value in enumerate(row):
                width = track * value / peak
                height = (line - 4) if (stacked or series == 1) else (line - 4) / series
                offset = 0 if (stacked or series == 1) else s * height
                painter.fillRect(QRectF(x, y + 2 + offset, max(0.0, width), height),
                                 QColor(PALETTE[s % len(PALETTE)]))
                if stacked:
                    x += width
            total = sum(row) if stacked else row[0]
            if stacked or series == 1:
                painter.setPen(TEXT)
                end = x if stacked else body.x() + label_w + track * row[0] / peak
                _text(painter, QRectF(end + 4, y, 60, line), format_number(total, unit, decimals))

    def _paint_pie(self, painter: QPainter, area: QRectF, data, unit, decimals) -> None:
        items = [(c, row[0]) for c, row in zip(data.categories, data.values)
                 if row and row[0] is not None and row[0] > 0]
        total = sum(v for _c, v in items)
        if not total:
            self._message(painter, tr("Aucune valeur positive"))
            return
        side = max(10.0, min(area.height(), area.width() * 0.45) - 4)
        circle = QRectF(area.x(), area.y() + (area.height() - side) / 2, side, side)
        start = 90 * 16
        painter.setPen(QPen(QColor("#ffffff"), 1))
        for k, (_c, value) in enumerate(items):
            span = -round(value / total * 360 * 16)
            painter.setBrush(QBrush(QColor(PALETTE[k % len(PALETTE)])))
            painter.drawPie(circle, start, span)
            start += span
        painter.setFont(_font(8))
        y = area.y()
        whole = abs(total - 100) < 1
        for k, (name, value) in enumerate(items):
            if y + 14 > area.bottom():
                break
            painter.fillRect(QRectF(circle.right() + 10, y + 3, 9, 9), QColor(PALETTE[k % len(PALETTE)]))
            painter.setPen(TEXT)
            share = value / total * 100                  # déjà une part : elle n'est pas répétée
            again = "" if whole and abs(value - share) < 0.5 else f" ({share:.0f} %)"
            _text(painter, QRectF(circle.right() + 24, y, area.right() - circle.right() - 24, 15),
                  f"{name}{colon()}{format_number(value, unit, decimals)}{again}")
            y += 15

    def _paint_line(self, painter: QPainter, area: QRectF, data) -> None:
        values = [v for row in data.values for v in row if v is not None]
        if not values:
            self._message(painter, tr("Aucune donnée"))
            return
        lo, hi = min(0, min(values)), max(values)
        hi = hi if hi != lo else lo + 1
        n = len(data.categories)
        plot = area.adjusted(4, 4, -4, -18)

        def point(k: int, v: float) -> QPointF:
            x = plot.x() + (k * plot.width() / (n - 1) if n > 1 else plot.width() / 2)
            return QPointF(x, plot.y() + plot.height() * (1 - (v - lo) / (hi - lo)))

        painter.setPen(QPen(MUTED, 1))
        painter.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))
        for s in range(len(data.series)):
            color = QColor(PALETTE[s % len(PALETTE)])
            points = [point(k, row[s]) for k, row in enumerate(data.values) if row[s] is not None]
            painter.setPen(QPen(color, 2))
            for a, b in zip(points, points[1:]):
                painter.drawLine(a, b)
            painter.setBrush(QBrush(color))
            for p in points:
                painter.drawEllipse(p, 2.5, 2.5)
        painter.setPen(TEXT)
        painter.setFont(_font(8))
        for k in (0, n - 1) if n > 1 else (0,):
            align = Qt.AlignmentFlag.AlignLeft if k == 0 else Qt.AlignmentFlag.AlignRight
            _text(painter, QRectF(plot.x(), plot.bottom() + 2, plot.width(), 15), data.categories[k], align)

    def _paint_scatter(self, painter: QPainter, area: QRectF, data, options: dict) -> None:
        xs = [row[0] for row in data.values]
        ys = [row[1] for row in data.values]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        x1 = x1 if x1 != x0 else x0 + 1
        y1 = y1 if y1 != y0 else y0 + 1
        plot = area.adjusted(34, 4, -4, -30)
        painter.setPen(QPen(MUTED, 1))
        painter.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))
        painter.drawLine(QPointF(plot.left(), plot.top()), QPointF(plot.left(), plot.bottom()))
        color = QColor(PALETTE[0])
        color.setAlpha(150)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        for x, y in zip_strict(xs, ys):
            painter.drawEllipse(QPointF(plot.x() + plot.width() * (x - x0) / (x1 - x0),
                                        plot.y() + plot.height() * (1 - (y - y0) / (y1 - y0))), 2.5, 2.5)
        painter.setPen(TEXT)
        painter.setFont(_font(8))
        left, right = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight
        _text(painter, QRectF(plot.x(), plot.bottom() + 2, plot.width(), 13), format_number(x0), left)
        _text(painter, QRectF(plot.x(), plot.bottom() + 2, plot.width(), 13), format_number(x1), right)
        names = self.canvas.content.names(options.get("dataset"))
        x_name = str(options.get("x"))
        _text(painter, QRectF(plot.x(), plot.bottom() + 14, plot.width(), 13), names.get(x_name, x_name),
              Qt.AlignmentFlag.AlignHCenter)
        _text(painter, QRectF(area.x(), plot.y(), 32, 13), format_number(y1), right)
        _text(painter, QRectF(area.x(), plot.bottom() - 13, 32, 13), format_number(y0), right)

    def _paint_histogram(self, painter: QPainter, area: QRectF, data, unit, decimals) -> None:
        peak = max((row[0] or 0 for row in data.values), default=0) or 1
        plot = area.adjusted(2, 16, -2, -16)
        step = plot.width() / len(data.values)
        for k, row in enumerate(data.values):
            height = plot.height() * (row[0] or 0) / peak
            painter.fillRect(QRectF(plot.x() + k * step + 0.5, plot.bottom() - height,
                                    max(1.0, step - 1), height), QColor(PALETTE[0]))
        painter.setPen(QPen(MUTED, 1))
        painter.drawLine(QPointF(plot.left(), plot.bottom()), QPointF(plot.right(), plot.bottom()))
        painter.setPen(TEXT)
        painter.setFont(_font(8))
        _text(painter, QRectF(plot.x(), area.y(), plot.width(), 14), format_number(peak, unit, decimals))
        for value, flag in ((data.domain[0], Qt.AlignmentFlag.AlignLeft),
                            (data.domain[1], Qt.AlignmentFlag.AlignRight)):
            _text(painter, QRectF(plot.x(), plot.bottom() + 2, plot.width(), 13),
                  format_number(value, None, data.decimals), flag)

    def _paint_boxes(self, painter: QPainter, area: QRectF, data, unit) -> None:
        line = min(30.0, (area.height() - 16) / len(data.values))
        if line < 8:
            self._message(painter, tr("{0} boîtes : agrandissez la tuile").format(len(data.values)))
            return
        label_w = min(90.0, area.width() * 0.25)
        low, high = data.domain
        span = (high - low) or 1
        start, width = area.x() + label_w, area.width() - label_w - 6

        def x(value: float) -> float:
            return start + width * (value - low) / span

        painter.setFont(_font(8))
        fill = QColor(PALETTE[0])
        fill.setAlpha(115)
        for k, (name, row) in enumerate(zip_strict(data.categories, data.values)):
            y = area.y() + (k + 0.5) * line
            half = line * 0.34
            painter.setPen(TEXT)
            _text(painter, QRectF(area.x(), y - 7, label_w - 4, 14), name)
            painter.setPen(QPen(MUTED, 1))
            painter.drawLine(QPointF(x(row[0]), y), QPointF(x(row[4]), y))
            for end in (row[0], row[4]):
                painter.drawLine(QPointF(x(end), y - half / 1.5), QPointF(x(end), y + half / 1.5))
            painter.setPen(QPen(QColor(PALETTE[0]), 1))
            painter.setBrush(QBrush(fill))
            painter.drawRect(QRectF(x(row[1]), y - half, max(1.0, x(row[3]) - x(row[1])), 2 * half))
            painter.setPen(QPen(QColor("#14365c"), 2.5))
            painter.drawLine(QPointF(x(row[2]), y - half), QPointF(x(row[2]), y + half))
            painter.setPen(QPen(QColor("#d7191c"), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for _label, value in data.outliers[k]:
                painter.drawEllipse(QPointF(x(value), y), 2.5, 2.5)
        painter.setPen(TEXT)
        for value, flag in ((low, Qt.AlignmentFlag.AlignLeft), (high, Qt.AlignmentFlag.AlignRight)):
            _text(painter, QRectF(start, area.bottom() - 13, width, 13),
                  format_number(value, unit, data.decimals), flag)

    def _paint_sankey(self, painter: QPainter, area: QRectF, data) -> None:
        out = [sum(v or 0 for v in row) for row in data.values]
        into = [sum(row[k] or 0 for row in data.values) for k in range(len(data.series))]
        total = sum(out)
        height = area.height() - 16
        gap = 4.0
        if not total or height <= gap * max(len(out), len(into)):
            self._message(painter, tr("Aucun flux") if not total else tr("Agrandissez la tuile"))
            return
        scale = (height - gap * (max(len(out), len(into)) - 1)) / total
        side, bar = min(100.0, area.width() * 0.25), 8.0

        def place(totals: list[float]) -> list[float]:
            y = area.y() + (height - sum(v * scale for v in totals) - gap * (len(totals) - 1)) / 2
            at = []
            for value in totals:
                at.append(y)
                y += value * scale + gap
            return at

        left_at, right_at, used = place(out), place(into), [0.0] * len(into)
        x0, x1 = area.x() + side + bar, area.right() - side - bar
        middle = (x0 + x1) / 2
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i, row in enumerate(data.values):
            y = left_at[i]
            for k, value in enumerate(row):
                if not value:
                    continue
                h = value * scale
                top, end = y + h / 2, right_at[k] + used[k] + h / 2
                color = QColor(PALETTE[i % len(PALETTE)])
                color.setAlpha(115)
                painter.setPen(QPen(color, max(0.5, h), Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                path = QPainterPath(QPointF(x0, top))
                path.cubicTo(QPointF(middle, top), QPointF(middle, end), QPointF(x1, end))
                painter.drawPath(path)
                y += h
                used[k] += h
        for names, totals, at, x, left in ((data.categories, out, left_at, x0 - bar, True),
                                           (data.series, into, right_at, x1, False)):
            for k, (name, value) in enumerate(zip_strict(names, totals)):
                h = max(1.0, value * scale)
                painter.fillRect(QRectF(x, at[k], bar, h),
                                 QColor(PALETTE[k % len(PALETTE)] if left else "#6b7480"))
                painter.setPen(TEXT)
                label = QRectF(area.x() if left else x + bar + 4, at[k] + h / 2 - 7, side - 4, 14)
                _text(painter, label, name, Qt.AlignmentFlag.AlignRight if left
                      else Qt.AlignmentFlag.AlignLeft)
        painter.setPen(TEXT)
        _text(painter, QRectF(area.x(), area.bottom() - 13, area.width(), 13), data.note)

    def _paint_matrix(self, painter: QPainter, area: QRectF, data) -> None:
        peak = max((v or 0 for row in data.values for v in row), default=0)
        if not peak:
            self._message(painter, tr("Aucun flux"))
            return
        label_w = min(90.0, area.width() * 0.25)
        width = (area.width() - label_w) / len(data.series)
        line = min(22.0, (area.height() - 30) / len(data.categories))
        if line < 8 or width < 14:
            self._message(painter, tr("Matrice trop grande : agrandissez la tuile"))
            return
        painter.setPen(TEXT)
        for k, name in enumerate(data.series):
            _text(painter, QRectF(area.x() + label_w + k * width, area.y(), width - 2, 13), name)
        for i, (name, row) in enumerate(zip_strict(data.categories, data.values)):
            y = area.y() + 15 + i * line
            painter.setPen(TEXT)
            _text(painter, QRectF(area.x(), y, label_w - 4, line), name)
            for k, value in enumerate(row):
                if value is None:
                    continue
                cell = QRectF(area.x() + label_w + k * width, y, width - 1, line - 1)
                color = QColor(PALETTE[0])
                color.setAlphaF(0.12 + 0.88 * value / peak)
                painter.fillRect(cell, color)
                painter.setPen(QColor("#ffffff") if value / peak > 0.55 else TEXT)
                _text(painter, cell, format_number(value), Qt.AlignmentFlag.AlignHCenter)
        painter.setPen(TEXT)
        _text(painter, QRectF(area.x(), area.bottom() - 13, area.width(), 13), data.note)

    def _paint_ternary(self, painter: QPainter, area: QRectF, data) -> None:
        if not data.values:
            self._message(painter, tr("Aucune donnée"))
            return
        side = max(20.0, min(area.width() - 8, (area.height() - 30) / 0.866))
        left = QPointF(area.center().x() - side / 2, area.bottom() - 16)
        right = QPointF(left.x() + side, left.y())
        top = QPointF(area.center().x(), left.y() - side * 0.866)

        def at(a: float, b: float, c: float) -> QPointF:     # parts en % : haut, droite, gauche
            return QPointF((a * top.x() + b * right.x() + c * left.x()) / 100,
                           (a * top.y() + b * right.y() + c * left.y()) / 100)

        painter.setPen(QPen(QColor("#e2e6ec"), 1))
        for v in (20, 40, 60, 80):
            painter.drawLine(at(v, 100 - v, 0), at(v, 0, 100 - v))
            painter.drawLine(at(100 - v, v, 0), at(0, v, 100 - v))
            painter.drawLine(at(100 - v, 0, v), at(0, 100 - v, v))
        painter.setPen(QPen(MUTED, 1))
        for a, b in ((left, right), (right, top), (top, left)):
            painter.drawLine(a, b)
        painter.setPen(TEXT)
        painter.setFont(_font(8))
        _text(painter, QRectF(area.x(), top.y() - 15, area.width(), 14), data.series[0] + " ↑",
              Qt.AlignmentFlag.AlignHCenter)
        _text(painter, QRectF(area.x(), left.y() + 2, area.width(), 14), "← " + data.series[2])
        _text(painter, QRectF(area.x(), left.y() + 2, area.width(), 14), data.series[1] + " →",
              Qt.AlignmentFlag.AlignRight)
        groups = list(dict.fromkeys(data.groups))
        painter.setPen(Qt.PenStyle.NoPen)
        for values, group in zip_strict(data.values, data.groups):
            color = QColor(PALETTE[groups.index(group) % len(PALETTE)])
            color.setAlpha(190)
            painter.setBrush(QBrush(color))
            painter.drawEllipse(at(*values), 2.8, 2.8)

    def _paint_curve(self, painter: QPainter, area: QRectF, data, kind: str) -> None:
        """Courbe de Lorenz (échelles en %) ou rang-taille (échelles logarithmiques)."""
        if not data.values:
            self._message(painter, data.warnings[0] if data.warnings else tr("Aucune donnée"))
            return
        plot = area.adjusted(30, 2, -6, -30)
        if kind == "lorenz":
            side = max(10.0, min(plot.width(), plot.height()))
            plot = QRectF(plot.x(), plot.y(), side, side)
            points = [(x / 100, y / 100) for x, y in data.values]
        else:
            x1 = math.log10(max(2, len(data.values)))
            y0 = math.log10(data.values[-1][1])
            y1 = math.log10(data.values[0][1])
            y1 = y1 if y1 != y0 else y0 + 1
            points = [(math.log10(r) / x1, (math.log10(v) - y0) / (y1 - y0)) for r, v in data.values]
        dots = [QPointF(plot.x() + plot.width() * x, plot.bottom() - plot.height() * y) for x, y in points]
        painter.setPen(QPen(MUTED, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(plot)
        if kind == "lorenz":
            painter.setPen(QPen(MUTED, 1, Qt.PenStyle.DashLine))
            painter.drawLine(plot.bottomLeft(), plot.topRight())
            painter.setPen(QPen(QColor(PALETTE[0]), 2.5))
            for a, b in zip(dots, dots[1:]):
                painter.drawLine(a, b)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(PALETTE[0])))
            for point in dots:
                painter.drawEllipse(point, 2.5, 2.5)
        painter.setPen(TEXT)
        painter.setFont(_font(8, True))
        _text(painter, QRectF(area.x(), area.bottom() - 14, area.width(), 14), data.note)

    def _paint_table(self, painter: QPainter, content: Content) -> None:
        options = self.canvas.component(self.cid).options
        fields = list(options.get("fields", []))
        dataset = options.get("dataset")
        columns = self.canvas.columns_of(dataset)
        rows = self.canvas.rows_of(dataset)
        total = len(next(iter(columns.values()))) if columns else 0
        count = tr("{0} ({1} ligne sur {2})") if len(rows) == 1 else tr("{0} ({1} lignes sur {2})")
        self._title(painter, count.format(
                                 options.get('title') or tr("Tableau"),
                                 len(rows),
                                 total))
        body = self.body()
        if not fields:
            return
        line = 18.0
        width = body.width() / len(fields)
        painter.setFont(_font(8, True))
        painter.setPen(TEXT)
        names = content.names(dataset)
        meta = field_meta(content.dashboard, dataset)
        for k, name in enumerate(fields):
            _text(painter, QRectF(body.x() + k * width, body.y(), width - 4, line),
                  titled(names.get(name, name), *meta.get(name, ("", ""))))
        painter.setPen(BORDER)
        painter.drawLine(QPointF(body.x(), body.y() + line), QPointF(body.right(), body.y() + line))
        painter.setFont(_font(8))
        visible = max(0, int((body.height() - line) // line))
        self.scroll = max(0, min(self.scroll, max(0, len(rows) - visible)))
        for r, i in enumerate(rows[self.scroll:self.scroll + visible]):
            y = body.y() + line * (r + 1)
            painter.setPen(TEXT)
            for k, name in enumerate(fields):
                value = columns[name][i] if name in columns else None
                text = format_number(value) if isinstance(value, (int, float)) else ("" if value is None
                                                                                     else str(value))
                _text(painter, QRectF(body.x() + k * width, y, width - 4, line), text)

    def _paint_group(self, painter: QPainter, _content: Content) -> None:
        title = self.canvas.component(self.cid).options.get("title", "")
        painter.setFont(_font(10, True))
        painter.setPen(TEXT)
        _text(painter, QRectF(10, 6, self.size.width() - 20, 20), title or tr("Groupe"))

    def _paint_filter(self, painter: QPainter, content: Content) -> None:
        options = self.canvas.component(self.cid).options
        names = options.get("fields") or [options.get("field")]
        painter.setFont(_font(9))
        x, y = 8.0, 8.0
        labels = content.names(options.get("dataset"))
        for name in (labels.get(n, n) for n in names):
            width = QFontMetrics(painter.font()).horizontalAdvance(f"{name} ▾") + 16
            painter.setPen(QPen(BORDER, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(x, y, width, 22), 5, 5)
            painter.setPen(TEXT)
            _text(painter, QRectF(x + 8, y, width - 8, 22), f"{name} ▾")
            x += width + 6
        targets = options.get("targets") or []
        titles = {c.id: c.options.get("title") or c.id for c in content.dashboard.components}
        scope = (tr("Filtre : ") + ", ".join(titles.get(t, t) for t in targets)) if targets else \
            tr("Filtre tout l'onglet")
        painter.setFont(_font(8))
        painter.setPen(MUTED)
        if y + 26 + 14 <= self.size.height():
            _text(painter, QRectF(8, y + 26, self.size.width() - 16, 14), scope)
        else:
            _text(painter, QRectF(x + 4, y, self.size.width() - x - 8, 22), scope)

    def _paint_text(self, painter: QPainter, _content: Content) -> None:
        options = self.canvas.component(self.cid).options
        if options.get("text") and options.get("style") in ("markdown", "facts"):
            (self._paint_markdown if options["style"] == "markdown" else self._paint_facts)(painter, options)
            return
        title = options.get("style") == "title"
        painter.setPen(TEXT)
        painter.setFont(_font(15 if title else 9, title))
        align = {"center": Qt.AlignmentFlag.AlignHCenter, "right": Qt.AlignmentFlag.AlignRight}.get(
            options.get("align"), Qt.AlignmentFlag.AlignLeft)
        text = options.get("text") or (tr("(titre vide)") if title else tr("(texte vide)"))
        flow = QTextOption(align | (Qt.AlignmentFlag.AlignVCenter if title else Qt.AlignmentFlag.AlignTop))
        flow.setWrapMode(QTextOption.WrapMode.WordWrap)
        painter.drawText(self.body(), text, flow)

    def _paint_markdown(self, painter: QPainter, options: dict) -> None:
        """Titres, listes et gras comme dans la page exportée, et non les marques # et **."""
        body = self.body()
        document = QTextDocument()
        document.setDefaultFont(_font(9))
        document.setDocumentMargin(0)
        document.setDefaultStyleSheet(
            "h2 { font-size: 13pt; margin: 2px 0 4px 0 } h3 { font-size: 11pt; margin: 6px 0 2px 0 } "
            "h4 { font-size: 9pt; margin: 4px 0 2px 0 } p, ul, ol { margin: 2px 0 }")
        option = document.defaultTextOption()
        sides = {"center": Qt.AlignmentFlag.AlignHCenter, "right": Qt.AlignmentFlag.AlignRight}
        option.setAlignment(sides.get(options.get("align"), Qt.AlignmentFlag.AlignLeft))
        document.setDefaultTextOption(option)
        document.setHtml(to_html(options["text"]))
        document.setTextWidth(body.width())
        painter.save()
        painter.translate(body.topLeft())
        painter.setPen(TEXT)
        document.drawContents(painter, QRectF(0, 0, body.width(), body.height()))
        painter.restore()

    def _paint_facts(self, painter: QPainter, options: dict) -> None:
        body = self.body()
        items = facts(options["text"])
        columns = max(1, min(len(items), int(body.width() // 150)))
        width, height, gap = (body.width() - 8 * (columns - 1)) / columns, 38.0, 8.0
        for k, (label, value) in enumerate(items):
            top = body.y() + (k // columns) * (height + gap)
            if top + height > body.bottom() + 1:
                break
            box = QRectF(body.x() + (k % columns) * (width + gap), top, width, height)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#f3f6fa")))
            painter.drawRoundedRect(box, 6, 6)
            painter.setPen(MUTED)
            painter.setFont(_font(7.5))
            _text(painter, QRectF(box.x() + 8, box.y() + 3, box.width() - 16, 14), label)
            painter.setPen(TEXT)
            painter.setFont(_font(10, True))
            _text(painter, QRectF(box.x() + 8, box.y() + 18, box.width() - 16, 18), value)

    def _paint_image(self, painter: QPainter, _content: Content) -> None:
        file = self.canvas.component(self.cid).options.get("file", "")
        image = self.canvas.picture(file)
        body = self.body()
        if image is None or image.isNull():
            self._message(painter, tr("Image introuvable ou illisible"))
            return
        scaled = image.size().scaled(body.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF(body.x() + (body.width() - scaled.width()) / 2,
                        body.y() + (body.height() - scaled.height()) / 2, scaled.width(), scaled.height())
        painter.drawImage(target, image)

    def _paint_sources(self, painter: QPainter, content: Content) -> None:
        self._title(painter, tr("Sources"))
        body = self.body()
        painter.setFont(_font(8))
        painter.setPen(TEXT)
        lines = []
        for source in content.dashboard.sources:
            lines.append(source.layer_name)
            lines += [f"   {note}" for note in source.notes]
        for k, text in enumerate(lines):
            if (k + 1) * 16 > body.height():
                break
            _text(painter, QRectF(body.x(), body.y() + 16 * k, body.width(), 16), text)

    def _paint_map(self, painter: QPainter, content: Content) -> None:
        block = content.block(self.cid)
        title = None if self.cid == MAIN_MAP else self.canvas.option(self.cid, "title")
        self._title(painter, title or (block or {}).get("label") or tr("Carte"))
        body = self.body()
        painter.fillRect(body, QColor("#eef1f4"))
        if block is None:
            why = content.map_message if self.cid == MAIN_MAP else ""
            self._message(painter, why or tr("Carte non dessinée"))
            return
        if content.shapes is None:
            self._message(painter, tr("Lecture des géométries…"))
            return
        key = (int(body.width()), int(body.height()), self.extent_key(), self.canvas.selected,
               self.canvas.filter_version, id(block))
        if self._image is None or self._image_key != key:
            self._image = self._render_map(content, body)
            self._image_key = key
        painter.drawImage(body.topLeft(), self._image)
        self._paint_legend(painter, block, body)

    def extent_key(self) -> tuple:
        e = self.extent
        return (e.x(), e.y(), e.width(), e.height()) if e is not None else ()

    def map_transform(self, body: QRectF):
        """Échelle et décalage du monde (Web Mercator, y vers le haut) vers la tuile."""
        extent = self.extent or self.canvas.world
        if extent is None or extent.width() <= 0 or extent.height() <= 0:
            return None
        scale = min(body.width() / extent.width(), body.height() / extent.height())
        dx = body.x() + (body.width() - extent.width() * scale) / 2 - extent.x() * scale
        dy = body.y() + (body.height() - extent.height() * scale) / 2 + extent.bottom() * scale
        return scale, dx, dy

    def _render_map(self, content: Content, body: QRectF) -> QImage:
        image = QImage(max(1, int(body.width())), max(1, int(body.height())), QImage.Format.Format_ARGB32)
        image.fill(QColor("#eef1f4"))
        transform = self.map_transform(QRectF(0, 0, body.width(), body.height()))
        if transform is None:
            return image
        scale, dx, dy = transform
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        block = content.block(self.cid)
        proportional = block["template"] == "proportional_symbols"
        order = list(range(len(content.shapes)))
        if self.canvas.selected is not None:
            order.remove(self.canvas.selected)
            order.append(self.canvas.selected)
        shown = self.canvas.visible_for(self.cid)
        for i in order:
            shape = content.shapes[i]
            if shape is None or (shown is not None and not shown[i]):     # écartée par un filtre
                continue
            on = i == self.canvas.selected
            if block["template"] in OVERLAYS:             # fond discret, symboles ensuite
                color = QColor(block["baseFill"])
            else:
                color = QColor(color_of(block, i))
            color.setAlphaF(0.85)
            pen = QPen(QColor("#d7191c") if on else QColor("#ffffff"), 2.5 if on else 0.5)
            point_radius = 5.0
            member = block["values"][i] if block["template"] == "qgis" else None
            if member is not None:                        # style repris de la couche QGIS
                color.setAlphaF(block["opacities"][member])
                point_radius = block["radii"][member] or point_radius
                if not on:
                    stroke = block["strokes"][member]
                    pen = (QPen(QColor(stroke), block["widths"][member]) if stroke
                           else QPen(Qt.PenStyle.NoPen))
            if block["template"] in OVERLAYS:
                if isinstance(shape, QPointF):
                    continue
                pen = QPen(QColor("#d7191c") if on else QColor("#9aa4b2"), 2.5 if on else 0.6)
            painter.setPen(pen)
            painter.setBrush(QBrush(color))
            if isinstance(shape, QPointF) or proportional:
                center = shape if isinstance(shape, QPointF) else shape.boundingRect().center()
                radius = radius_of(block, i) if proportional else point_radius
                if radius > 0:
                    point = QPointF(center.x() * scale + dx, -center.y() * scale + dy)
                    painter.drawEllipse(point, radius, radius)
                continue
            painter.save()
            painter.translate(dx, dy)
            painter.scale(scale, -scale)
            pen = painter.pen()
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawPath(shape)
            painter.restore()
        if block["template"] in OVERLAYS:
            self._paint_symbols(painter, content, block, order, shown, transform)
        for color, _label, shapes in content.overlays:       # repères par-dessus la carte
            fill = QColor(color)
            fill.setAlphaF(0.25)
            pen = QPen(QColor(color), 1.5)
            pen.setCosmetic(True)
            for shape in shapes:
                painter.setPen(pen)
                painter.setBrush(QBrush(fill))
                if isinstance(shape, QPointF):
                    painter.setBrush(QBrush(QColor(color)))
                    painter.drawEllipse(QPointF(shape.x() * scale + dx, -shape.y() * scale + dy), 4, 4)
                    continue
                painter.save()
                painter.translate(dx, dy)
                painter.scale(scale, -scale)
                painter.drawPath(shape)
                painter.restore()
        painter.end()
        return image

    def _paint_symbols(self, painter: QPainter, content: Content, block: dict, order: list[int], shown,
                       transform) -> None:
        """Cercles colorés, camemberts, barres ou points de densité, comme dans la page."""
        scale, dx, dy = transform
        kind = block["template"]
        if kind == "colored_symbols":                          # les petits cercles dessus
            order = sorted(order, key=lambda i: -circle_radius(block, i))
        for i in order:
            shape = content.shapes[i]
            if shape is None or (shown is not None and not shown[i]):
                continue
            if kind == "dots":
                self._paint_dots(painter, shape, block, i, transform)
                continue
            center = shape if isinstance(shape, QPointF) else shape.boundingRect().center()
            at = QPointF(center.x() * scale + dx, -center.y() * scale + dy)
            on = i == self.canvas.selected
            if kind == "colored_symbols":
                radius = circle_radius(block, i)
                if radius:
                    painter.setPen(QPen(QColor("#d7191c" if on else "#333333"), 2.5 if on else 0.7))
                    painter.setBrush(QBrush(QColor(class_color(block, block["colorValues"][i]))))
                    painter.drawEllipse(at, radius, radius)
                continue
            parts = block["parts"][i]
            if not parts:
                continue
            painter.setPen(QPen(QColor("#d7191c" if on else "#333333"), 2 if on else 0.6))
            if kind == "bars":
                left = at.x() - len(parts) * BAR_WIDTH / 2
                for s, value in enumerate(parts):
                    height = max(1.0, block["height"] * value / block["maxPart"]) if value else 0.0
                    painter.setBrush(QBrush(QColor(block["colors"][s])))
                    painter.drawRect(QRectF(left + s * BAR_WIDTH, at.y() - height, BAR_WIDTH, height))
                continue
            total = block["totals"][i]
            if kind == "stacked":
                share = 1 if block["fixed"] else total / (block["maxTotal"] or 1)
                full = block["height"] * share
                top = at.y()
                for s, value in enumerate(parts):
                    if value:
                        height = full * value / total
                        top -= height
                        painter.setBrush(QBrush(QColor(block["colors"][s])))
                        painter.drawRect(QRectF(at.x() - STACK_WIDTH / 2, top, STACK_WIDTH, height))
                continue
            if kind == "text":
                painter.setFont(_font(8))
                top = at.y() - TEXT_LINE * len(parts) / 2
                for s, value in enumerate(parts):
                    cell = QRectF(at.x() - TEXT_WIDTH / 2, top + s * TEXT_LINE, TEXT_WIDTH, TEXT_LINE)
                    color = QColor(block["colors"][s])
                    painter.setBrush(QBrush(color))
                    painter.drawRect(cell)
                    painter.save()
                    painter.setPen(QColor("#000000" if color.lightness() > 140 else "#FFFFFF"))
                    painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, format_number(value))
                    painter.restore()
                continue
            radius = (block["fixedRadius"] if block["fixed"]
                      else max(4.0, block["radius"] * (total / (block["maxTotal"] or 1)) ** 0.5))
            circle = QRectF(at.x() - radius, at.y() - radius, 2 * radius, 2 * radius)
            start = 90 * 16
            for s, value in enumerate(parts):
                if value:
                    span = -round(value / total * 360 * 16)
                    painter.setBrush(QBrush(QColor(block["colors"][s])))
                    painter.drawPie(circle, start, span)
                    start += span

    def _paint_dots(self, painter: QPainter, shape, block: dict, i: int, transform) -> None:
        scale, dx, dy = transform
        count = block["dots"][i]
        if not count or isinstance(shape, QPointF):
            return
        key = (i, count, id(shape))
        if key not in self.canvas.dot_cache:
            box = shape.boundingRect()
            self.canvas.dot_cache[key] = scatter_points(
                count, (box.left(), box.top(), box.right(), box.bottom()),
                lambda x, y: shape.contains(QPointF(x, y)), i)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(block["color"])))
        for x, y in self.canvas.dot_cache[key]:
            painter.drawEllipse(QPointF(x * scale + dx, -y * scale + dy), 1.6, 1.6)

    def _paint_legend(self, painter: QPainter, block: dict, body: QRectF) -> None:
        if block["template"] == "bivariate":
            box = QRectF(body.x() + 6, body.bottom() - 62, 50, 56)
            for y in range(3):
                for x in range(3):
                    painter.fillRect(QRectF(box.x() + 4 + 14 * x, box.y() + 4 + 14 * (2 - y), 14, 14),
                                     QColor(block["colors"][3 * y + x]))
            painter.setPen(TEXT)
            painter.setFont(_font(8))
            _text(painter, QRectF(box.right() + 4, box.y() + 4, 160, 14), "↑ " + block["yLabel"])
            _text(painter, QRectF(box.right() + 4, box.y() + 34, 160, 14), "→ " + block["xLabel"])
            return
        if block["template"] in ("pie", "bars", "stacked", "text"):
            items = list(zip_strict(block["colors"], block["series"]))
        elif block["template"] == "dots":
            items = [(block["color"], tr("1 point = {0}").format(format_number(block['dotValue'])))]
        elif block["template"] == "categorical":
            items = list(zip(block["colors"], block["categories"]))
        elif block["template"] == "qgis":
            items = [(fill if opacity else stroke or fill, label)
                     for fill, opacity, stroke, label in zip_strict(
                         block["colors"], block["opacities"], block["strokes"], block["categories"])]
        elif block["template"] in ("choropleth", "colored_symbols", "dorling", "cartogram"):
            items = [(c, f"{format_number(lo)} – {format_number(hi)}")
                     for c, (lo, hi) in zip(block["colors"], block["ranges"])]
        else:
            return
        painter.setFont(_font(8))
        height = 14 * len(items) + 8
        box = QRectF(body.x() + 6, body.bottom() - height - 6, 150, height)
        if box.top() < body.top():
            return
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 230)))
        painter.drawRoundedRect(box, 4, 4)
        for k, (color, text) in enumerate(items):
            y = box.y() + 4 + 14 * k
            painter.fillRect(QRectF(box.x() + 6, y + 2, 10, 10), QColor(color))
            painter.setPen(TEXT)
            _text(painter, QRectF(box.x() + 20, y, box.width() - 24, 14), str(text))

    # ---- souris et clavier
    def mousePressEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.canvas.editing:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:     # Ctrl + clic : ajoute ou retire
                self.setSelected(not self.isSelected())
                if self.isSelected():
                    self.canvas.anchor = self.cid
                event.accept()
                return
            if not self.isSelected():
                self.scene().clearSelection()
            self.setSelected(True)
            self.canvas.anchor = self.cid
            self.setFocus()
            if self.frame.locked:
                event.accept()
                return
            mode = "resize" if self.handle().contains(event.pos()) else "move"
            group = ({t.cid: t.frame for t in self.canvas.selected_tiles() if not t.frame.locked}
                     if mode == "move" else {self.cid: self.frame})
            if mode == "move":                           # un groupe emmène les tuiles posées dedans
                frames = self.canvas.frames.get(self.canvas.page_id, {})
                for gid in [c for c in group if self.canvas.tiles[c].kind == "group"]:
                    for cid in members(frames, gid):
                        if not frames[cid].locked:
                            group[cid] = frames[cid]
            self._drag = (mode, event.scenePos(), frame_rect(self.frame), group)
            event.accept()
            return
        if self.kind == "map":
            self._drag = ("pan", event.pos(), self.extent or self.canvas.world, None)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        if self._drag is None:
            return
        mode, start, rect, group = self._drag
        if mode == "pan":
            transform = self.map_transform(self.body())
            if transform and rect is not None:
                delta = (event.pos() - start) / transform[0]
                self.extent = rect.translated(-delta.x(), delta.y())
                self.update()
            return
        delta = event.scenePos() - start
        if mode == "resize":
            target = QRectF(rect.topLeft(), QSizeF(max(20.0, rect.width() + delta.x()),
                                                   max(20.0, rect.height() + delta.y())))
            self.place(rect_frame(target, self.kind))
            return
        own = group[self.cid]
        moved = rect_frame(rect.translated(delta), self.kind)
        dx, dy = shift(group, moved.x - own.x, moved.y - own.y)
        for cid, f in group.items():                     # toutes les tuiles choisies bougent ensemble
            self.canvas.tiles[cid].place(replace(f, x=f.x + dx, y=f.y + dy))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        drag, self._drag = self._drag, None
        if drag is None:
            return
        mode, start, _rect, group = drag
        if mode == "pan":
            if (event.pos() - start).manhattanLength() < 3:
                self.canvas.select_at(self, event.pos())
            return
        changes = {cid: (before, self.canvas.tiles[cid].frame) for cid, before in group.items()
                   if self.canvas.tiles[cid].frame != before}
        for cid, (before, _after) in changes.items():
            self.canvas.tiles[cid].place(before)
        self.canvas.push_many(changes, tr("Déplacer") if mode == "move" else tr("Redimensionner"))

    def wheelEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        if self.canvas.editing:
            event.ignore()
            return
        if self.kind == "map":
            # la molette fait défiler la page ; Ctrl + molette zoome, comme dans le dashboard exporté
            if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                event.ignore()
                return
            extent = self.extent or self.canvas.world
            transform = self.map_transform(self.body())
            if extent is None or transform is None:
                return
            factor = 0.8 if event.delta() > 0 else 1.25
            scale, dx, dy = transform
            world = QPointF((event.pos().x() - dx) / scale, -(event.pos().y() - dy) / scale)
            self.extent = QRectF(world.x() - (world.x() - extent.x()) * factor,
                                 world.y() - (world.y() - extent.y()) * factor,
                                 extent.width() * factor, extent.height() * factor)
            self.update()
        elif self.kind == "table":
            self.scroll = max(0, self.scroll + (-3 if event.delta() > 0 else 3))
            self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        if not self.canvas.editing and self.kind == "map":
            self.extent = None
            self.update()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        moves = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1),
                 Qt.Key.Key_Down: (0, 1)}
        if not self.canvas.editing or event.key() not in moves:
            event.ignore()
            return
        dx, dy = moves[event.key()]
        tiles = [t for t in (self.canvas.selected_tiles() or [self]) if not t.frame.locked]
        changes = {}
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:        # Maj + flèche : taille
            for tile in tiles:
                f = tile.frame
                changes[tile.cid] = (f, clamp(replace(f, w=f.w + dx, h=f.h + dy), tile.kind))
        else:
            dx, dy = shift({t.cid: t.frame for t in tiles}, dx, dy)
            for tile in tiles:
                f = tile.frame
                changes[tile.cid] = (f, replace(f, x=f.x + dx, y=f.y + dy))
        self.canvas.push_many({c: v for c, v in changes.items() if v[0] != v[1]}, tr("Déplacer au clavier"))


class PageScene(QGraphicsScene):
    """La page : fond, limites et grille (en mode édition)."""

    def __init__(self, canvas: LayoutCanvas) -> None:
        super().__init__()
        self.canvas = canvas

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802 - nom imposé par Qt
        painter.fillRect(rect, QColor("#c9ced6"))
        page = self.sceneRect()
        painter.fillRect(page, QColor("#eef1f5"))
        if not self.canvas.editing:
            return
        painter.setPen(QPen(QColor("#dde2e8"), 0))
        for k in range(COLUMNS):
            x = k * (CELL + GAP)
            painter.fillRect(QRectF(x, page.top(), CELL, page.height()), QColor("#e6eaf0"))
        y = 0.0
        while y < page.bottom():
            painter.drawLine(QPointF(page.left(), y), QPointF(page.right(), y))
            y += ROW + GAP


class LayoutCanvas(QWidget):
    """Barre d'outils et page de dashboard ; `changed` signale une disposition modifiée."""

    changed = pyqtSignal()
    selection_changed = pyqtSignal()
    page_changed = pyqtSignal()               # onglet affiché
    delete_requested = pyqtSignal()           # touche Suppr. sur la page
    field_dropped = pyqtSignal(str, int, int, QPoint)     # champ, colonne, rangée, position à l'écran

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.content: Content | None = None
        self.editing = True
        self.selected: int | None = None                  # entité choisie sur la carte (consultation)
        self.dot_cache: dict = {}
        self.world: QRectF | None = None
        self.frames: dict[str, dict[str, Frame]] = {}      # page → composant → cadre
        self.page_id: str | None = None
        self.tiles: dict[str, Tile] = {}
        self.undo_stack = QUndoStack(self)
        self._chart_cache: dict = {}
        self.anchor: str | None = None                   # dernière tuile cliquée : référence des tailles
        self.filters: list[Filter] = []
        self.visible: list[bool] | None = None           # lignes retenues par les filtres (None : toutes)
        self.filter_owners: list = []     # par filtre : None (en-tête) ou (tuile, onglet, cibles, table)
        self.scope: str | None = None                     # tuile en cours de dessin
        self.filter_version = 0
        self.filter_widgets: dict[str, tuple] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.page_box = QComboBox(self)         # onglet courant, choisi dans la structure : non affiché
        self.page_box.hide()
        self.mode_button = QPushButton(tr("Mode consultation"))
        self.mode_button.setCheckable(True)
        self.mode_button.setToolTip(tr("Édition : déplacer et redimensionner les tuiles. Consultation : "
                                       "naviguer sur la carte, cliquer une entité, faire défiler le "
                                       "tableau."))
        self.undo_button, self.redo_button = QPushButton(tr("Annuler", "undo")), QPushButton(tr("Rétablir"))
        self.undo_button.setShortcut(QKeySequence(QKeySequence.StandardKey.Undo))
        self.redo_button.setShortcut(QKeySequence(QKeySequence.StandardKey.Redo))
        self.reset_button = QPushButton(tr("Disposition par défaut"))
        self.zoom_in, self.zoom_out = QPushButton("+"), QPushButton("−")
        self.zoom_fit = QPushButton(tr("Ajuster"))
        for button in (self.zoom_in, self.zoom_out):
            button.setFixedWidth(28)
        self.zoom_in.setToolTip(tr("Zoom avant"))
        self.zoom_out.setToolTip(tr("Zoom arrière"))
        self.zoom_fit.setToolTip(tr("La page sur toute la largeur"))
        self.align_button = QToolButton()
        self.align_button.setText(tr("Aligner"))
        self.align_button.setToolTip(tr("Aligner ou répartir les tuiles choisies (Ctrl + clic pour en "
                                        "choisir plusieurs, Ctrl+A pour toutes)"))
        self.align_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.align_button)
        self.align_actions = {}
        for how, text in ALIGNMENTS.items():
            action = menu.addAction(text)
            action.triggered.connect(lambda _checked=False, h=how: self.align_selected(h))
            self.align_actions[how] = action
        self.align_button.setMenu(menu)
        self.lock_button = QPushButton(tr("Verrouiller"))
        self.lock_button.setToolTip(tr("Une tuile verrouillée ne se déplace plus et ne se redimensionne "
                                       "plus, même avec « Aligner » ou « Disposition par défaut »"))
        for widget in (self.mode_button, self.undo_button, self.redo_button, self.zoom_out,
                       self.zoom_in, self.zoom_fit):
            bar.addWidget(widget)
        bar.addStretch(1)
        for widget in (self.align_button, self.lock_button, self.reset_button):
            bar.addWidget(widget)
        layout.addLayout(bar)
        self.header = QFrame()                  # en-tête du dashboard exporté : logo, marque, titre
        self.header.setObjectName("dashboardHeader")
        head = QHBoxLayout(self.header)
        head.setContentsMargins(10, 4, 10, 4)
        self.header_logo, self.header_brand, self.header_title = QLabel(), QLabel(), QLabel()
        self.header_title.setMinimumWidth(40)
        head.addWidget(self.header_logo)
        head.addWidget(self.header_brand)
        head.addWidget(self.header_title, 1)
        self.header.setVisible(False)
        layout.addWidget(self.header)
        self.props = self._build_props()        # réglages de la tuile choisie, placés dans le panneau
        self.filter_bar = QWidget()
        self.filter_row = QHBoxLayout(self.filter_bar)
        self.filter_row.setContentsMargins(0, 0, 0, 0)
        self.filter_bar.setVisible(False)
        layout.addWidget(self.filter_bar)
        self.scene = PageScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.viewport().setAcceptDrops(True)
        self.view.viewport().installEventFilter(self)        # champs glissés sur l'aperçu
        layout.addWidget(self.view, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.page_box.currentIndexChanged.connect(self._page_chosen)
        self.mode_button.toggled.connect(self.set_editing)
        self.undo_button.clicked.connect(self.undo_stack.undo)
        self.redo_button.clicked.connect(self.undo_stack.redo)
        self.undo_stack.canUndoChanged.connect(self.undo_button.setEnabled)
        self.undo_stack.canRedoChanged.connect(self.redo_button.setEnabled)
        self.undo_button.setEnabled(False)
        self.redo_button.setEnabled(False)
        self.reset_button.clicked.connect(self.reset_page)
        self.zoom_in.clicked.connect(lambda: self.view.scale(1.25, 1.25))
        self.zoom_out.clicked.connect(lambda: self.view.scale(0.8, 0.8))
        self.zoom_fit.clicked.connect(self.fit)
        self.scene.selectionChanged.connect(self.selection_changed.emit)
        self.scene.selectionChanged.connect(self.update_align_actions)
        self.lock_button.clicked.connect(self.toggle_lock)
        self.prop_style.activated.connect(self._props_edited)
        self.prop_align.activated.connect(self._props_edited)
        self.prop_text.textChanged.connect(self._props_edited)
        self.prop_alt.textEdited.connect(self._props_edited)
        self.prop_browse.clicked.connect(lambda: self.change_image())
        self.prop_shared.toggled.connect(self._props_edited)
        self.prop_palette.activated.connect(self._props_edited)
        self.prop_field.activated.connect(self._map_edited)
        self.prop_denominator.activated.connect(self._map_edited)
        self.prop_dataset.activated.connect(self._dataset_edited)
        self.prop_fields.itemChanged.connect(
            lambda _item: self.set_filter_fields(self._checked(self.prop_fields)))
        self.prop_targets.itemChanged.connect(
            lambda _item: self.set_filter_targets(self._checked(self.prop_targets)))
        self._pictures: dict[str, QImage] = {}
        self.select_all = QShortcut(QKeySequence(QKeySequence.StandardKey.SelectAll), self.view)
        self.select_all.activated.connect(self.select_all_tiles)
        self.delete_key = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self.view)
        self.delete_key.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.delete_key.activated.connect(self.delete_requested.emit)
        self.update_align_actions()

    def _build_props(self) -> QWidget:
        """Réglages d'une tuile titre, texte, image, groupe, filtre, tableau ou carte à comparer."""
        props = QWidget()
        form = QVBoxLayout(props)
        form.setContentsMargins(0, 0, 0, 0)
        self.prop_rows: dict[str, QWidget] = {}

        def row(key: str, label: str, *widgets) -> None:
            holder = QWidget()
            box = QVBoxLayout(holder)
            box.setContentsMargins(0, 0, 0, 0)
            if label:
                box.addWidget(QLabel(label))
            for widget in widgets:
                box.addWidget(widget)
            form.addWidget(holder)
            self.prop_rows[key] = holder

        self.prop_style, self.prop_align = QComboBox(), QComboBox()
        for key, label in TEXT_STYLES.items():
            self.prop_style.addItem(label, key)
        for key, label in (("left", tr("À gauche")), ("center", tr("Centré")), ("right", tr("À droite"))):
            self.prop_align.addItem(label, key)
        self.prop_text = QPlainTextEdit()
        self.prop_text.setMaximumHeight(160)
        self.prop_text.setPlaceholderText(tr("Texte affiché tel quel"))
        self.prop_file = QLabel()
        self.prop_file.setWordWrap(True)
        self.prop_browse = QPushButton(tr("Changer l'image…"))
        self.prop_alt = QLineEdit()
        self.prop_alt_label = QLabel()
        self.prop_shared = QCheckBox(tr("Même échelle que la carte principale"))
        self.prop_palette = QComboBox()
        for key, label in (("", tr("Automatiques")), ("sequential", tr("Un seul dégradé (nombres, parts)")),
                           ("diverging", tr("Deux couleurs opposées (écarts)"))):
            self.prop_palette.addItem(label, key)
        self.prop_field, self.prop_denominator, self.prop_dataset = QComboBox(), QComboBox(), QComboBox()
        for box in (self.prop_field, self.prop_denominator, self.prop_dataset, self.prop_palette):
            box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(12)
        self.prop_fields, self.prop_targets = QListWidget(), QListWidget()
        self.prop_fields.setMaximumHeight(170)
        self.prop_targets.setMaximumHeight(140)
        row("style", tr("Présentation"), self.prop_style)
        row("align", tr("Alignement"), self.prop_align)
        row("text", tr("Texte"), self.prop_text)
        row("file", tr("Image"), self.prop_file, self.prop_browse)
        row("alt", "", self.prop_alt_label, self.prop_alt)
        row("map", tr("Variable"), self.prop_field)
        row("denominator", tr("Rapporter à"), self.prop_denominator)
        row("shared", "", self.prop_shared)
        row("palette", tr("Couleurs"), self.prop_palette)
        row("dataset", tr("Données lues"), self.prop_dataset)
        row("fields", tr("Champs (cochez)"), self.prop_fields)
        row("targets", tr("Éléments filtrés (aucun coché : tout l'onglet)"), self.prop_targets)
        form.addStretch(1)
        return props

    @staticmethod
    def _checked(items: QListWidget) -> list[str]:
        return [items.item(i).data(Qt.ItemDataRole.UserRole) for i in range(items.count())
                if items.item(i).checkState() == Qt.CheckState.Checked]

    @staticmethod
    def _fill_checks(box: QListWidget, items: list[tuple[str, str]], checked: list[str]) -> None:
        box.blockSignals(True)
        box.clear()
        for key, text in items:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if key in checked else Qt.CheckState.Unchecked)
            box.addItem(item)
        box.blockSignals(False)

    # ---- contenu
    def resizeEvent(self, event) -> None:  # noqa: N802 - nom imposé par Qt
        super().resizeEvent(event)
        QTimer.singleShot(0, self.fit)                    # la page reste entière à toute taille

    def set_content(self, content: Content | None, frames: dict[str, dict[str, Frame]] | None = None) -> None:
        """Affiche un dashboard construit ; `frames` : cadres enregistrés (sinon ceux du dashboard)."""
        self.content = content
        self.selected = None
        self.dot_cache = {}
        self._chart_cache = {}
        self.world = self._world_extent()
        self.undo_stack.clear()
        self.show_header()
        if content is None:
            self.frames = {}
            self._fill_pages([])
            return
        dashboard = content.dashboard
        given = frames or {}
        self.frames = {}
        for page in dashboard.pages:
            saved = given.get(page.id, page.frames)
            effective = replace(page, frames=dict(saved))
            self.frames[page.id] = frames_of(dashboard, effective)
        self._fill_pages([(p.id, p.title) for p in dashboard.pages])
        self.build_filter_bar()

    def show_header(self) -> None:
        """Logo et marque comme dans le dashboard exporté ; sans eux, la bande reste masquée."""
        dashboard = self.content.dashboard if self.content else None
        header = header_of(dashboard.metadata) if dashboard else {}
        self.header.setVisible(bool(header.get("logo") or header.get("brand")))
        if not dashboard:
            return
        picture = QPixmap(header.get("logo", "")) if header.get("logo") else QPixmap()
        self.header_logo.setVisible(not picture.isNull())
        if not picture.isNull():
            self.header_logo.setPixmap(picture.scaled(160, 32, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
        self.header_brand.setText(header.get("brand", ""))
        self.header_brand.setVisible(bool(header.get("brand")))
        self.header_title.setText(dashboard.title)

    def set_shapes(self, shapes: list | None) -> None:
        if self.content is not None:
            self.content.shapes = shapes
            self.world = self._world_extent()
            for tile in self.tiles.values():
                tile.extent = None
                tile.update()

    def _world_extent(self) -> QRectF | None:
        shapes = self.content.shapes if self.content else None
        if not shapes:
            return None
        xs, ys = [], []
        for shape in shapes:
            if isinstance(shape, QPointF):
                xs.append(shape.x())
                ys.append(shape.y())
            elif shape is not None:
                box = shape.boundingRect()
                xs += [box.left(), box.right()]
                ys += [box.top(), box.bottom()]
        if not xs:
            return None
        rect = QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
        if rect.width() == 0 or rect.height() == 0:
            rect.adjust(-500, -500, 500, 500)
        return rect.adjusted(-rect.width() * 0.03, -rect.height() * 0.03, rect.width() * 0.03,
                             rect.height() * 0.03)

    def _fill_pages(self, pages: list[tuple[str, str]]) -> None:
        current = self.page_id
        self.page_box.blockSignals(True)
        self.page_box.clear()
        for pid, title in pages:
            self.page_box.addItem(title, pid)
        index = self.page_box.findData(current)
        self.page_box.setCurrentIndex(max(0, index))
        self.page_box.blockSignals(False)
        self.show_page(self.page_box.currentData())

    def _page_chosen(self) -> None:
        self.show_page(self.page_box.currentData())
        self.build_filter_bar()

    # ---- onglets : autant que voulu, chacun avec ses éléments et ses filtres
    def page(self, pid: str | None = None):
        pid = pid or self.page_id
        return next((p for p in self.content.dashboard.pages if p.id == pid), None) if self.content else None

    def tabs(self) -> list[dict]:
        if self.content is None:
            return []
        return [{"id": p.id, "title": p.title, "components": list(p.components)}
                for p in self.content.dashboard.pages]

    def unplaced(self) -> list:
        if self.content is None:
            return []
        placed = {cid for p in self.content.dashboard.pages for cid in p.components}
        return [c for c in self.content.dashboard.components
                if c.id not in placed and c.type in PLACEABLE and c.id != "filter"]

    def _structure_changed(self, page_id: str | None = None) -> None:
        dashboard = self.content.dashboard
        for page in dashboard.pages:                           # cadres des éléments nouvellement placés
            kept = {c: f for c, f in self.frames.get(page.id, {}).items() if c in page.components}
            self.frames[page.id] = frames_of(dashboard, replace(page, frames=kept))
        for pid in [k for k in self.frames if self.page(k) is None]:
            del self.frames[pid]
        self.undo_stack.clear()                      # les étapes passées visaient l'ancienne structure
        if page_id:
            self.page_id = page_id
        self._fill_pages([(p.id, p.title) for p in dashboard.pages])
        self.build_filter_bar()
        self.changed.emit()

    def add_tab(self, title: str | None = None) -> str | None:
        if self.content is None:
            return None
        title = (title or "").strip()[:60] or tr("Nouvel onglet")
        pages = self.content.dashboard.pages
        if len(pages) >= MAX_PAGES:
            return None
        used = {p.id for p in pages}
        pid = next(f"tab-{n}" for n in range(1, 1000) if f"tab-{n}" not in used)
        at = next((i for i, p in enumerate(pages) if p.id == "sources"), len(pages))
        pages.insert(at, Page(pid, title))
        self._structure_changed(pid)
        return pid

    def rename_tab(self, title: str, page_id: str | None = None) -> None:
        page = self.page(page_id)
        if page is None:
            return
        page.title = title.strip()[:60] or page.title
        self._structure_changed()

    def duplicate_tab(self) -> str | None:
        """Copie de l'onglet courant : ses tuiles de présentation et ses filtres sont copiés ; les autres
        éléments (carte, chiffres, graphiques) ne sont placés qu'une fois et sont copiés par l'éditeur."""
        page = self.page()
        if page is None or page.id == "sources" or len(self.content.dashboard.pages) >= MAX_PAGES:
            return None
        frames = dict(self.frames.get(page.id, {}))
        pid = self.add_tab(tr("{0} (copie)").format(page.title))
        if pid is None:
            return None
        dashboard = self.content.dashboard
        used = {c.id for c in dashboard.components}
        for cid in list(page.components):
            component = self.component(cid)
            if component.type not in DECOR_TYPES or cid in ("filter", "table", MAIN_MAP):
                continue
            new = next(f"{component.type}-{n}" for n in range(1, 1000) if f"{component.type}-{n}" not in used)
            used.add(new)
            options = {k: (list(v) if isinstance(v, list) else v) for k, v in component.options.items()}
            options.pop("targets", None)
            dashboard.components.append(Component(new, component.type, options))
            self.page(pid).components.append(new)
            if cid in frames:
                self.frames[pid][new] = frames[cid]
        self._structure_changed(pid)
        return pid

    def move_tab(self, step: int) -> None:
        pages = self.content.dashboard.pages
        page = self.page()
        k = pages.index(page)
        if 0 <= k + step < len(pages):
            pages[k], pages[k + step] = pages[k + step], pages[k]
            self._structure_changed()

    def remove_tab(self) -> None:
        pages = self.content.dashboard.pages
        page = self.page()
        if page is None or len(pages) <= 1:
            return
        k = pages.index(page)
        pages.remove(page)                         # ses éléments restent, non placés, réutilisables
        self._structure_changed(pages[max(0, k - 1)].id)

    def set_filter_fields(self, fields: list[str]) -> None:
        tile = self.decor_tile()
        if tile is None or tile.kind not in ("filter", "table"):
            return
        options = self.component(tile.cid).options
        columns = self.columns_of(options.get("dataset"))
        limit = MAX_FILTERS if tile.kind == "filter" else 12
        fields = [f for f in fields if f in columns][:limit]
        if fields:
            options["fields"] = fields
            options.pop("field", None)
            self._filters_edited(tile)
        self.show_props()

    def target_choices(self) -> list[tuple[str, str]]:
        """Éléments de l'onglet qu'un filtre peut viser."""
        kinds = {"map": tr("Carte"), "indicator": tr("Chiffre"), "chart": tr("Graphique"),
                 "table": tr("Tableau")}
        page = self.page()
        return [(c.id, kinds[c.type] + colon() + self.element_name(c))
                for c in self.content.dashboard.components if c.id in page.components and c.type in kinds]

    def element_name(self, component: Component) -> str:
        """Nom lisible d'un élément, pour la structure et les listes à cocher."""
        options = component.options
        if component.type == "indicator":
            labels = {i.id: i.label for i in self.content.dashboard.indicators}
            return labels.get(options.get("indicator")) or component.id
        if component.type == "chart":
            labels = {i.id: i.label for i in self.content.dashboard.indicators}
            title = default_title(options, labels.get(options.get("indicator")),
                                  {} if options.get("dataset") else self.content.names())
            return titled(title, chart_annotation(self.content.dashboard, options, title))
        if component.type == "map":
            block = self.content.block(component.id)
            return options.get("title") or (block or {}).get("label") or tr("Carte principale")
        if component.type == "text":
            return first_line(options.get("text", ""))[:40] or tr("(texte vide)")
        if component.type == "image":
            return options.get("alt") or Path(options.get("file", "")).name
        if component.type in ("filter", "table"):
            names = self.content.names(options.get("dataset"))
            fields = options.get("fields") or ([options["field"]] if options.get("field") else [])
            return ", ".join(names.get(f, f) for f in fields[:3]) + ("…" if len(fields) > 3 else "")
        return options.get("title", "")

    def set_filter_targets(self, targets: list[str]) -> None:
        """Ce que filtre le filtre : rien de coché, tout l'onglet ; sinon les éléments cochés."""
        tile = self.decor_tile()
        if tile is None or tile.kind != "filter":
            return
        options = self.component(tile.cid).options
        known = {cid for cid, _text in self.target_choices()}
        targets = [x for x in targets if x in known]
        if targets:
            options["targets"] = targets
        else:
            options.pop("targets", None)
        self._filters_edited(tile)

    def _filters_edited(self, tile) -> None:
        tile.update()
        self.build_filter_bar()
        self.changed.emit()

    def send_tiles(self, target: str | None) -> None:
        """Envoie les tuiles choisies vers un autre onglet (None : les retire de tout onglet)."""
        self.move_elements([t.cid for t in self.selected_tiles()], target)

    def move_elements(self, moving: list[str], target: str | None) -> None:
        if not moving or self.content is None:
            return
        moving = list(moving)
        if "map" in moving:
            moving.append("legend")                     # la légende accompagne la carte
        for page in self.content.dashboard.pages:
            page.components = [c for c in page.components if c not in moving]
        if target is not None:
            self.page(target).components.extend(c for c in moving if c in self._component_ids())
        self._structure_changed()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - nom imposé par Qt
        kind = event.type()
        if kind not in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop) \
                or not event.mimeData().hasFormat(FIELD_MIME):
            return super().eventFilter(watched, event)
        if self.content is None or self.page_id is None or not self.editing:
            event.ignore()
            return True
        event.acceptProposedAction()
        if kind == QEvent.Type.Drop:
            at = event.position().toPoint() if hasattr(event, "position") else event.pos()   # Qt 6 / Qt 5
            point = self.view.mapToScene(at)
            column = min(COLUMNS - 1, max(0, int(point.x() // (CELL + GAP))))
            name = bytes(event.mimeData().data(FIELD_MIME)).decode("utf-8")
            where = self.view.viewport().mapToGlobal(at)
            # le menu s'ouvre une fois le glissement terminé
            QTimer.singleShot(0, lambda: self.field_dropped.emit(
                name, column, max(0, int(point.y() // (ROW + GAP))), where))
        return True

    def place_at(self, cid: str, column: int, row: int) -> None:
        """Pose une tuile à l'endroit désigné ; si la place est prise, à la première rangée libre dessous."""
        frames = self.frames.get(self.page_id, {})
        if cid not in frames or cid not in self.tiles:
            return
        before = frames[cid]
        x = min(column, COLUMNS - before.w)
        others = [f for c, f in frames.items()
                  if c != cid and c in self.tiles and self.tiles[c].kind != "group"]

        def taken(y: int) -> bool:
            return any(f.x < x + before.w and x < f.x + f.w and f.y < y + before.h and y < f.y + f.h
                       for f in others)

        y = row
        while taken(y):
            y += 1
        after = replace(before, x=x, y=y)
        if after == before:
            return
        # la pose fait partie de l'ajout : pas d'étape « Déplacer » à annuler à part
        steps = self.undo_stack.count()
        last = self.undo_stack.command(steps - 1) if steps else None
        if isinstance(last, DecorCommand) and last.component.id == cid:
            last.frame = after                       # « Rétablir » la reposera là
        self.set_frame(self.page_id, cid, after)

    def place_here(self, cid: str) -> None:
        page = self.page()
        if page is None:
            return
        page.components.append(cid)
        if cid == "map" and "legend" in self._component_ids():
            for other in self.content.dashboard.pages:
                if "legend" in other.components:
                    other.components.remove("legend")
            page.components.append("legend")
        self._structure_changed()

    def datasets(self) -> list[tuple[str | None, str]]:
        """Couche principale puis tables complémentaires lues : (identifiant, nom)."""
        sources = self.content.dashboard.sources if self.content else []
        return [(None if k == 0 else s.id, s.layer_name) for k, s in enumerate(sources)
                if k == 0 or s.id in self.content.tables]

    def _component_ids(self) -> set[str]:
        return {c.id for c in self.content.dashboard.components}

    def component(self, cid: str):
        return next(c for c in self.content.dashboard.components if c.id == cid)

    def show_page(self, page_id: str | None) -> None:
        if page_id != self.page_id:           # la sélection ne suit pas d'un onglet à l'autre
            self.selected = None
            self._chart_cache = {}
        self.page_id = page_id
        index = self.page_box.findData(page_id)
        if index >= 0 and index != self.page_box.currentIndex():
            self.page_box.blockSignals(True)
            self.page_box.setCurrentIndex(index)
            self.page_box.blockSignals(False)
        self.tiles = {}                       # d'abord : vider la scène émet selectionChanged
        self.scene.blockSignals(True)
        self.scene.clear()
        self.scene.blockSignals(False)
        frames = self.frames.get(page_id, {}) if page_id else {}
        types = {c.id: c.type for c in self.content.dashboard.components} if self.content else {}
        for cid, frame in frames.items():
            tile = Tile(self, cid, types[cid], frame)
            tile.set_editing(self.editing)
            self.scene.addItem(tile)
            self.tiles[cid] = tile
        self._resize_page()
        self.show_status()
        if hasattr(self, "lock_button"):
            self.update_align_actions()
        self.page_changed.emit()

    def _resize_page(self) -> None:
        rows = page_rows(self.frames.get(self.page_id, {})) + 4
        self.scene.setSceneRect(QRectF(-GAP, -GAP, PAGE_WIDTH + 2 * GAP, rows * (ROW + GAP) + GAP))

    def fit(self) -> None:
        """La page sur toute la largeur ; une page plus haute que la fenêtre se fait défiler."""
        width = self.view.viewport().width()
        if width <= 40:
            return
        scale = min(2.5, (width - 4) / (PAGE_WIDTH + 2 * GAP))
        self.view.resetTransform()
        self.view.scale(scale, scale)
        self.view.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        if self.anchor in self.tiles and self.tiles[self.anchor].isSelected():
            self.reveal(self.anchor)                  # l'échelle a changé : la tuile réglée reste en vue

    def reveal(self, cid: str) -> None:
        """Fait voir une tuile : depuis le haut de la page si elle y tient, sinon depuis son début."""
        area, bar = self.tiles[cid].sceneBoundingRect(), self.view.verticalScrollBar()
        height = self.view.viewport().height()
        if (area.bottom() - self.scene.sceneRect().top()) * self.view.transform().m11() <= height:
            bar.setValue(bar.minimum())
            return
        seen = height / self.view.transform().m11()
        area.setHeight(min(area.height(), max(1.0, seen - 40)))
        self.view.ensureVisible(area, 0, 20)

    def show_status(self) -> None:
        frames = self.frames.get(self.page_id, {})
        clash = overlaps(frames, {c for c, t in self.tiles.items() if t.kind == "group"})
        mode = (tr("Édition : glissez une tuile pour la déplacer, son coin pour la redimensionner ; "
                   "flèches du clavier (Maj + flèches : taille). Ctrl + clic ou un cadre tracé à la "
                   "souris pour en choisir plusieurs (Ctrl+A : toutes), puis « Aligner ».") \
                if self.editing else \
                tr("Consultation : faites glisser la carte, Ctrl + molette pour zoomer, double-clic "
                   "pour recentrer, clic sur une entité pour la sélectionner."))
        if clash:
            mode += tr(" ⚠ Tuiles superposées : ") + ", ".join(f"{a} / {b}" for a, b in clash) + "."
        if self.visible is not None and not self.editing:
            mode += tr(" Filtres : {0} entité(s) sur {1}.").format(
                        sum(self.visible),
                        len(self.visible))
        if self.selected is not None and not self.editing:
            mode += tr(" Entité {0} sélectionnée (clic hors des entités pour revenir à tout).").format(
                        self.selected + 1)
        self.status.setText(mode)

    # ---- modifications
    def push(self, cid: str, before: Frame, after: Frame) -> None:
        self.undo_stack.push(FrameCommand(self, self.page_id, cid, before, after))

    def set_frame(self, page: str, cid: str, frame: Frame) -> None:
        self.frames.setdefault(page, {})[cid] = frame
        if page == self.page_id and cid in self.tiles:
            self.tiles[cid].place(frame)
            self._resize_page()
        elif page != self.page_id:
            self.page_box.setCurrentIndex(max(0, self.page_box.findData(page)))
        self.show_status()
        self.changed.emit()

    def reset_page(self) -> None:
        if self.content is None or self.page_id is None:
            return
        page = next(p for p in self.content.dashboard.pages if p.id == self.page_id)
        defaults = frames_of(self.content.dashboard, replace(page, frames={}))
        self.undo_stack.beginMacro(tr("Disposition par défaut"))
        for cid, frame in defaults.items():
            before = self.frames[self.page_id].get(cid)
            if before is not None and before.locked:      # une tuile verrouillée reste où elle est
                continue
            if before != frame:
                self.push(cid, before or frame, frame)
        self.undo_stack.endMacro()

    def set_editing(self, consulting: bool) -> None:
        """Bascule sans reconstruire les tuiles : seuls leurs drapeaux et le fond changent."""
        self.editing = not consulting
        self.mode_button.setText(tr("Mode édition") if consulting else tr("Mode consultation"))
        self.view.setDragMode(QGraphicsView.DragMode.NoDrag if consulting
                              else QGraphicsView.DragMode.RubberBandDrag)
        if self.editing:
            self.selected = None
            self.clear_filters()
        self.filter_bar.setVisible(consulting and bool(self.filters))
        self.align_button.setVisible(not consulting)
        self.lock_button.setVisible(not consulting)
        self.update_align_actions()
        for tile in self.tiles.values():
            tile.set_editing(self.editing)
        self.scene.update()
        self.show_status()

    # ---- plusieurs tuiles
    def selected_tiles(self) -> list[Tile]:
        return [tile for tile in self.tiles.values() if tile.isSelected()]

    def select_all_tiles(self) -> None:
        if self.editing:
            for tile in self.tiles.values():
                tile.setSelected(True)

    def push_many(self, changes: dict, text: str = tr("Déplacer")) -> None:
        """Une seule étape d'annulation pour toutes les tuiles modifiées ensemble."""
        if not changes:
            return
        if len(changes) == 1:
            cid, (before, after) = next(iter(changes.items()))
            self.push(cid, before, after)
            return
        self.undo_stack.beginMacro(tr("{0} {1} tuiles").format(text, len(changes)))
        for cid, (before, after) in changes.items():
            self.push(cid, before, after)
        self.undo_stack.endMacro()

    def align_selected(self, how: str) -> None:
        tiles = [t for t in self.selected_tiles() if not t.frame.locked]
        frames = {t.cid: t.frame for t in tiles}
        anchor = self.anchor if self.anchor in frames else None
        result = align(frames, how, anchor, {t.cid: t.kind for t in tiles})
        self.push_many({c: (frames[c], f) for c, f in result.items() if f != frames[c]}, ALIGNMENTS[how])

    def update_align_actions(self) -> None:
        tiles = self.selected_tiles() if self.editing else []
        free = [t for t in tiles if not t.frame.locked]
        self.align_button.setEnabled(len(free) >= 2)
        for how, action in self.align_actions.items():
            action.setEnabled(len(free) >= (3 if how.startswith("spread") else 2))
        self.lock_button.setEnabled(bool(tiles))
        self.lock_button.setText(tr("Déverrouiller") if tiles and all(t.frame.locked for t in tiles)
                                 else tr("Verrouiller"))
        self.show_props()

    # ---- verrou
    def toggle_lock(self) -> None:
        tiles = self.selected_tiles()
        lock = not all(t.frame.locked for t in tiles)
        self.push_many({t.cid: (t.frame, replace(t.frame, locked=lock)) for t in tiles
                        if t.frame.locked != lock}, tr("Verrouiller") if lock else tr("Déverrouiller"))
        self.update_align_actions()
        for tile in tiles:
            tile.update()

    # ---- tuiles de présentation (titre, texte, image ou logo)
    def option(self, cid: str, key: str):
        return self.component(cid).options.get(key) if self.content else None

    def picture(self, file: str) -> QImage | None:
        if file not in self._pictures:
            self._pictures[file] = QImage(file) if file else QImage()
        return self._pictures[file]

    def decor(self) -> list[dict]:
        """Tuiles de présentation et leur page, pour l'éditeur et l'enregistrement."""
        if self.content is None:
            return []
        pages = {cid: p.id for p in self.content.dashboard.pages for cid in p.components}
        return [{"id": c.id, "type": c.type, "options": dict(c.options), "page": pages.get(c.id)}
                for c in self.content.dashboard.components
                if c.type in DECOR_TYPES and c.id not in ("filter", "table", MAIN_MAP)]

    def add_decor(self, kind: str, options: dict | None = None, top: bool = True) -> str | None:
        """`top` : un filtre se pose en haut de l'onglet ; faux quand l'appelant choisit sa place."""
        if self.content is None or self.page_id is None:
            return None
        options = dict(options or {})
        if kind == "map":
            options = self.default_map(options)
            if options is None:
                return None
        if kind == "image" and not options.get("file"):     # seul choix sans valeur par défaut possible
            patterns = " ".join(f"*{e}" for e in IMAGE_TYPES)
            filter_ = tr("Images (") + patterns + ")"
            file, _ = QFileDialog.getOpenFileName(self, tr("Image ou logo"), "", filter_)
            if not file:
                return None
            options["file"] = file
        if not options.get("dataset"):
            options.pop("dataset", None)
        if kind in ("filter", "table") and not options.get("fields"):
            fields = self.default_fields(kind, options.get("dataset"))
            if not fields:
                self.status.setText(tr("Aucun champ utilisable pour cet élément."))
                return None
            options["fields"] = fields
        if kind == "group":
            options.setdefault("title", tr("Groupe"))
        if kind == "image":
            options.setdefault("alt", "")
        elif kind in ("filter", "table", "group", "map"):
            pass
        else:
            options.setdefault("text", tr("Titre") if options.get("style") == "title" else tr("Votre texte"))
            options.setdefault("align", "left")
        dashboard = self.content.dashboard
        used = {c.id for c in dashboard.components}
        cid = next(f"{kind}-{n}" for n in range(1, 1000) if f"{kind}-{n}" not in used)
        sizes = {"title": (12, 1), "text": (6, 3)}
        w, h = {"filter": (4, 1), "table": (6, 8), "group": (6, 6), "map": (6, 10)}.get(kind) or \
            sizes.get(options.get("style"), (3, 3))
        frame, moved = Frame(0, page_rows(self.frames[self.page_id]), w, h), {}
        if kind == "filter" and top:                         # un filtre se pose en haut, où on le voit
            frame, moved = top_slot(self.frames[self.page_id], w, h)
        command = DecorCommand(self, self.page_id, Component(cid, kind, options), frame, True)
        if moved:                                            # une seule étape d'annulation
            self.undo_stack.beginMacro(command.text())
            for other, after in moved.items():
                self.push(other, self.frames[self.page_id][other], after)
            self.undo_stack.push(command)
            self.undo_stack.endMacro()
        else:
            self.undo_stack.push(command)
        return cid

    def suggestions(self, dataset: str | None) -> dict[str, list[str]]:
        """Champs qui ont un sens (jamais un identifiant) : nombres, catégories, nom des entités."""
        given = self.content.suggestions.get(dataset) if self.content else None
        if given:
            return given
        columns = [n for n in self.columns_of(dataset) if n.lower() not in ("fid", "id", "gid", "ogc_fid")]
        numbers = [n for n in columns if not is_category(self.columns_of(dataset)[n])]
        others = [n for n in columns if n not in numbers]
        return {"numbers": numbers, "categories": others, "names": others}

    def default_fields(self, kind: str, dataset: str | None) -> list[str]:
        found = self.suggestions(dataset)
        if kind == "filter":
            return (found["categories"] or found["names"] or found["numbers"])[:1]
        picked = [*found["names"][:1], *found["numbers"][:5], *found["categories"][:1]]
        return list(dict.fromkeys(picked))[:12]

    def default_map(self, options: dict) -> dict | None:
        """Carte à comparer : une variable numérique pas encore cartographiée, réglable ensuite."""
        content = self.content
        if content.dashboard.map is None:
            self.status.setText(tr("Choisissez d'abord une carte principale."))
            return None
        if sum(c.type == "map" for c in content.dashboard.components) > MAX_EXTRA_MAPS:
            self.status.setText(tr("Au plus {0} cartes à comparer.").format(MAX_EXTRA_MAPS))
            return None
        if not options.get("field"):
            found = self.suggestions(None)
            spec = content.dashboard.map
            shown = {spec.field, spec.color} | {c.options.get("field") for c in content.dashboard.components
                                                if c.type == "map"}
            shown |= {i.numerator for i in content.dashboard.indicators if i.id == spec.indicator}
            candidates = [n for n in found["numbers"] if n not in shown] or found["numbers"] \
                or found["categories"]
            if not candidates:
                self.status.setText(tr("Aucune variable à comparer."))
                return None
            options["field"] = candidates[0]
        if not options.get("denominator"):
            options.pop("denominator", None)
        options.setdefault("shared", comparable(content.dashboard, options, content.names()))
        options.setdefault("title", content.names().get(options["field"], options["field"]))
        return options

    def refresh_maps(self) -> None:
        """Recalcule toutes les cartes : l'échelle commune dépend de chacune."""
        content = self.content
        if content is None or content.remap is None:
            return
        try:
            content.map_block, content.extra_blocks = content.remap(content.dashboard)
        except (ValueError, KeyError) as error:
            self.status.setText(tr("Carte non dessinée : {0}").format(error))
        for tile in self.tiles.values():
            if tile.kind == "map":
                tile._image = None
                tile.update()

    def remove_decor(self) -> None:
        tile = self.decor_tile()
        if tile is None:
            return
        self.undo_stack.push(DecorCommand(self, self.page_id, self.component(tile.cid), tile.frame, False))

    def insert_decor(self, page_id: str, component: Component, frame: Frame) -> None:
        dashboard = self.content.dashboard
        dashboard.components.append(component)
        next(p for p in dashboard.pages if p.id == page_id).components.append(component.id)
        self.frames[page_id][component.id] = frame
        self.show_page(page_id)
        self.scene.clearSelection()
        self.tiles[component.id].setSelected(True)
        if component.type == "map":
            self.refresh_maps()
        if component.type == "filter":
            self.build_filter_bar()
        self.changed.emit()

    def drop_decor(self, page_id: str, component: Component, _frame: Frame) -> None:
        dashboard = self.content.dashboard
        dashboard.components = [c for c in dashboard.components if c.id != component.id]
        for page in dashboard.pages:
            if component.id in page.components:
                page.components.remove(component.id)
        for frames in self.frames.values():
            frames.pop(component.id, None)
        self.show_page(page_id)
        if component.type == "map":
            self.refresh_maps()
        if component.type == "filter":
            self.build_filter_bar()
        self.changed.emit()

    def decor_tile(self) -> Tile | None:
        tiles = self.selected_tiles() if self.editing else []
        tile = tiles[0] if len(tiles) == 1 else None
        return tile if tile is not None and tile.kind in DECOR_TYPES and \
            tile.cid not in ("filter", "table", MAIN_MAP) else None

    def show_props(self) -> None:
        tile = self.decor_tile()
        self.props.setEnabled(tile is not None)
        visible = set()
        if tile is not None:
            visible = {"text": {"style", "align", "text"}, "image": {"file", "alt"}, "group": {"alt"},
                       "map": {"alt", "map", "denominator", "shared", "palette"},
                       "filter": {"fields", "targets"}, "table": {"fields"}}.get(tile.kind, set())
            if tile.kind in ("filter", "table") and len(self.datasets()) > 1:
                visible.add("dataset")
        for key, holder in self.prop_rows.items():
            holder.setVisible(key in visible)
        if tile is None:
            return
        options = self.component(tile.cid).options
        widgets = (self.prop_style, self.prop_align, self.prop_text, self.prop_alt, self.prop_shared,
                   self.prop_palette, self.prop_field, self.prop_denominator, self.prop_dataset)
        for widget in widgets:
            widget.blockSignals(True)
        self.prop_alt_label.setText(tr("Titre du groupe") if tile.kind == "group" else
                                    tr("Titre de la carte") if tile.kind == "map" else
                                    tr("Description de l'image (lue par les lecteurs d'écran)"))
        if tile.kind == "text":
            self.prop_style.setCurrentIndex(max(0, self.prop_style.findData(options.get("style", "text"))))
            self.prop_align.setCurrentIndex(max(0, self.prop_align.findData(options.get("align", "left"))))
            if self.prop_text.toPlainText() != options.get("text", ""):
                self.prop_text.setPlainText(options.get("text", ""))
        elif tile.kind == "image":
            self.prop_file.setText(Path(options.get("file", "")).name)
            self.prop_file.setToolTip(options.get("file", ""))
        if tile.kind in ("group", "map", "image"):
            text = options.get("alt" if tile.kind == "image" else "title", "")
            if self.prop_alt.text() != text:
                self.prop_alt.setText(text)
        if tile.kind == "map":
            self.prop_shared.setChecked(options.get("shared", True))
            self.prop_palette.setCurrentIndex(max(0, self.prop_palette.findData(options.get("palette", ""))))
            # à échelle commune, les couleurs sont celles de la carte principale
            self.prop_palette.setEnabled(not options.get("shared", True))
            found, names = self.suggestions(None), self.content.names()
            for box, key, empty, pool in (
                    (self.prop_field, "field", False, [*found["numbers"], *found["categories"]]),
                    (self.prop_denominator, "denominator", True, found["numbers"])):
                box.clear()
                if empty:
                    box.addItem(tr("(aucun)"), "")
                current = options.get(key, "")
                for name in dict.fromkeys([*pool, *([current] if current else [])]):
                    box.addItem(names.get(name, name), name)
                box.setCurrentIndex(max(0, box.findData(current)))
        if tile.kind in ("filter", "table"):
            self.prop_dataset.clear()
            for key, name in self.datasets():
                self.prop_dataset.addItem(name, key or "")
            current = self.prop_dataset.findData(options.get("dataset") or "")
            self.prop_dataset.setCurrentIndex(max(0, current))
            names = self.content.names(options.get("dataset"))
            fields = options.get("fields") or ([options["field"]] if options.get("field") else [])
            columns = list(self.columns_of(options.get("dataset")))
            ordered = [*[f for f in fields if f in columns], *[c for c in columns if c not in fields]]
            self._fill_checks(self.prop_fields, [(c, names.get(c, c)) for c in ordered], fields)
        if tile.kind == "filter":
            self._fill_checks(self.prop_targets, self.target_choices(), options.get("targets", []))
        for widget in widgets:
            widget.blockSignals(False)

    def _props_edited(self, *_args) -> None:
        tile = self.decor_tile()
        if tile is None:
            return
        options = self.component(tile.cid).options
        if tile.kind == "text":
            options.update(style=self.prop_style.currentData(), align=self.prop_align.currentData(),
                           text=self.prop_text.toPlainText()[:MAX_TEXT])
        elif tile.kind == "group":
            options["title"] = self.prop_alt.text()[:120]
        elif tile.kind == "map":
            options["title"] = self.prop_alt.text()[:120]
            if options.get("shared", True) != self.prop_shared.isChecked():
                options["shared"] = self.prop_shared.isChecked()
                self.prop_palette.setEnabled(not options["shared"])
                self.refresh_maps()
            if options.get("palette", "") != self.prop_palette.currentData():
                if self.prop_palette.currentData():
                    options["palette"] = self.prop_palette.currentData()
                else:
                    options.pop("palette")
                self.refresh_maps()
        elif tile.kind == "image":
            options["alt"] = self.prop_alt.text()[:MAX_ALT]
        tile.update()
        self.changed.emit()

    def _map_edited(self, *_args) -> None:
        tile = self.decor_tile()
        if tile is None or tile.kind != "map":
            return
        options = self.component(tile.cid).options
        previous = self.content.names().get(options.get("field"), options.get("field"))
        options["field"] = self.prop_field.currentData()
        if options.get("title") in (previous, ""):          # le titre automatique suit la variable
            options["title"] = self.content.names().get(options["field"], options["field"])
        if self.prop_denominator.currentData():
            options["denominator"] = self.prop_denominator.currentData()
        else:
            options.pop("denominator", None)
        # échelle commune quand la nouvelle variable est comparable ; la case reste à la main ensuite
        options["shared"] = comparable(self.content.dashboard, options, self.content.names())
        self.prop_palette.setEnabled(not options["shared"])
        self.refresh_maps()
        self.show_props()
        self.changed.emit()

    def _dataset_edited(self, *_args) -> None:
        tile = self.decor_tile()
        if tile is None or tile.kind not in ("filter", "table"):
            return
        options = self.component(tile.cid).options
        dataset = self.prop_dataset.currentData() or None
        fields = self.default_fields(tile.kind, dataset)
        if not fields:
            return
        options.pop("field", None)
        options.pop("targets", None)
        options.pop("dataset", None)
        if dataset:
            options["dataset"] = dataset
        options["fields"] = fields
        self._filters_edited(tile)
        self.show_props()

    def change_image(self, file: str | None = None) -> None:
        tile = self.decor_tile()
        if tile is None or tile.kind != "image":
            return
        if file is None:
            patterns = " ".join(f"*{e}" for e in IMAGE_TYPES)
            filter_ = tr("Images (") + patterns + ")"
            file, _ = QFileDialog.getOpenFileName(self, tr("Image ou logo"), "", filter_)
            if not file:
                return
        self.component(tile.cid).options["file"] = file
        self.show_props()
        tile.update()
        self.changed.emit()

    # ---- consultation : filtres (mêmes règles que la page exportée)
    def build_filter_bar(self) -> None:
        while self.filter_row.count():
            widget = self.filter_row.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self.filter_widgets = {}
        self.visible = None
        self.filter_version += 1
        content = self.content
        component = next((c for c in content.dashboard.components if c.id == "filter"), None) \
            if content else None
        names = (component.options.get("fields") or [component.options.get("field")]) if component else []
        self.filters = build_filters([n for n in names if n], content.columns) if content else []
        self.filter_owners = [None] * len(self.filters)
        page = self.page() if content else None
        for tile in (c for c in content.dashboard.components if c.type == "filter" and c.id != "filter"
                     and page is not None and c.id in page.components) if content else ():
            fields = tile.options.get("fields") or [tile.options.get("field")]
            dataset = tile.options.get("dataset")
            built = build_filters([n for n in fields if n], self.columns_of(dataset))
            self.filters += built
            owner = (tile.id, page.id, tile.options.get("targets") or [], dataset)
            self.filter_owners += [owner] * len(built)
        self.filter_row.addWidget(QLabel(tr("Filtres :")))
        for f, owner in zip_strict(self.filters, self.filter_owners):
            button = QToolButton()
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(button)
            action = QWidgetAction(menu)
            if f.kind == "list":
                widget = QListWidget()
                widget.setMinimumWidth(220)
                for key in f.keys:
                    item = QListWidgetItem(label_of(key))
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked)
                    widget.addItem(item)
                widget.itemChanged.connect(lambda _item, f=f, w=widget: self._list_changed(f, w))
            elif f.kind == "dates":                       # filtre temporel : du … au …
                widget = QWidget()
                row = QHBoxLayout(widget)
                start, end = QDateEdit(), QDateEdit()
                first, last = QDate.fromString(f.first, "yyyy-MM-dd"), QDate.fromString(f.last, "yyyy-MM-dd")
                for box, value in ((start, first), (end, last)):
                    box.setCalendarPopup(True)
                    box.setDisplayFormat("dd/MM/yyyy")
                    box.setDateRange(first, last)
                    box.setDate(value)
                    box.dateChanged.connect(lambda _d, f=f, a=start, b=end: self._dates_changed(f, a, b))
                row.addWidget(QLabel(tr("du")))
                row.addWidget(start)
                row.addWidget(QLabel("au"))
                row.addWidget(end)
            else:
                widget = QWidget()
                row = QHBoxLayout(widget)
                low, high = QDoubleSpinBox(), QDoubleSpinBox()
                for box, value in ((low, f.minimum), (high, f.maximum)):
                    box.setDecimals(0 if f.integer else 2)
                    box.setRange(f.minimum, f.maximum)
                    box.setValue(value)
                    box.valueChanged.connect(lambda _v, f=f, a=low, b=high: self._range_changed(f, a, b))
                row.addWidget(QLabel(tr("de")))
                row.addWidget(low)
                row.addWidget(QLabel("à"))
                row.addWidget(high)
            action.setDefaultWidget(widget)
            menu.addAction(action)
            button.setMenu(menu)
            self.filter_row.addWidget(button)
            self.filter_widgets[f.name if owner is None else f"{owner[0]}:{f.name}"] = (f, button, widget)
        self.clear_button = QPushButton(tr("Effacer les filtres"))
        self.clear_button.clicked.connect(self.clear_filters)
        self.filter_row.addWidget(self.clear_button)
        self.filter_row.addStretch(1)
        self.filter_bar.setVisible(not self.editing and bool(self.filters))
        self.refresh_filter_ui()

    def _list_changed(self, f: Filter, widget: QListWidget) -> None:
        f.chosen = {widget.item(k).data(Qt.ItemDataRole.UserRole) for k in range(widget.count())
                    if widget.item(k).checkState() == Qt.CheckState.Checked}
        self.apply_filters()

    def _dates_changed(self, f: Filter, start, end) -> None:
        a, b = start.date().toString("yyyy-MM-dd"), end.date().toString("yyyy-MM-dd")
        f.start, f.end = min(a, b), max(a, b)
        self.apply_filters()

    def _range_changed(self, f: Filter, low, high) -> None:
        f.low, f.high = min(low.value(), high.value()), max(low.value(), high.value())
        self.apply_filters()

    def choose(self, name: str, keys) -> None:
        """Coche les valeurs `keys` d'un filtre en liste (comme un clic dans la liste)."""
        _f, _button, widget = self.filter_widgets[name]
        widget.blockSignals(True)
        for k in range(widget.count()):
            item = widget.item(k)
            checked = item.data(Qt.ItemDataRole.UserRole) in set(keys)
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        widget.blockSignals(False)
        self._list_changed(_f, widget)

    def set_range(self, name: str, low: float, high: float) -> None:
        _f, _button, widget = self.filter_widgets[name]
        boxes = widget.findChildren(QDoubleSpinBox)
        for box, value in zip(boxes, (low, high)):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        self._range_changed(_f, boxes[0], boxes[1])

    def apply_filters(self) -> None:
        """Retient les lignes de tous les filtres ; la sélection d'entité est levée, comme dans la page."""
        self.selected = None
        active = any(f.active for f in self.filters)
        self.visible = self.visible_for("map") if active and self.content else None
        self.filter_version += 1
        self._chart_cache = {}
        self.refresh_filter_ui()
        for tile in self.tiles.values():
            tile.update()
        self.show_status()

    def clear_filters(self) -> None:
        for f, _button, widget in self.filter_widgets.values():
            f.reset()
            widget.blockSignals(True)
            if f.kind == "list":
                for k in range(widget.count()):
                    widget.item(k).setCheckState(Qt.CheckState.Unchecked)
            elif f.kind == "dates":
                for box, value in zip(widget.findChildren(QDateEdit), (f.first, f.last)):
                    box.blockSignals(True)
                    box.setDate(QDate.fromString(value, "yyyy-MM-dd"))
                    box.blockSignals(False)
            else:
                boxes = widget.findChildren(QDoubleSpinBox)
                for box, value in zip(boxes, (f.minimum, f.maximum)):
                    box.blockSignals(True)
                    box.setValue(value)
                    box.blockSignals(False)
            widget.blockSignals(False)
        if self.visible is not None or self.selected is not None:
            self.apply_filters()
        else:
            self.refresh_filter_ui()

    def refresh_filter_ui(self) -> None:
        count = self.content.count if self.content else 0
        for f, button, widget in self.filter_widgets.values():
            font = button.font()
            font.setBold(f.active)
            button.setFont(font)
            if f.kind == "dates":
                day = "{2}/{1}/{0}".format
                text = f"{day(*f.start.split('-'))} – {day(*f.end.split('-'))}"
                button.setText(f.name + (f"{colon()}{text}" if f.active else ""))
                continue
            if f.kind == "range":
                text = f"{format_number(f.low)} – {format_number(f.high)}"
                button.setText(f.name + (f"{colon()}{text}" if f.active else ""))
                continue
            button.setText(f.name + (f" ({len(f.chosen)})" if f.chosen else ""))
            owner = self.filter_owners[next(k for k, g in enumerate(self.filters) if g is f)]
            dataset = owner[3] if owner else None
            same = [g for g, o in zip_strict(self.filters, self.filter_owners)   # même portée
                    if (o[3] if o else None) == dataset
                    and (o is None or (owner is not None and o[1] == owner[1]))]
            numbers = counts(f, same, len(f.column) if dataset else count)
            widget.blockSignals(True)
            for k in range(widget.count()):
                item = widget.item(k)
                key = item.data(Qt.ItemDataRole.UserRole)
                item.setText(f"{label_of(key)}  ({numbers.get(key, 0)})")
            widget.blockSignals(False)
        if hasattr(self, "clear_button"):
            self.clear_button.setEnabled(any(f.active for f in self.filters))

    # ---- consultation : sélection et calculs (mêmes règles que l'export)
    def select_at(self, tile: Tile, pos: QPointF) -> None:
        content = self.content
        transform = tile.map_transform(tile.body())
        if content is None or content.shapes is None or transform is None:
            return
        scale, dx, dy = transform
        world = QPointF((pos.x() - dx) / scale, -(pos.y() - dy) / scale)
        found = None
        shown = self.visible_for(tile.cid)
        for i, shape in enumerate(content.shapes):
            if shape is None or (shown is not None and not shown[i]):
                continue
            if isinstance(shape, QPointF):
                if (abs(shape.x() - world.x()) + abs(shape.y() - world.y())) * scale < 8:
                    found = i
            elif shape.contains(world):
                found = i
        self.selected = found
        self._chart_cache = {}
        for item in self.tiles.values():
            item.update()
        self.show_status()

    def applies(self, owner, cid: str | None) -> bool:
        """Un filtre d'en-tête vise tout ; un filtre d'onglet, son onglet ou les éléments qu'il cite."""
        if owner is None:
            return True
        _fid, page_id, targets, _dataset = owner
        if targets:
            return cid in targets
        page = self.page(page_id)
        return page is not None and cid in page.components

    def visible_for(self, cid: str | None) -> list[bool] | None:
        if not self.content:
            return None
        pairs = [(f, o) for f, o in zip_strict(self.filters, self.filter_owners)
                 if self.applies(o, cid)]
        main = [f for f, o in pairs if o is None or not o[3]]
        joined = [(f, o[3]) for f, o in pairs if o is not None and o[3] and f.active]
        if not any(f.active for f in main) and not joined:
            return None
        visible = visible_rows(main, self.content.count)
        for f, dataset in joined:                 # table complémentaire : par la jointure
            source = next((s for s in self.content.dashboard.sources if s.id == dataset), None)
            table = self.columns_of(dataset)
            if source is None or not source.join_field or source.join_field not in table:
                continue
            keys = {key_of(v) for r, v in enumerate(table[source.join_field])
                    if v is not None and f.passes(r)}
            to = self.content.columns.get(source.join_to, [])
            visible = [on and i < len(to) and to[i] is not None and key_of(to[i]) in keys
                       for i, on in enumerate(visible)]
        return visible

    def rows(self) -> list[int]:
        if self.selected is not None:
            return [self.selected]
        if not self.content:
            return []
        visible = self.visible_for(self.scope) if self.scope else self.visible
        if visible is None:
            return list(range(self.content.count))
        return [i for i, on in enumerate(visible) if on]

    def columns_of(self, dataset: str | None) -> dict:
        main = self.content.dashboard.sources[0].id if self.content.dashboard.sources else None
        if not dataset or dataset == main:
            return self.content.columns
        return self.content.tables.get(dataset, {})

    def rows_of(self, dataset: str | None) -> list[int]:
        c = self.content
        rows = rows_for(c.dashboard, dataset, self.rows(), c.count, c.columns, self.columns_of(dataset),
                        selected=self.selected is not None)
        own = [f for f, o in zip_strict(self.filters, self.filter_owners)
               if o is not None and o[3] == dataset and dataset and f.active and self.applies(o, self.scope)]
        return [r for r in rows if all(f.passes(r) for f in own)] if own else rows

    def indicator_value(self, indicator, rows: list[int] | None = None):
        columns = self.columns_of(indicator.dataset)
        if not columns:
            return None
        size = len(next(iter(columns.values())))
        keep = set(self.rows_of(indicator.dataset) if rows is None else rows)
        return compute(indicator, columns, [i in keep for i in range(size)]).value

    def indicator_evolution(self, indicator) -> str:
        """« ▲ +4,7 % depuis 2014 » pour les lignes montrées ; vide quand la carte ne compare rien."""
        columns = self.columns_of(indicator.dataset)
        if not columns or not indicator.previous:
            return ""
        keep = set(self.rows_of(indicator.dataset))
        mask = [i in keep for i in range(len(next(iter(columns.values()))))]
        return evolution_line(self.content.dashboard, indicator, columns, mask,
                              lambda v: format_number(v, None, 1))

    def chart_data(self, options: dict):
        key = (id(options), self.selected, self.filter_version, self.scope)
        if key not in self._chart_cache:
            dataset = options.get("dataset")
            indicators = {i.id: i for i in self.content.dashboard.indicators}
            indicator = indicators.get(options.get("indicator"))
            value = (lambda members: self.indicator_value(indicator, list(members))) if indicator else None
            self._chart_cache[key] = compute_chart(options, self.columns_of(dataset), self.rows_of(dataset),
                                                   value)
        return self._chart_cache[key]

