"""Squelette du plugin QGIS GeoDashboard Builder (prototype P2)."""


def classFactory(iface):  # noqa: N802 - nom imposé par QGIS
    from .plugin import GeoDashboardPlugin

    return GeoDashboardPlugin(iface)
