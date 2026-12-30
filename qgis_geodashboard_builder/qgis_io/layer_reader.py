"""Lecture d'une couche vecteur QGIS, sans jamais la modifier.

Deux chemins : `read_columns` (immédiat, pour de petites couches ou les tests) et
`ReadColumnsTask` (arrière-plan, pour l'interface). La tâche prend une
`QgsVectorLayerFeatureSource` créée dans le fil principal ; aucun objet couche n'est
utilisé depuis le fil de travail.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from qgis.core import (
    NULL,
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeatureRequest,
    QgsFields,
    QgsGeometry,
    QgsTask,
    QgsVectorLayer,
    QgsVectorLayerFeatureSource,
)
from qgis.PyQt.QtCore import QDate, QDateTime, QTime

from ..core.i18n import tr
from ..core.issues import ERROR, WARNING, Issue
from ..core.model import Geometry
from ..core.rules import DEFAULT_RULES
from ..core.seq import zip_strict
from ..exporters.manifest import ExportCancelled

# Codes de QMetaType / QVariant, identiques en Qt 5 et Qt 6.
_INTEGERS = {2, 3, 4, 5, 32, 33, 34, 35, 36, 37}
_FLOATS = {6, 38}
_TEXT, _BOOL, _DATE, _TIME, _DATETIME = 10, 1, 14, 15, 16
_PROGRESS_STEP = 2000
FID_COLUMN = "gdb_fid"        # identifiant technique des dossiers de travail : jamais une donnée


def field_names(layer) -> list[str]:
    """Champs de données d'une couche, sans l'identifiant technique d'un dossier de travail."""
    return [f.name() for f in layer.fields() if f.name() != FID_COLUMN]


class LayerError(ValueError):
    pass


@dataclass(frozen=True)
class FieldInfo:
    name: str
    kind: str          # "int", "float", "text", "bool", "date", "datetime", "other"


@dataclass(frozen=True)
class LayerInfo:
    layer_id: str
    name: str
    valid: bool
    geometry: Geometry | None
    feature_count: int           # -1 si le fournisseur ne le sait pas
    crs_authid: str
    fields: tuple[FieldInfo, ...]

    def field(self, name: str) -> FieldInfo | None:
        return next((f for f in self.fields if f.name == name), None)


def _kind(field) -> str:
    code = field.type()
    code = getattr(code, "value", code)      # enum en Qt 6, entier en Qt 5
    if code in _INTEGERS:
        return "int"
    if code in _FLOATS:
        return "float"
    return {_TEXT: "text", _BOOL: "bool", _DATE: "date", _DATETIME: "datetime"}.get(code, "other")


def describe_layer(layer: object) -> LayerInfo:
    """Résumé d'une couche. Ne lit aucune entité."""
    if not isinstance(layer, QgsVectorLayer):
        raise LayerError(tr("couche vecteur attendue"))
    geometry = {
        Qgis.GeometryType.Point: Geometry.POINT,
        Qgis.GeometryType.Line: Geometry.LINE,
        Qgis.GeometryType.Polygon: Geometry.POLYGON,
    }.get(layer.geometryType()) if layer.isValid() else None
    return LayerInfo(
        layer_id=layer.id(), name=layer.name(), valid=layer.isValid(), geometry=geometry,
        feature_count=int(layer.featureCount()) if layer.isValid() else 0,
        crs_authid=layer.crs().authid() if layer.isValid() else "",
        fields=tuple(FieldInfo(f.name(), _kind(f)) for f in layer.fields() if f.name() != FID_COLUMN),
    )


def _spaced(number: int) -> str:
    return f"{number:,}".replace(",", " ")


def volume_message(count: int) -> str:
    return (tr("{0} entités : au-delà de {1}, le dashboard peut devenir lent à ouvrir et à filtrer "
               "(ouverture mesurée : environ 5 s à 50 000, 10 s à 150 000)").format(
                _spaced(count),
                _spaced(DEFAULT_RULES.max_entities)))


