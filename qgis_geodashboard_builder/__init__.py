"""Squelette du plugin QGIS GeoDashboard Builder (prototype P2)."""


def classFactory(iface):  # noqa: N802 - nom imposé par QGIS
    from qgis.core import QgsApplication, QgsSettings

    from .core import i18n

    # la langue se fixe avant le premier import du plugin : ses libellés sont lus à ce moment-là
    i18n.set_language(QgsSettings().value(i18n.SETTING, "", type=str) or QgsApplication.locale())
    from .plugin import GeoDashboardPlugin

    return GeoDashboardPlugin(iface)
