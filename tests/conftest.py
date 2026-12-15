import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    import qgis.core  # noqa: F401
except ImportError:
    # Python sans QGIS : seuls les tests du cœur s'exécutent.
    collect_ignore = ["integration"]
