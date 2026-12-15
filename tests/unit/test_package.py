import importlib.util
import zipfile
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "package.py"
SPEC = importlib.util.spec_from_file_location("package_tool", TOOL)
package = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(package)


@pytest.fixture(scope="module")
def archive(tmp_path_factory):
    return package.build(tmp_path_factory.mktemp("dist"))


def test_zip_has_one_top_folder_with_metadata_and_license(archive):
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
    assert {n.split("/")[0] for n in names} == {"qgis_geodashboard_builder"}
    for needed in ("metadata.txt", "__init__.py", "LICENSE", "web/app.js", "web/vendor/leaflet.js",
                   "web/vendor/LICENSE-leaflet.txt", "core/model.py", "ui/wizard_dialog.py"):
        assert f"qgis_geodashboard_builder/{needed}" in names


def test_zip_has_no_tests_caches_or_prototypes(archive):
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
    assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc") or "/tests/" in n
                or "prototypes" in n or "/docs/" in n]


def test_zip_name_follows_the_metadata_version(archive):
    version = package.read_metadata(package.PACKAGE / "metadata.txt")["version"]
    assert archive.name == f"qgis_geodashboard_builder-{version}.zip"


def test_metadata_checks():
    good = {k: "x" for k in package.REQUIRED}
    assert package.check_metadata(good, release=True) == []
    assert package.check_metadata({**good, "email": ""}, release=False)
    assert package.check_metadata({**good, "author": "A renseigner"}, release=True)
    assert package.check_metadata({**good, "experimental": "True"}, release=True)
    assert package.check_metadata({**good, "author": "A renseigner"}, release=False) == []


def test_release_is_refused_while_placeholders_remain(tmp_path):
    with pytest.raises(SystemExit):
        package.build(tmp_path, release=True)
