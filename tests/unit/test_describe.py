"""Descriptions de données : lecture des quatre formats, priorités, et ce que le plugin en retient."""

import json

import pytest

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.cleaning import Cleaning, apply_cleaning
from qgis_geodashboard_builder.core.describe.files import read_file
from qgis_geodashboard_builder.core.describe.model import (
    DATAPACKAGE,
    ISO19110,
    SDMX,
    Description,
    DescriptionError,
    FieldDesc,
    TableDesc,
    plan,
)
from qgis_geodashboard_builder.core.model import Dashboard, Source

# XML sur de longues lignes : tel qu'un producteur l'écrit
SDMX_21 = """<?xml version="1.0" encoding="UTF-8"?>
<m:Structure xmlns:m="urn:m" xmlns:s="urn:s" xmlns:c="urn:c">
 <m:Structures>
  <s:Dataflows><s:Dataflow id="DF_POP"><c:Name xml:lang="fr">Population communale</c:Name>
    <s:Structure><Ref id="DSD_POP"/></s:Structure></s:Dataflow></s:Dataflows>
  <s:Codelists>
   <s:Codelist id="CL_SEX">
    <s:Code id="_T"><c:Name xml:lang="en">Total</c:Name></s:Code>
    <s:Code id="F"><c:Name xml:lang="en">Female</c:Name><c:Name xml:lang="fr">Femmes</c:Name></s:Code>
    <s:Code id="M"><c:Name xml:lang="fr">Hommes</c:Name></s:Code>
   </s:Codelist>
  </s:Codelists>
  <s:Concepts><s:ConceptScheme id="CS">
   <s:Concept id="SEX"><c:Name xml:lang="fr">Sexe</c:Name></s:Concept>
   <s:Concept id="REF_AREA"><c:Name xml:lang="fr">Territoire</c:Name></s:Concept>
   <s:Concept id="TIME_PERIOD"><c:Name xml:lang="fr">Année</c:Name></s:Concept>
   <s:Concept id="OBS_VALUE"><c:Name xml:lang="fr">Population</c:Name></s:Concept>
  </s:ConceptScheme></s:Concepts>
  <s:DataStructures><s:DataStructure id="DSD_POP"><c:Name xml:lang="fr">Population</c:Name>
   <s:DataStructureComponents>
    <s:DimensionList>
     <s:Dimension id="REF_AREA">
       <s:ConceptIdentity><Ref id="REF_AREA" maintainableParentID="CS"/></s:ConceptIdentity></s:Dimension>
     <s:Dimension id="SEX"><s:ConceptIdentity><Ref id="SEX" maintainableParentID="CS"/></s:ConceptIdentity>
       <s:LocalRepresentation><s:Enumeration><Ref id="CL_SEX"/></s:Enumeration></s:LocalRepresentation></s:Dimension>
     <s:TimeDimension id="TIME_PERIOD"><s:ConceptIdentity><Ref id="TIME_PERIOD" maintainableParentID="CS"/></s:ConceptIdentity></s:TimeDimension>
    </s:DimensionList>
    <s:MeasureList><s:PrimaryMeasure id="OBS_VALUE"><s:ConceptIdentity><Ref id="OBS_VALUE" maintainableParentID="CS"/></s:ConceptIdentity></s:PrimaryMeasure></s:MeasureList>
   </s:DataStructureComponents>
  </s:DataStructure></s:DataStructures>
 </m:Structures>
</m:Structure>
"""  # noqa: E501

SDMX_30 = """<m:Structure xmlns:m="urn:m" xmlns:s="urn:s" xmlns:c="urn:c"><m:Structures>
 <s:Codelists><s:Codelist id="CL_X"><s:Code id="A"><c:Name xml:lang="fr">Alpha</c:Name></s:Code></s:Codelist></s:Codelists>
 <s:Concepts><s:ConceptScheme id="CS"><s:Concept id="KIND"><c:Name xml:lang="fr">Nature</c:Name></s:Concept></s:ConceptScheme></s:Concepts>
 <s:DataStructures><s:DataStructure id="D3"><s:DataStructureComponents><s:DimensionList>
  <s:Dimension id="KIND">
   <s:ConceptIdentity>urn:sdmx:org.sdmx.infomodel.conceptscheme.Concept=A:CS(1.0).KIND</s:ConceptIdentity>
   <s:LocalRepresentation><s:Enumeration>urn:sdmx:org.sdmx.infomodel.codelist.Codelist=A:CL_X(1.0)</s:Enumeration></s:LocalRepresentation>
  </s:Dimension>
 </s:DimensionList></s:DataStructureComponents></s:DataStructure></s:DataStructures>
</m:Structures></m:Structure>
"""  # noqa: E501


