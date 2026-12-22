"""Logo et marque de l'en-tête : contrôles, export hors ligne, modèles."""

import os

import pytest
from test_html_export import CLASSES, COLUMNS, dashboard

from qgis_geodashboard_builder.core import config, reuse, wizard
from qgis_geodashboard_builder.core.header import MAX_LOGO_BYTES, check_header, logo_problem
from qgis_geodashboard_builder.exporters import html_folder
from qgis_geodashboard_builder.exporters.manifest import build_payload
from qgis_geodashboard_builder.exporters.verify import read_data_file, verify_export


def test_header_values_are_checked():
    assert check_header({"logo": "a.SVG", "alt": "Ville", "brand": "Ville"}) == []
    assert [k for k, _ in check_header({"logo": "a.gif", "brand": "x" * 81, "autre": 1})] \
        == ["autre", "logo", "brand"]
    d = dashboard()
    d.metadata["header"] = {"logo": "a.exe"}
    assert any(i.where.startswith("$.metadata.header") for i in config.validate(config.to_dict(d)))


def test_logo_size_and_presence_are_explained(tmp_path):
    big = tmp_path / "logo.png"
    big.write_bytes(b"x" * (MAX_LOGO_BYTES + 1))
    assert "trop lourd" in logo_problem(str(big)) and "500 Ko" in logo_problem(str(big))
    assert "introuvable" in logo_problem(str(tmp_path / "absent.png"))
    assert "format" in logo_problem(str(tmp_path / "a.bmp"))


def test_the_logo_is_copied_into_the_export_without_its_local_path(tmp_path):
    logo = tmp_path / "secret-dir" / "marque-mairie.svg"
    logo.parent.mkdir()
    logo.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>', encoding="utf-8")
    d = dashboard()
    d.metadata["header"] = {"logo": str(logo), "alt": "Mairie", "brand": "Ville d'essai"}
    payload = build_payload(d, COLUMNS, 4, CLASSES)
    html_folder.write_export(tmp_path / "out", payload, "[null,null,null,null]")
    assert verify_export(tmp_path / "out") == []
    data = read_data_file(tmp_path / "out" / "data" / "dashboard.js")
    assert data["header"] == {"brand": "Ville d'essai", "alt": "Mairie", "src": "assets/img/1.svg"}
    assert "header" not in data["metadata"]
    assert (tmp_path / "out" / "assets" / "img" / "1.svg").read_bytes() == logo.read_bytes()
    text = (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert "secret-dir" not in text and "marque-mairie" not in text


def test_without_header_nothing_is_added():
    assert build_payload(dashboard(), COLUMNS, 4, CLASSES)["dashboard"]["header"] is None


def test_the_header_is_kept_by_saved_dashboards_and_models(tmp_path):
    logo = tmp_path / "images" / "l.png"
    logo.parent.mkdir()
    logo.write_bytes(b"png")
    d = dashboard()
    d.metadata["header"] = {"logo": str(logo), "brand": "Marque"}
    reuse.relative_images(d.components, str(tmp_path), d.metadata)
    assert d.metadata["header"]["logo"] == "images/l.png"
    saved = wizard.restore(config.loads(config.dumps(d)))
    assert saved.header == {"logo": "images/l.png", "brand": "Marque"}
    header, gaps = reuse.locate_logo(saved.header, str(tmp_path), os.path.isfile)
    assert gaps == [] and os.path.samefile(header["logo"], logo)
    header, gaps = reuse.locate_logo({"logo": "perdu.png", "brand": "M"}, str(tmp_path), os.path.isfile)
    assert header == {"brand": "M"} and "Logo" in str(gaps[0])


@pytest.mark.parametrize("header", [{}, {"alt": "seul"}])
def test_an_empty_header_is_not_exported(header):
    d = dashboard()
    d.metadata["header"] = header
    assert build_payload(d, COLUMNS, 4, CLASSES)["dashboard"]["header"] is None
