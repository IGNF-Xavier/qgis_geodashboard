"""Copie le guide du plugin dans le site de documentation : python tools/sync_docs.py"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
guide = (ROOT / "qgis_geodashboard_builder" / "help" / "guide.md").read_text(encoding="utf-8")
head = "---\ntitle: Guide utilisateur\nnav_order: 3\n---\n\n"
(ROOT / "docs" / "guide.md").write_text(head + guide, encoding="utf-8")
print("docs/guide.md écrit")