def text(value):
    return f"<gco:CharacterString>{value}</gco:CharacterString>"


def attribute(name, definition, extra=""):
    return (f"<gfc:carrierOfCharacteristics><gfc:FC_FeatureAttribute><gfc:memberName><gco:LocalName>{name}"
            f"</gco:LocalName></gfc:memberName><gfc:definition>{text(definition)}</gfc:definition>{extra}"
            "</gfc:FC_FeatureAttribute></gfc:carrierOfCharacteristics>")


LISTED = ("<gfc:listedValue><gfc:FC_ListedValue><gfc:label>" + text("Urbaine") + "</gfc:label><gfc:code>"
          + text("U") + "</gfc:code></gfc:FC_ListedValue></gfc:listedValue>")
UNIT = ("<gfc:valueMeasurementUnit><gml:UnitDefinition><gml:identifier>%</gml:identifier>"
        "</gml:UnitDefinition></gfc:valueMeasurementUnit>")
CATALOGUE = f"""<gfc:FC_FeatureCatalogue xmlns:gfc="urn:gfc" xmlns:gco="urn:gco" xmlns:gml="urn:gml">
 <gfc:featureType><gfc:FC_FeatureType><gfc:typeName><gco:LocalName>communes</gco:LocalName></gfc:typeName>
  <gfc:definition>{text("Les communes")}</gfc:definition>
  {attribute("dep", "Code du département")}
  {attribute("kind", "Type de commune", LISTED)}
  {attribute("share", "Part des résidences secondaires", UNIT)}
  <gfc:carrierOfCharacteristics><gfc:FC_AssociationRole><gfc:memberName><gco:LocalName>dans</gco:LocalName>
   </gfc:memberName><gfc:valueType><gco:TypeName><gco:aName>{text("departements")}</gco:aName></gco:TypeName>
   </gfc:valueType></gfc:FC_AssociationRole></gfc:carrierOfCharacteristics>
 </gfc:FC_FeatureType></gfc:featureType>
 <gfc:featureType><gfc:FC_FeatureType><gfc:typeName><gco:LocalName>departements</gco:LocalName></gfc:typeName>
  {attribute("dep", "Code")}
 </gfc:FC_FeatureType></gfc:featureType>
</gfc:FC_FeatureCatalogue>
"""

PACKAGE = {"title": "Essai", "resources": [
    {"name": "communes", "path": "data/communes.gpkg", "schema": {
        "missingValues": ["", "-999999", "No Information"], "primaryKey": "insee",
        "fields": [{"name": "insee", "type": "string", "title": "Code INSEE"},
                   {"name": "kind", "type": "string", "categories": [{"value": "U", "label": "Ville"}]},
                   {"name": "pop", "type": "integer", "title": "Population", "unit": "hab.", "additive": True,
                    "missingValues": ["-1"]},
                   {"name": "density", "type": "number", "unit": "hab./km²", "additive": False}],
        "foreignKeys": [{"fields": "dep", "reference": {"resource": "departements", "fields": "code"}}]}},
    {"name": "other", "schema": "other.json"}]}

COLUMNS = ["insee", "dep", "kind", "pop", "density", "share"]


