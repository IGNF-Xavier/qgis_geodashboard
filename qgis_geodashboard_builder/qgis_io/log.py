"""Le journal du plugin dans le panneau « Messages » de QGIS (Vue > Panneaux > Journal des messages)."""

from __future__ import annotations

from qgis.core import Qgis, QgsMessageLog

from ..core import journal
from ..exporters.html_folder import generator_version

TAG = "GeoDashboard Builder"
_QGIS_LEVELS = {"info": Qgis.MessageLevel.Info, "warning": Qgis.MessageLevel.Warning,
                "error": Qgis.MessageLevel.Critical}


def _write(message: str, level: str) -> None:
    QgsMessageLog.logMessage(message, TAG, _QGIS_LEVELS.get(level, Qgis.MessageLevel.Info),
                             notifyUser=False)


def install() -> None:
    journal.set_sink(_write)
    journal.note(f"GeoDashboard Builder {generator_version()}, QGIS {Qgis.version()}")