def check_layer(info: LayerInfo) -> list[Issue]:
    """Ce qui empêche, ou limite, l'usage de la couche dans le MVP."""
    where = info.name
    if not info.valid:
        return [Issue("invalid_layer", ERROR, tr("couche invalide ou source introuvable"), where)]
    issues = []
    if info.geometry is None:
        issues.append(Issue("no_geometry", WARNING, tr("couche sans géométrie : dashboard sans carte "
                                                       "(chiffres, graphiques, tableau)"), where))
    elif info.geometry is Geometry.LINE:
        issues.append(Issue("lines_unsupported", ERROR, tr("les couches de lignes sont hors du MVP"), where))
    if info.feature_count == 0:
        issues.append(Issue("empty_layer", ERROR, tr("couche sans entité"), where))
    elif info.feature_count < 0:
        issues.append(Issue("unknown_count", WARNING, tr("nombre d'entités inconnu de la source"), where))
    if 0 < info.feature_count < DEFAULT_RULES.min_entities and info.geometry is not None:
        issues.append(Issue("few_entities", WARNING, tr("{0} entité(s) seulement : une carte n'aura "
                                                        "rien à comparer, les cartes seront "
                                                        "déconseillées").format(info.feature_count), where))
    if info.feature_count > DEFAULT_RULES.max_entities:
        issues.append(Issue("large_layer", WARNING, volume_message(info.feature_count), where))
    if not info.crs_authid:
        issues.append(Issue("no_crs", WARNING, tr("système de coordonnées absent ou non identifié"), where))
    return issues


def to_python(value: object) -> object:
    """Valeur d'attribut QGIS -> valeur Python. NULL (QVariant en Qt 5, None en Qt 6) et texte vide ou
    fait d'espaces -> None : filtres, graphiques et export comptent ensemble ces valeurs absentes."""
    if value is None or value == NULL or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, QDateTime):
        return value.toPyDateTime() if value.isValid() else None
    if isinstance(value, QDate):
        return value.toPyDate() if value.isValid() else None
    if isinstance(value, QTime):
        return value.toPyTime() if value.isValid() else None
    return value


def _indexes(fields: QgsFields, names: Sequence[str]) -> list[int]:
    indexes = [fields.indexOf(name) for name in names]
    missing = [n for n, i in zip_strict(names, indexes) if i < 0]
    if missing:
        raise LayerError(tr("champ(s) inconnu(s) : {0}").format(', '.join(missing)))
    return indexes


def _collect(source: QgsVectorLayerFeatureSource, indexes: list[int], names: Sequence[str],
             is_canceled: Callable[[], bool] = lambda: False,
             progress: Callable[[int], None] | None = None,
             total: int = 0, geometries: list | None = None, fids: list | None = None,
             computed: Mapping[str, Mapping[int, object]] | None = None) -> dict[str, list] | None:
    """`names` : champs de la couche, dans l'ordre de `indexes`, et champs calculés (déjà évalués, par
    identifiant d'entité). `fids` reçoit les identifiants dans l'ordre de lecture."""
    computed = computed or {}
    real = [name for name in names if name not in computed]
    added = [name for name in names if name in computed]
    request = QgsFeatureRequest()
    if geometries is None:
        request.setFlags(Qgis.FeatureRequestFlag.NoGeometry)
    request.setSubsetOfAttributes(indexes)
    columns: dict[str, list] = {name: [] for name in names}
    for done, feature in enumerate(source.getFeatures(request), start=1):
        attributes = feature.attributes()
        if geometries is not None:
            geometries.append(feature.geometry() if feature.hasGeometry() else None)
        for name, index in zip_strict(real, indexes):
            columns[name].append(to_python(attributes[index]))
        for name in added:
            columns[name].append(computed[name].get(feature.id()))
        if fids is not None:
            fids.append(feature.id())
        if done % _PROGRESS_STEP == 0:
            if is_canceled():
                return None
            if progress and total > 0:
                progress(min(99, int(100 * done / total)))
    return columns


def field_aliases(layer: QgsVectorLayer | None) -> dict[str, str]:
    """Alias saisis dans QGIS, par nom de champ ; rien si la couche n'est plus là."""
    try:
        return {f.name(): f.alias() for f in layer.fields() if f.alias()} if layer is not None else {}
    except RuntimeError:
        return {}


def read_columns(layer: QgsVectorLayer, names: Sequence[str]) -> dict[str, list]:
    """Valeurs des champs demandés, une liste par champ, dans l'ordre de la couche."""
    if not layer.isValid():
        raise LayerError(tr("couche invalide"))
    names = list(names)
    columns = _collect(QgsVectorLayerFeatureSource(layer), _indexes(layer.fields(), names), names)
    assert columns is not None
    return columns


def read_features(layer: QgsVectorLayer, names: Sequence[str]) -> tuple[dict[str, list], list]:
    """Attributs et géométries lus dans le même passage, donc dans le même ordre."""
    source = feature_source(layer)
    return read_features_from(source, layer.fields(), names, int(layer.featureCount()))


