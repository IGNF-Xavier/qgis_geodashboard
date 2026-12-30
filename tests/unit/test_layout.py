import json

import pytest

from qgis_geodashboard_builder.core import config, layout
from qgis_geodashboard_builder.core.config import ConfigError
from qgis_geodashboard_builder.core.model import Frame, Indicator, MapSpec, Page, Source
from qgis_geodashboard_builder.core.templates import territorial_dashboard

MAP = MapSpec("choropleth", field="TAUX", classification="quantile", classes=4)


def dash(map_spec=MAP, **kw):
    return territorial_dashboard(
        "T", Source("s1", "c"), map_spec, [Indicator("n", "Nombre", "count"),
                                           Indicator("p", "Pop", "sum", field="POP")],
        chart_category="ZONE", chart_indicator="p", table_fields=["NOM"], **kw)


def test_default_layout_puts_the_map_left_and_the_rest_in_a_right_column():
    d = dash()
    frames = layout.frames_of(d, d.pages[0])
    assert frames["map"] == Frame(0, 0, 8, frames["map"].h) and frames["map"].h >= 12
    assert frames["indicator-1"] == Frame(8, 0, 2, 2) and frames["indicator-2"] == Frame(10, 0, 2, 2)
    assert frames["chart"] == Frame(8, 2, 4, 7) and frames["table"].x == 8
    assert layout.frames_of(d, d.pages[1]) == {"sources": Frame(0, 0, 12, 5)}
    assert layout.overlaps(frames) == []
    assert "filter" not in frames and "legend" not in frames


def test_without_map_tiles_are_laid_in_rows():
    d = dash(None)
    frames = layout.frames_of(d, d.pages[0])
    assert frames["indicator-1"] == Frame(0, 0, 3, 2) and frames["chart"] == Frame(0, 2, 6, 8)
    assert frames["table"].w == 12 and layout.overlaps(frames) == []


def test_saved_frames_are_kept_clamped_and_new_components_go_below():
    d = dash()
    d.pages[0].frames = {"map": Frame(0, 0, 6, 10), "chart": Frame(10, 2, 9, 1)}
    frames = layout.frames_of(d, d.pages[0])
    assert frames["map"] == Frame(0, 0, 6, 10)
    assert frames["chart"] == Frame(3, 2, 9, 4)                 # ramené dans la grille, hauteur minimale
    assert all(f.y >= 10 for k, f in frames.items() if k not in ("map", "chart"))


def test_frames_round_trip_and_are_validated():
    d = dash()
    d.pages[0].frames = {"map": Frame(0, 0, 6, 10)}
    again = config.loads(config.dumps(d))
    assert again.pages[0].frames == {"map": Frame(0, 0, 6, 10)}
    raw = json.loads(config.dumps(d))
    raw["pages"][0]["frames"] = {"map": {"x": 10, "y": 0, "w": 6, "h": 10}}
    with pytest.raises(ConfigError, match="colonnes"):
        config.loads(json.dumps(raw))
    raw["pages"][0]["frames"] = {"filter": {"x": 0, "y": 0, "w": 6, "h": 10}}
    with pytest.raises(ConfigError):
        config.loads(json.dumps(raw))


def test_restore_keeps_the_frames_per_page():
    from qgis_geodashboard_builder.core import wizard
    d = dash(layout="tabs")
    d.pages[0].frames = {"map": Frame(0, 0, 12, 14)}
    saved = wizard.restore(d)
    assert saved.frames == {"map": {"map": Frame(0, 0, 12, 14)}}


def test_clamp_and_page_rows():
    assert layout.clamp(Frame(-3, -1, 20, 0), "map") == Frame(0, 0, 12, 4)
    assert layout.page_rows({"a": Frame(0, 3, 2, 5)}) == 8
    assert layout.default_frames(Page("p", "P", ["x"]), {"x": "legend"}) == {}


def test_a_new_filter_takes_a_free_place_on_the_first_row():
    frames = {"a": Frame(0, 0, 6, 4)}
    assert layout.top_slot(frames, 4, 1) == (Frame(6, 0, 4, 1), {})


def test_a_new_filter_pushes_the_page_down_when_the_first_row_is_full():
    frames = {"a": Frame(0, 0, 8, 4), "b": Frame(8, 0, 4, 2), "c": Frame(0, 4, 12, 3)}
    frame, moved = layout.top_slot(frames, 4, 1)
    assert frame == Frame(0, 0, 4, 1)
    assert moved == {"a": Frame(0, 1, 8, 4), "b": Frame(8, 1, 4, 2), "c": Frame(0, 5, 12, 3)}


def test_a_locked_tile_is_not_moved_the_filter_goes_below():
    frames = {"a": Frame(0, 0, 12, 4, locked=True)}
    assert layout.top_slot(frames, 4, 1) == (Frame(0, 4, 4, 1), {})