def written(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return read_file(path)


def test_sdmx_structure_gives_labels_codes_roles_and_totals(tmp_path):
    description = written(tmp_path, "dsd.xml", SDMX_21)
    assert description.source == SDMX
    found = plan([description], ["DF_POP"], ["REF_AREA", "SEX", "TIME_PERIOD", "OBS_VALUE"])
    assert found.labels == {"REF_AREA": "Territoire", "SEX": "Sexe", "TIME_PERIOD": "Année",
                            "OBS_VALUE": "Population"}
    assert found.value_labels == {"SEX": {"_T": "Total", "F": "Femmes", "M": "Hommes"}}
    assert found.roles["OBS_VALUE"] == "measure" and found.roles["TIME_PERIOD"] == "time"
    assert found.totals == {"SEX": ["_T"]}


def test_sdmx_3_urn_references(tmp_path):
    found = plan([written(tmp_path, "dsd.xml", SDMX_30)], ["D3"], ["KIND"])
    assert found.labels == {"KIND": "Nature"} and found.value_labels == {"KIND": {"A": "Alpha"}}


def test_feature_catalogue_gives_codes_units_and_associations(tmp_path):
    description = written(tmp_path, "catalogue.xml", CATALOGUE)
    assert description.source == ISO19110
    found = plan([description], ["communes"], COLUMNS)
    assert found.value_labels == {"kind": {"U": "Urbaine"}}
    assert found.units == {"share": "%"} and found.rates == {"share"}
    assert found.labels["dep"] == "Code du département" and found.description == "Les communes"
    relation, = description.relations
    assert (relation.table, relation.ref_table, relation.fields) == ("communes", "departements", [])
    assert any("jointures" in note for note in description.notes)


def test_data_package_fields_missing_values_and_keys(tmp_path):
    description = written(tmp_path, "datapackage.json", PACKAGE)
    assert description.source == DATAPACKAGE
    found = plan([description], ["communes"], COLUMNS)
    assert found.missing == ["-999999", "No Information"] and found.suggested == ["-1"]
    assert found.units == {"pop": "hab.", "density": "hab./km²"} and found.rates == {"density"}
    assert found.value_labels == {"kind": {"U": "Ville"}}
    assert found.roles["insee"] == "identifier"
    relation, = description.relations
    assert (relation.fields, relation.ref_table, relation.ref_fields) == (["dep"], "departements", ["code"])
    assert any("other" in note for note in description.notes)


def test_the_earlier_source_wins_and_the_later_one_completes(tmp_path):
    package = written(tmp_path, "datapackage.json", PACKAGE)
    catalogue = written(tmp_path, "catalogue.xml", CATALOGUE)
    found = plan([package, catalogue], ["communes"], COLUMNS)        # l'ordre de chargement ne compte pas
    assert found.sources == [ISO19110, DATAPACKAGE]
    assert found.value_labels["kind"] == {"U": "Urbaine"}            # ISO 19110 avant Data Package
    assert found.labels["pop"] == "Population" and found.units["share"] == "%"


def test_table_is_recognised_by_fields_when_the_name_differs_and_not_otherwise():
    table = TableDesc("T", fields={n: FieldDesc(n, label=n.upper()) for n in ("a", "b", "c")})
    description = Description(SDMX, tables=[table])
    assert plan([description], ["fichier"], ["a", "b", "x"]).sources == [SDMX]
    assert plan([description], ["fichier"], ["x", "y"]).is_empty()
    assert plan([description], ["fichier"], ["a", "x", "y", "z", "w"]).is_empty()


@pytest.mark.parametrize("content", [
    '<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>',
    "<a/>", "{]", "[1, 2]", '{"resources": []}', "bonjour", "<a>",
    '<m:Structure xmlns:m="urn:m"/>',
    '{"resources": [{"name": "a", "schema": {"fields": [{"name": "x"}],'
    ' "foreignKeys": [{"reference": 3}]}}]}',
])
def test_unreadable_or_foreign_files_are_refused_with_a_message(tmp_path, content):
    with pytest.raises(DescriptionError) as error:
        written(tmp_path, "x.xml", content)
    assert str(error.value)


def test_codes_are_translated_after_cleaning_and_saved_with_the_dashboard():
    cleaning = Cleaning(missing_values=(-9.0,), value_labels={"kind": {"1": "Urbaine", "2": "Rurale"}})
    out, report = apply_cleaning({"kind": [1, 2.0, -9, 7, None], "n": [1, 2, 3, 4, 5]}, cleaning)
    assert out["kind"] == ["Urbaine", "Rurale", None, "7", None] and out["n"] == [1, 2, 3, 4, 5]
    assert report.translated == ("kind",)
    assert apply_cleaning({"kind": ["x"]}, cleaning)[0]["kind"] == ["x"]      # rien à traduire : intacte
    dashboard = Dashboard("t", sources=[Source("s1", "couche")], value_labels=dict(cleaning.value_labels))
    saved = config.to_dict(dashboard)
    assert not [i for i in config.validate(saved) if i.severity == "error"]
    assert config.from_dict(saved).value_labels == cleaning.value_labels
    saved["valueLabels"] = {"kind": ["a"]}
    assert any(i.where == "$.valueLabels" for i in config.validate(saved))
