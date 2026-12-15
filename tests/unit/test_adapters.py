import pytest

from qgis_geodashboard_builder.adapters.base import Adapter, FieldSchema, LayerSchema, MissingSpec
from qgis_geodashboard_builder.adapters.dummy import DummyAdapter
from qgis_geodashboard_builder.adapters.registry import (
    AdapterError,
    AdapterRegistry,
    apply_hints,
    default_registry,
)
from qgis_geodashboard_builder.core.model import Geometry, Role
from qgis_geodashboard_builder.core.profiler import profile_table


def schema(*names):
    return LayerSchema("couche", Geometry.POLYGON, tuple(FieldSchema(n, "float") for n in names))


def test_default_registry_is_empty_and_dummy_is_never_registered_by_default():
    assert default_registry.ids() == []


def test_dummy_adapter_respects_the_interface():
    assert isinstance(DummyAdapter(), Adapter)


def test_registry_suggests_only_above_the_threshold():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())
    assert registry.suggest(schema("A", "B")) is None
    found = registry.suggest(schema("DUMMY_POP", "DUMMY_AREA", "AUTRE"))
    assert found.adapter_id == "dummy" and found.score == 1.0
    assert [h.name for h in found.hints] == ["DUMMY_POP", "DUMMY_AREA"]
    assert found.indicators[0].type == "ratio"


def test_hints_for_unknown_fields_are_dropped():
    class Greedy(DummyAdapter):
        id = "greedy"

        def matches(self, schema):
            return 0.9

    registry = AdapterRegistry()
    registry.register(Greedy())
    assert registry.suggest(schema("X")).hints == ()


def test_registration_errors():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())
    with pytest.raises(AdapterError):
        registry.register(DummyAdapter())
    with pytest.raises(AdapterError):
        registry.register(object())


def test_a_failing_adapter_never_blocks():
    class Broken(DummyAdapter):
        id = "broken"

        def matches(self, schema):
            raise RuntimeError("panne")

    class BrokenHints(DummyAdapter):
        id = "hints"

        def field_hints(self, schema):
            raise RuntimeError("panne")

    registry = AdapterRegistry()
    registry.register(Broken())
    assert registry.suggest(schema("DUMMY_POP", "DUMMY_AREA")) is None
    registry.register(BrokenHints())
    result = registry.suggest(schema("DUMMY_POP", "DUMMY_AREA"))
    assert result.hints == () and result.problems[0].code == "adapter_failed"


def test_out_of_range_scores_are_ignored():
    class Wild(DummyAdapter):
        id = "wild"

        def matches(self, schema):
            return 7

    registry = AdapterRegistry()
    registry.register(Wild())
    assert registry.suggest(schema("DUMMY_POP")) is None


def test_hints_replace_roles_but_stay_to_confirm():
    table = profile_table({"DUMMY_POP": [10, 20, 30, 40, 50, 60], "DUMMY_AREA": [1.5, 2.5, 3, 4, 5, 6]})
    registry = AdapterRegistry()
    registry.register(DummyAdapter())
    apply_hints(table, registry.suggest(schema("DUMMY_POP", "DUMMY_AREA")))
    assert table.roles["DUMMY_POP"].role is Role.COUNT
    assert table.roles["DUMMY_AREA"].role is Role.MEASURE
    assert all(p.needs_confirmation for p in table.roles.values())


def test_adapter_validation():
    assert DummyAdapter().validate({"DUMMY_POP": [1, 2]}) == []
    assert DummyAdapter().validate({"DUMMY_POP": [1, -2, -3]})[0].code == "negative_population"


class CodedAdapter:
    id = "coded"
    version = "1"

    def matches(self, schema):
        return 0.9 if "COLL" in schema.names() else 0.0

    def missing_spec(self, schema):
        return MissingSpec(official=(-32765.0,), suggested=(-998.0,), official_texts=("Inconnu",))

    def field_hints(self, schema, columns=None):
        return []

    def indicators(self, schema, columns=None):
        return []

    def validate(self, columns):
        return []


class BrokenSpecAdapter(CodedAdapter):
    id = "broken-spec"

    def matches(self, schema):
        return 1.0

    def missing_spec(self, schema):
        raise RuntimeError("boom")


def schema_with(*names):
    return LayerSchema("c", Geometry.POLYGON, tuple(FieldSchema(n, "text") for n in names))


def test_registry_exposes_missing_codes_of_the_best_adapter_only():
    registry = AdapterRegistry()
    assert registry.cleaning_spec(schema_with("A")) is None
    registry.register(CodedAdapter())
    spec = registry.cleaning_spec(schema_with("COLL"))
    assert spec == MissingSpec((-32765.0,), (-998.0,), ("Inconnu",), ())
    assert registry.cleaning_spec(schema_with("A", "B")) is None


def test_adapter_without_missing_spec_gives_none_and_a_failing_one_is_contained():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())
    assert registry.cleaning_spec(schema_with("DUMMY_POP")) is None
    registry.register(BrokenSpecAdapter())
    assert registry.cleaning_spec(schema_with("COLL")) is None