def feature_source(layer: QgsVectorLayer) -> QgsVectorLayerFeatureSource:
    """À créer dans le fil principal ; la source se lit ensuite depuis un fil de travail."""
    if not layer.isValid():
        raise LayerError(tr("couche invalide"))
    return QgsVectorLayerFeatureSource(layer)


def read_features_from(source: QgsVectorLayerFeatureSource, fields: QgsFields, names: Sequence[str],
                       total: int = 0, is_canceled: Callable[[], bool] = lambda: False,
                       progress: Callable[[int], None] | None = None, *,
                       with_geometry: bool = True,
                       computed: Mapping[str, Mapping[int, object]] | None = None
                       ) -> tuple[dict[str, list], list]:
    """Comme `read_features`, sur une source déjà créée. Lève `ExportCancelled` si annulé.
    Sans géométrie (dashboard sans carte), la liste des géométries reste vide."""
    names = list(names)
    geometries: list = []
    indexes = _indexes(fields, [n for n in names if n not in (computed or {})])
    columns = _collect(source, indexes, names, is_canceled, progress, total,
                       geometries=geometries if with_geometry else None, computed=computed)
    if columns is None:
        raise ExportCancelled()
    return columns, geometries


class ReadColumnsTask(QgsTask):
    """Lecture en arrière-plan. `on_done` et `on_error` sont appelés dans le fil principal."""

    def __init__(self, layer: QgsVectorLayer, names: Sequence[str],
                 on_done: Callable[[dict[str, list]], None] | None = None,
                 on_error: Callable[[str], None] | None = None,
                 description: str = tr("Lecture des données")) -> None:
        super().__init__(description, QgsTask.Flag.CanCancel)
        if not layer.isValid():
            raise LayerError(tr("couche invalide"))
        self._names = list(names)
        self._indexes = _indexes(layer.fields(), self._names)
        self._source = QgsVectorLayerFeatureSource(layer)     # créée ici, dans le fil principal
        self._total = int(layer.featureCount())
        self._on_done, self._on_error = on_done, on_error
        self.columns: dict[str, list] | None = None
        self.fids: list[int] = []
        self.error: str | None = None

    def run(self) -> bool:
        try:
            self.columns = _collect(self._source, self._indexes, self._names, self.isCanceled,
                                    lambda percent: self.setProgress(percent), self._total, fids=self.fids)
        except Exception as error:  # noqa: BLE001 - une tâche ne doit jamais lever
            self.error = f"{type(error).__name__}: {error}"
            return False
        return self.columns is not None

    def finished(self, result: bool) -> None:
        if result and self.columns is not None:
            if self._on_done:
                self._on_done(self.columns)
        elif self.error and self._on_error:
            self._on_error(self.error)


class ReadShapesTask(QgsTask):
    """Géométries de la couche en Web Mercator (comme la carte de l'export), dans l'ordre des colonnes
    lues. Pour l'aperçu natif de la mise en page ; `on_done(liste)` est appelé dans le fil principal."""

    def __init__(self, layer: QgsVectorLayer, on_done: Callable[[list], None] | None = None,
                 on_error: Callable[[str], None] | None = None) -> None:
        super().__init__(tr("Lecture des géométries"), QgsTask.Flag.CanCancel)
        self._source = QgsVectorLayerFeatureSource(layer)
        self._fields = layer.fields()
        self._total = int(layer.featureCount())
        self._transform = QgsCoordinateTransform(layer.crs(), QgsCoordinateReferenceSystem("EPSG:3857"),
                                                 layer.transformContext())
        self._on_done, self._on_error = on_done, on_error
        self.geometries: list | None = None
        self.error: str | None = None

    def run(self) -> bool:
        try:
            _columns, read = read_features_from(self._source, self._fields, [], self._total, self.isCanceled,
                                                lambda percent: self.setProgress(percent))
            out = []
            for geometry in read:
                if geometry is None or geometry.isEmpty():
                    out.append(None)
                    continue
                copy = QgsGeometry(geometry)
                try:
                    copy.transform(self._transform)
                except QgsCsException:
                    copy = None
                out.append(copy)
            self.geometries = out
        except Exception as error:  # noqa: BLE001 - une tâche ne doit jamais lever
            self.error = f"{type(error).__name__}: {error}"
            return False
        return True

    def finished(self, result: bool) -> None:
        if result and self.geometries is not None:
            if self._on_done:
                self._on_done(self.geometries)
        elif self._on_error:
            self._on_error(self.error or tr("lecture annulée"))
