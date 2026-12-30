"""Lien entre la couche principale et une table complémentaire : même écriture des clés partout."""

from qgis_geodashboard_builder.core.model import Dashboard, Source
from qgis_geodashboard_builder.core.present import join_key, rows_for


def linked(main_values, table_values, selected_row=0):
    dashboard = Dashboard("t", sources=[Source("main", "zones"),
                                        Source("t", "table", join_field="code", join_to="code")])
    return rows_for(dashboard, "t", [selected_row], len(main_values), {"code": main_values},
                    {"code": table_values})


def test_whole_numbers_match_their_decimal_form():
    # couche en entiers, table en décimaux (CSV, DBF) : la page exportée les relie, l'aperçu aussi
    assert linked([1, 2], [1.0, 2.0, 1.0]) == [0, 2]
    assert linked([1.0, 2.0], [1, 2, 1]) == [0, 2]


def test_text_and_missing_keys():
    assert linked(["1", "2"], [1, 2]) == [0]
    assert linked(["01", "2"], [1, 2]) == []                 # « 01 » n'est pas « 1 »
    assert linked([None, 2], [None, 2]) == []
    assert join_key(True) == "true" and join_key(2.5) == "2.5"
