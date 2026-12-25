"""Apply curation edits from ai-gene-review METABOLIC_MODEL_ANALYSIS report to iRP911.

This v1.1 of iRP911 incorporates the only AM1-applicable edit from the
ai-gene-review GEM-UniProt alignment report (2026-02-03 → 2026-02-05):

    Add EC 5.4.99.63 (ethylmalonyl-CoA mutase) to the reaction
    catalyzed by META1_0180 (ecm). Reference: Good et al. 2015,
    PMID:25448820 — enzyme characterized post-2011 iRP911 publication.

CAVEAT: the input source (biosustain/memote-meta-models/optflux/models/
iRP911.xml.gz) is a STOICHIOMETRY-ONLY mirror that lacks the GPR rules,
gene IDs (META1_xxxx), and per-reaction EC annotations the original paper
supplementary file carries. So the EC stamp here is on the right reaction
(R_0035, the only reaction producing (2S)-methylsuccinyl-CoA from
(2R)-ethylmalonyl-CoA) but on a model whose other ~1000 reactions still
lack ECs. Anyone wanting the full annotation layer should re-source the
SBML from the PMC supplementary (currently PoW-gated) or from the Vorholt
lab directly.

Usage:
    uv run --with lxml python scripts/apply_irp911_v1.1_edits.py
"""
from pathlib import Path

from lxml import etree

SRC = Path("data/processed/models/iRP911/iRP911_original.xml")
OUT = Path("data/processed/models/iRP911/iRP911_v1.1.xml")

# Target reaction: catalyzed by ecm (META1_0180).
# In this stoichiometry-only mirror, the reaction is identified by its
# product/substrate signature, not by gene ID. R_0035 is the only reaction
# converting (2R)-ethylmalonyl-CoA → (2S)-methylsuccinyl-CoA.
TARGET_RXN_ID = "R_0035"

ECM_EC = "5.4.99.63"
ECM_NOTE = (
    f"Ethylmalonyl-CoA mutase (EC {ECM_EC}); GPR: META1_0180 (ecm). "
    f"EC added in iRP911 v1.1 (this revision) based on post-publication "
    f"characterization (Good et al. 2015, PMID:25448820). Original iRP911 "
    f"marks this enzyme as noEC."
)

SBML_NS = "http://www.sbml.org/sbml/level2"
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
BQBIOL_NS = "http://biomodels.net/biology-qualifiers/"
DCTERMS_NS = "http://purl.org/dc/terms/"
XHTML_NS = "http://www.w3.org/1999/xhtml"

NSMAP = {
    None: SBML_NS,
    "rdf": RDF_NS,
    "bqbiol": BQBIOL_NS,
    "dcterms": DCTERMS_NS,
}


def main() -> None:
    parser = etree.XMLParser(remove_blank_text=False)
    tree = etree.parse(str(SRC), parser)
    root = tree.getroot()

    # Find the model element + target reaction.
    model = root.find(f"{{{SBML_NS}}}model")
    if model is None:
        raise SystemExit("no <model> element found")

    # Stamp version on the model.
    model.set("id", "iRP911_v1_1")
    model.set("name", "iRP911 v1.1 (ecm EC stamped)")

    target = None
    for r in model.iter(f"{{{SBML_NS}}}reaction"):
        if r.get("id") == TARGET_RXN_ID:
            target = r
            break
    if target is None:
        raise SystemExit(f"target reaction {TARGET_RXN_ID} not found")

    # Add a human-readable <notes> block.
    notes = etree.SubElement(target, f"{{{SBML_NS}}}notes")
    body = etree.SubElement(notes, f"{{{XHTML_NS}}}body")
    p_ec = etree.SubElement(body, f"{{{XHTML_NS}}}p")
    p_ec.text = f"EC Number: {ECM_EC}"
    p_gene = etree.SubElement(body, f"{{{XHTML_NS}}}p")
    p_gene.text = "GENE_ASSOCIATION: META1_0180"
    p_note = etree.SubElement(body, f"{{{XHTML_NS}}}p")
    p_note.text = ECM_NOTE
    # Move notes to be the FIRST child of the reaction (SBML convention).
    target.insert(0, notes)

    # Add a MIRIAM RDF annotation linking to identifiers.org/ec-code and
    # NCBI gene META1_0180. COBRApy reads this via Reaction.annotation['ec-code'].
    ann = etree.SubElement(target, f"{{{SBML_NS}}}annotation")
    # SBML requires the annotation to follow notes; move it after notes.
    target.remove(ann)
    target.insert(1, ann)

    rdf = etree.SubElement(ann, f"{{{RDF_NS}}}RDF", nsmap={
        "rdf": RDF_NS,
        "bqbiol": BQBIOL_NS,
        "dcterms": DCTERMS_NS,
    })
    desc = etree.SubElement(rdf, f"{{{RDF_NS}}}Description")
    desc.set(f"{{{RDF_NS}}}about", "#R_0035_v1_1")

    is_q = etree.SubElement(desc, f"{{{BQBIOL_NS}}}is")
    bag1 = etree.SubElement(is_q, f"{{{RDF_NS}}}Bag")
    li1 = etree.SubElement(bag1, f"{{{RDF_NS}}}li")
    li1.set(f"{{{RDF_NS}}}resource", f"https://identifiers.org/ec-code/{ECM_EC}")

    enc_q = etree.SubElement(desc, f"{{{BQBIOL_NS}}}isEncodedBy")
    bag2 = etree.SubElement(enc_q, f"{{{RDF_NS}}}Bag")
    li2 = etree.SubElement(bag2, f"{{{RDF_NS}}}li")
    li2.set(f"{{{RDF_NS}}}resource", "https://identifiers.org/refseq:META1_0180")

    # Top-level model notes documenting the v1.1 revision.
    existing_notes = model.find(f"{{{SBML_NS}}}notes")
    if existing_notes is None:
        m_notes = etree.SubElement(model, f"{{{SBML_NS}}}notes")
        m_body = etree.SubElement(m_notes, f"{{{XHTML_NS}}}body")
        m_p = etree.SubElement(m_body, f"{{{XHTML_NS}}}p")
        m_p.text = (
            "iRP911 v1.1 — derived from biosustain/memote-meta-models mirror "
            "of Peyraud et al. 2011 (BMC Sys Bio 5:189). v1.1 edit (2026-06-19): "
            f"Added EC {ECM_EC} (ethylmalonyl-CoA mutase) to reaction "
            f"{TARGET_RXN_ID} with GPR META1_0180 (ecm), per ai-gene-review "
            "METABOLIC_MODEL_ANALYSIS report. Source GPR is missing in this "
            "mirror; the EC stamp is single-reaction-only."
        )
        # Move to first child of <model>.
        model.insert(0, m_notes)

    tree.write(
        str(OUT),
        xml_declaration=True,
        encoding="UTF-8",
        pretty_print=True,
    )
    print(f"wrote: {OUT}  ({OUT.stat().st_size} bytes)")

    # Confirm the edit is in the output.
    text = OUT.read_text()
    assert ECM_EC in text, "EC string missing from output"
    assert "META1_0180" in text, "gene ID missing from output"
    print(f"verified: EC {ECM_EC} + gene META1_0180 stamped on reaction {TARGET_RXN_ID}")


if __name__ == "__main__":
    main()
