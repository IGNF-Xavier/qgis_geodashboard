from qgis_geodashboard_builder.core import filters, layout
from qgis_geodashboard_builder.core.model import Frame


def test_lists_and_ranges_follow_the_page_rules():
    zone = filters.build_filter("ZONE", ["B", "A", None, "A"])
    assert zone.kind == "list" and zone.keys == ["A", "B", filters.NULL_KEY]
    pop = filters.build_filter("POP", [float(i) for i in range(20)])
    assert pop.kind == "range" and (pop.minimum, pop.maximum) == (0.0, 19.0) and pop.integer
    few = filters.build_filter("N", [3.0, 1.0, 2.0, 10.0])
    assert few.kind == "list" and few.keys == ["1", "2", "3", "10"]


def test_visible_rows_and_counts_exclude_the_own_filter():
    zone = filters.build_filter("ZONE", ["A", "B", "A", "B"])
    pop = filters.build_filter("POP", [float(i) for i in range(4)] )
    pop.kind = "range"
    pop.minimum = pop.low = 0.0
    pop.maximum = pop.high = 3.0
    zone.chosen = {"A"}
    assert filters.visible([zone, pop], 4) == [True, False, True, False]
    pop.low = 1.0
    assert filters.visible([zone, pop], 4) == [False, False, True, False]
    assert filters.counts(zone, [zone, pop], 4) == {"B": 2, "A": 1}
    zone.reset()
    pop.reset()
    assert not zone.active and not pop.active and all(filters.visible([zone, pop], 4))


def test_alignment_and_spreading_on_the_grid():
    frames = {"a": Frame(0, 0, 3, 2), "b": Frame(4, 3, 2, 4), "c": Frame(9, 1, 3, 3)}
    assert layout.align(frames, "top")["b"] == Frame(4, 0, 2, 4)
    assert layout.align(frames, "right")["a"] == Frame(9, 0, 3, 2)
    assert layout.align(frames, "bottom")["a"].y == 5
    assert layout.align(frames, "width", anchor="b")["c"] == Frame(9, 1, 2, 3)
    spread = layout.align(frames, "spread_x")
    assert spread["a"] == frames["a"] and spread["c"] == frames["c"] and spread["b"].x == 5
    assert layout.align({"a": frames["a"]}, "left") == {"a": frames["a"]}
    assert layout.shift({"a": Frame(1, 0, 3, 2), "b": Frame(8, 2, 3, 2)}, 5, -4) == (1, 0)


def test_a_date_field_becomes_a_date_range_compared_by_day():
    import datetime
    column = ["2024-01-05", datetime.date(2024, 3, 1), "2024-02-10T08:30:00", None]
    f = filters.build_filter("D", column)
    assert f.kind == "dates" and (f.first, f.last) == ("2024-01-05", "2024-03-01") and not f.active
    f.start = "2024-02-01"
    assert f.active and [f.passes(i) for i in range(4)] == [False, True, True, False]
    f.reset()
    assert not f.active and all(f.passes(i) for i in range(4))
    assert filters.build_filter("D", ["2024-01-05", "2024-01-05"]).kind == "list"


def test_tiles_inside_a_group_follow_it_and_do_not_count_as_overlapping():
    frames = {"g": Frame(0, 0, 6, 6), "a": Frame(0, 1, 3, 2), "b": Frame(3, 1, 3, 5), "c": Frame(5, 4, 3, 2)}
    assert layout.members(frames, "g") == ["a", "b"]
    assert layout.overlaps(frames, {"g"}) == [("g", "c"), ("b", "c")]
    assert ("g", "a") in layout.overlaps(frames)


def test_a_field_without_any_value_gives_no_filter():
    columns = {"vide": [None, None], "partiel": [None, "a"]}
    built = filters.build_filters(["vide", "partiel"], columns)
    assert [f.name for f in built] == ["partiel"]
