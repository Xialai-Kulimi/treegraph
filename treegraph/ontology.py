"""Read the Taiwan Tree Graph vocabulary and export its website catalogue."""

import json
from pathlib import Path

from rdflib import BNode, Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS

TG = Namespace("https://treegraph.kulimi.tw/ontology#")
ID = Namespace("https://treegraph.kulimi.tw/id/")
_ROOT = Path(__file__).resolve().parents[1]
_ONTOLOGY = _ROOT / "ontology"

# Explanatory material from sections 3–6 of the ontology specification.
_SOURCES = [
    ("清冊", "Taipei's inventory of 89,713 street and park trees and New Taipei's street-tree inventory", "Download CSV files from the government open-data platform."),
    ("校園", "NTUST General Affairs campus plant guide covering 23 species", "Read the species pages on the university website."),
    ("全景圖標註", "Plant observations in eight NTUST iStaging panoramas", "Team members identify plants in the panoramas."),
    ("TaiCOL", "Taiwan Catalogue of Life names, taxonomy, origin and conservation status", "Query the TaiCOL API."),
    ("Wikidata", "QIDs, GBIF and iNaturalist identifiers, and recorded uses", "Query Wikidata with SPARQL."),
    ("iNaturalist", "Taiwan observations and flowering-month distributions", "Query the iNaturalist API."),
    ("平臺", "Forestry and Nature Conservation Agency platform describing 133 native trees", "Read the platform's species query results."),
    ("維基", "Full text of Chinese Wikipedia species articles", "Query the MediaWiki API."),
    ("LLM 抽取", "Traits extracted from Wikipedia and forestry platform text", "Constrain the model to enumerated values and retain the source sentence."),
    ("推論", "Facts inferred by the rules in section 4", "Apply OWL RL reasoning."),
    ("網站學名", "Scientific name printed in the campus plant guide", "Read the scientific name from the campus page."),
    ("iStaging", "Hotspot links in the NTUST virtual tour", "Read the links in the iStaging editor."),
]
_FIELD_MAPPING = [
    ("清冊（臺北市）", "TreeType", "Normalize 臺/台, resolve Species with TaiCOL and link each StreetTree via ofSpecies."),
    ("清冊（臺北市）", "Dist, Region", "Create District and Road instances and link them with locatedIn and partOf."),
    ("清冊（臺北市）", "Diameter, TreeHeight, TWD97X/Y", "dbhCm, heightM, twd97X, twd97Y"),
    ("清冊（新北市）", "town_na, road_na, site", "Place each StreetTreeGroup on its road segment with locatedIn and connect places with partOf."),
    ("平臺", "common_name, scientific_name", "Species labels and scientificName after TaiCOL resolution"),
    ("平臺", "growth_name, flower_phase, fruit_phase", "hasGrowthForm, floweringIn, fruitingIn"),
    ("平臺", "announcement", "description and source text for trait extraction"),
    ("TaiCOL", "taxon_id, simple_name, synonyms, higher_taxa, alien_type, is_endemic, redlist", "taicolId, scientificName, synonym, parentTaxon, hasOriginStatus (including Endemic), hasConservationStatus"),
    ("Wikidata", "QID, P366, P3151", "owl:sameAs, hasUse, inatId"),
    ("iNaturalist", "開花月份直方圖、觀察數", "floweringIn, inatObservationCount"),
    ("維基", "條目全文", "description and source text for hasTrait"),
    ("校園", "頁面標題、學名、別名、特徵、種植地點、區域分類", "CampusTree, CampusZone, OfficialPage"),
    ("全景圖標註", "全景圖、植物、位置", "Scene, depictedIn"),
]
_RULES = [
    ("Transitivity", "owl", "Follow parentTaxon and partOf through successive parents.", "Ficus microcarpa belongs to Moraceae through Ficus. NTUST is in Taipei through Daan."),
    ("OccurrenceChain", "owl", "Follow inverse ofSpecies, locatedIn and partOf to infer occursIn.", "A banyan on Xinsheng South Road occurs in Daan and, through Daan, in Taipei."),
    ("InverseLocation", "owl", "locatedIn and hasIndividual are inverses.", "A tree located on campus is an individual recorded for that campus."),
    ("EndemicIsNative", "owl", "Every Endemic status is also Native.", "The endemic status of the Taiwan golden-rain tree qualifies it for a native-species query."),
    ("DisjointStatuses", "owl", "Native, Naturalized and Cultivated are pairwise disjoint, as are Evergreen, Deciduous and SemiDeciduous.", "Typing one status as both Native and Naturalized violates disjointness."),
    ("Cardinality", "shacl", "Each PlantIndividual has one ofSpecies. Each Species has one scientificName and at most one hasLeafHabit.", "A species with two accepted scientific names fails validation."),
    ("OutdatedName", "custom", "Flag an official scientific name that differs from the TaiCOL accepted name.", "A campus page uses Artocarpus incisa for Artocarpus altilis."),
    ("NameInconsistency", "custom", "Flag different Chinese names from different sources for one TaiCOL identifier.", "Two sources give 臺灣欒樹 and 台灣欒樹 for the same identifier."),
    ("SourceConflict", "custom", "Flag incompatible claims from distinct sources for one entity.", "Two sources classify the same species as native and naturalized respectively."),
]


