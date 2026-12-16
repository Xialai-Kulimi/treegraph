import json
import sys
from pathlib import Path

from owlrl import DeductiveClosure, OWLRL_Semantics
from pyshacl import validate
from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, RDFS, SH

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from treegraph.ontology import ID, TG, load_ontology, ontology_summary


def test_ontology_parses():
    graph = load_ontology()
    for kind in [OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty]:
        for term in graph.subjects(RDF.type, kind):
            if not str(term).startswith(str(TG)):
                continue
            assert {"en", "zh-Hant"} <= {v.language for v in graph.objects(term, RDFS.label)}
            assert any(v.language == "en" for v in graph.objects(term, RDFS.comment))
            if kind == OWL.Class:
                assert any(v.language == "zh-Hant" for v in graph.objects(term, TG.rationale))


def test_transitive_and_chain_declared():
    graph = load_ontology()
    for prop in [TG.partOf, TG.parentTaxon]:
        assert (prop, RDF.type, OWL.TransitiveProperty) in graph
    chain = list(graph.items(graph.value(TG.occursIn, OWL.propertyChainAxiom)))
    assert (chain[0], OWL.inverseOf, TG.ofSpecies) in graph
    assert chain[1:] == [TG.locatedIn, TG.partOf]


def test_disjoint_origin():
    graph = load_ontology()
    groups = [set(graph.items(graph.value(node, OWL.members)))
              for node in graph.subjects(RDF.type, OWL.AllDisjointClasses)]
    assert {TG.Native, TG.Naturalized, TG.Cultivated} in groups
    assert {TG.Evergreen, TG.Deciduous, TG.SemiDeciduous} in groups


def test_endemic_subclass_of_native():
    assert (TG.Endemic, RDFS.subClassOf, TG.Native) in load_ontology()


def test_owlrl_taxonomy_geography_and_occurrence():
    graph = load_ontology()
    # Three focal instances with shared taxonomic and geographic reference nodes.
    graph.add((ID.banyan, RDF.type, TG.Species))
    graph.add((ID.ntust, RDF.type, TG.Campus))
    graph.add((ID.tree, RDF.type, TG.CampusTree))
    graph.add((ID.banyan, TG.parentTaxon, ID.Ficus))
    graph.add((ID.Ficus, TG.parentTaxon, ID.Moraceae))
    graph.add((ID.tree, TG.ofSpecies, ID.banyan))
    graph.add((ID.tree, TG.locatedIn, ID.ntust))
    graph.add((ID.ntust, TG.partOf, ID.Daan))
    graph.add((ID.Daan, TG.partOf, ID.Taipei))
    DeductiveClosure(OWLRL_Semantics).expand(graph)
    assert (ID.banyan, TG.parentTaxon, ID.Moraceae) in graph
    assert (ID.ntust, TG.partOf, ID.Taipei) in graph
    assert (ID.ntust, TG.hasIndividual, ID.tree) in graph
    for place in [ID.Daan, ID.Taipei]:
        assert (ID.banyan, TG.occursIn, place) in graph


def test_cardinalities():
    shapes = Graph().parse(ROOT / "ontology/shapes.ttl")
    graph = Graph()
    graph.add((ID.tree, RDF.type, TG.StreetTree))
    graph.add((ID.banyan, RDF.type, TG.Species))
    graph.add((ID.banyan, TG.hasLeafHabit, ID.evergreen))
    graph.add((ID.banyan, TG.hasLeafHabit, ID.deciduous))

    def violations():
        _, report, _ = validate(graph, shacl_graph=shapes, ont_graph=load_ontology())
        return set(report.objects(None, SH.resultPath))

    assert violations() == {TG.scientificName, TG.ofSpecies, TG.hasLeafHabit}
    graph.remove((ID.banyan, TG.hasLeafHabit, ID.deciduous))
    graph.add((ID.tree, TG.ofSpecies, ID.banyan))
    graph.add((ID.banyan, TG.scientificName, Literal("Ficus microcarpa")))
    assert not violations()
    graph.add((ID.tree, TG.ofSpecies, ID.other))
    graph.add((ID.banyan, TG.scientificName, Literal("Another name")))
    assert violations() == {TG.scientificName, TG.ofSpecies}


def test_summary_counts():
    summary = ontology_summary()
    for key, count in summary["counts"].items():
        assert count == len(summary[key])
    assert len(summary["classes"]) >= 25
    assert len(summary["object_properties"]) >= 15
    assert len(summary["rules"]) >= 7
    assert {r["id"] for r in summary["rules"] if r["kind"] == "custom"} == {
        "OutdatedName", "NameInconsistency", "SourceConflict"
    }
    artifact = ROOT / "data/artifacts/ontology.json"
    assert json.loads(artifact.read_text(encoding="utf-8")) == summary


def test_group_and_assertion_semantics():
    graph = load_ontology()
    graph.add((ID.group, RDF.type, TG.StreetTreeGroup))
    graph.add((ID.group, TG.individualCount, Literal(12)))
    graph.add((ID.group, TG.ofSpecies, ID.banyan))
    graph.add((ID.group, TG.locatedIn, ID.road))
    graph.add((ID.road, TG.partOf, ID.Daan))
    graph.add((ID.claim, RDF.subject, ID.group))
    graph.add((ID.claim, RDF.predicate, TG.ofSpecies))
    graph.add((ID.claim, RDF.object, ID.banyan))
    graph.add((ID.claim, TG.source, ID.inventory))
    DeductiveClosure(OWLRL_Semantics).expand(graph)
    assert (ID.group, RDF.type, TG.Organism) in graph
    assert (ID.group, RDF.type, TG.PlantIndividual) not in graph
    assert (ID.banyan, TG.occursIn, ID.Daan) in graph
    assert (ID.claim, RDF.type, TG.Assertion) in graph
    assert (ID.claim, RDF.type, RDF.Statement) in graph
    assert (ID.inventory, RDF.type, TG.InformationSource) in graph
