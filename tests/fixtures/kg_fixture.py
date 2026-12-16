"""Small end-to-end knowledge graph built from the raw inventory fixtures."""
import json

SPECIES = [
    dict(taxon_id="t0046305", zh_label="榕樹", accepted_name="Ficus microcarpa", alt_labels=["正榕"],
         genus="Ficus", genus_zh="榕屬", family="Moraceae", family_zh="桑科", alien_type="native",
         flowering_months=[4, 5], uses_zh=["遮蔭"], forestry={"growth_name": "喬木", "flower_months": [3, 4],
                                                               "fruit_months": [6]},
         wiki_text="榕樹是桑科榕屬的常綠大喬木，具有氣生根。" * 30),
    dict(taxon_id="t0032733", zh_label="臺灣欒樹", accepted_name="Koelreuteria elegans subsp. formosana",
         rank="Subspecies", genus="Koelreuteria", genus_zh="欒樹屬", family="Sapindaceae", family_zh="無患子科",
         alien_type="native", is_endemic=True, flowering_months=[9, 10]),
    dict(taxon_id="t0010373", zh_label="茄苳", accepted_name="Bischofia javanica", genus="Bischofia",
         genus_zh="茄苳屬", family="Phyllanthaceae", family_zh="葉下珠科", alien_type="native"),
    dict(taxon_id="t0020001", zh_label="大王椰子", accepted_name="Roystonea regia", genus="Roystonea",
         family="Arecaceae", family_zh="棕櫚科", alien_type="cultured"),
    dict(taxon_id="t0020002", zh_label="印度紫檀", accepted_name="Pterocarpus indicus", genus="Pterocarpus",
         genus_zh="紫檀屬", family="Fabaceae", family_zh="豆科", alien_type="cultured",
         synonyms=["Pterocarpus indica"]),
    dict(taxon_id="t0020003", zh_label="水黃皮", accepted_name="Pongamia pinnata", genus="Pongamia",
         family="Fabaceae", family_zh="豆科", alien_type="native"),
]
MERGES = [
    dict(source="taipei", raw_name="榕樹", taxon_id="t0046305"),
    dict(source="taipei", raw_name="臺灣欒樹", taxon_id="t0032733"),
    dict(source="taipei", raw_name="茄苳", taxon_id="t0010373"),
    dict(source="newtaipei", raw_name="茄苳", taxon_id="t0010373"),
    dict(source="newtaipei", raw_name="水黃皮", taxon_id="t0020003"),
    dict(source="campus", raw_name="大王椰子", taxon_id="t0020001", method="sci", note="accepted",
         raw_sci="Roystonea regia (H. B. et K.) Cook."),
]


def make_kg(directory, raw):
    """Write species/merges/kg artifacts into ``directory`` and return the build statistics."""
    from treegraph.build import build
    (directory / "species.json").write_text(json.dumps(SPECIES, ensure_ascii=False))
    (directory / "merges.json").write_text(json.dumps(MERGES, ensure_ascii=False))
    return build(artifacts=directory, raw=raw)