def load_ontology() -> Graph:
    return Graph().parse(_ONTOLOGY / "treegraph.ttl", format="turtle")


def _rows(keys, values):
    return [dict(zip(keys, row, strict=True)) for row in values]


def ontology_summary() -> dict:
    graph = load_ontology()
    shapes = Graph().parse(_ONTOLOGY / "shapes.ttl")
    manager = graph.namespace_manager

    def terms(kind):
        return sorted(s for s in graph.subjects(RDF.type, kind) if str(s).startswith(str(TG)))

    def localized(term, predicate, language):
        return next(str(v) for v in graph.objects(term, predicate) if v.language == language)

    def describe(term):
        return {
            "iri": str(term),
            "label": localized(term, RDFS.label, "en"),
            "label_zh": localized(term, RDFS.label, "zh-Hant"),
            "comment": localized(term, RDFS.comment, "en"),
        }

    def reference(term):
        if isinstance(term, BNode):
            return " or ".join(reference(item) for item in graph.items(graph.value(term, OWL.unionOf)))
        return term.n3(manager)

    classes = []
    for term in terms(OWL.Class):
        parents = sorted(reference(p) for p in graph.objects(term, RDFS.subClassOf))
        classes.append({
            **describe(term), "parent": next((p for p in parents if p.startswith("tg:")), parents[0]),
            "parents": parents, "rationale": localized(term, TG.rationale, "zh-Hant"),
        })

    def characteristics(term):
        result = []
        if (term, RDF.type, OWL.TransitiveProperty) in graph:
            result.append("transitive")
        inverses = set(graph.objects(term, OWL.inverseOf)) | set(graph.subjects(OWL.inverseOf, term))
        result.extend(f"inverse of {reference(p)}" for p in sorted(inverses) if isinstance(p, URIRef))
        for chain in graph.objects(term, OWL.propertyChainAxiom):
            steps = [f"inverse of {reference(graph.value(p, OWL.inverseOf))}"
                     if isinstance(p, BNode) else reference(p) for p in graph.items(chain)]
            result.append("property chain: " + " / ".join(steps))
        result.extend(f"subproperty of {reference(p)}" for p in sorted(graph.objects(term, RDFS.subPropertyOf)))
        for constraint in shapes.subjects(SH.path, term):
            shape = shapes.value(predicate=SH.property, object=constraint)
            target = reference(shapes.value(shape, SH.targetClass))
            minimum = shapes.value(constraint, SH.minCount)
            maximum = shapes.value(constraint, SH.maxCount)
            if minimum is not None:
                result.append(f"{target}: minCount {minimum}")
            if maximum is not None:
                result.append(f"{target}: maxCount {maximum}")
        return result

    def properties(kind):
        return [{
            **describe(term), "domain": reference(graph.value(term, RDFS.domain)),
            "range": reference(graph.value(term, RDFS.range)),
            "source": str(graph.value(term, DCTERMS.source)), "characteristics": characteristics(term),
        } for term in terms(kind)]

    alignment_rows = []
    for predicate in [OWL.equivalentClass, OWL.equivalentProperty, RDFS.subClassOf,
                      RDFS.subPropertyOf, SKOS.closeMatch]:
        for ours, theirs in graph.subject_objects(predicate):
            if isinstance(ours, URIRef) and ours.startswith(TG) and not theirs.startswith(TG) and theirs != OWL.Thing:
                alignment_rows.append((reference(ours), reference(theirs), reference(predicate), "reused"))
    alignment_rows.extend([
        ("Chinese name", "rdfs:label@zh-TW / skos:prefLabel", "label", "reused"),
        ("Alternative name", "skos:altLabel", "label", "reused"),
        ("Species instance", "Wikidata item", "owl:sameAs", "reused"),
        ("Species instance", "TaiCOL taxon_id", "tg:taicolId", "reused"),
        ("tg:StreetTree / tg:CampusTree", None, "local inventory and campus classes", "added"),
        ("tg:Scene / tg:linkedTo", None, "iStaging scenes and hotspots", "added"),
        ("tg:occursIn", None, "species occurrence property chain", "added"),
        ("tg:DataIssue", None, "data issue hierarchy", "added"),
        ("tg:OriginStatus", None, "disjoint origin categories", "added"),
    ])
    result = {
        "classes": classes,
        "object_properties": properties(OWL.ObjectProperty),
        "data_properties": properties(OWL.DatatypeProperty),
        "rules": _rows(("id", "kind", "text", "example_fact"), _RULES),
        "alignments": _rows(("ours", "theirs", "relation", "reused_or_added"), sorted(alignment_rows)),
        "field_mapping": _rows(("source", "field", "maps_to"), _FIELD_MAPPING),
        "sources": _rows(("abbr", "what", "how"), _SOURCES),
    }
    result["counts"] = {key: len(result[key]) for key in (
        "classes", "object_properties", "data_properties", "rules", "alignments"
    )}
    return result


def write_summary() -> Path:
    path = _ROOT / "data/artifacts/ontology.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ontology_summary(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    write_summary()
