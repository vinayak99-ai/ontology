"""Checks that every public identifier used in the ontology exists in its source.

    SOURCES_DIR=/path/to/clones pytest tests/test_sources.py

SOURCES_DIR must contain clones named fibo, EthOn and DeFi-Ontology.
"""
import os
import re
from pathlib import Path

import pytest

from engine import load

SOURCES = os.environ.get("SOURCES_DIR")
pytestmark = pytest.mark.skipif(not SOURCES, reason="set SOURCES_DIR to check public identifiers")
FILES = {
    "fibo-own": "fibo/FND/OwnershipAndControl/Ownership.rdf", "fibo-cur": "fibo/FND/Accounting/CurrencyAmount.rdf",
    "fibo-fi": "fibo/FBC/FinancialInstruments/FinancialInstruments.rdf", "fibo-fund": "fibo/SEC/Funds/Funds.rdf",
    "tok": "DeFi-Ontology/Token-Ontology.owl", "defi": "DeFi-Ontology/DeFiApplications.owl",
    "ethon": "EthOn/EthOn.ttl", "erc20": "EthOn/ERC20/EthOn_ERC20.ttl",
}


def test_identifiers_exist():
    import rdflib
    from rdflib.namespace import OWL, RDF, RDFS

    onto, graphs, names = load("ontology"), {}, set()
    for c in onto["concepts"]:
        names |= {c["iri"]} if "iri" in c else set()
        names |= set(c.get("annotations", {}).get("skos:closeMatch", []))
    assert len(names) > 20
    for name in sorted(names):
        prefix, local = name.split(":", 1)
        iri = rdflib.URIRef(onto["prefixes"][prefix] + local)
        if prefix == "cmns-org":  # OMG Commons is imported by FIBO, not stored in it
            text = (Path(SOURCES) / "fibo/CAE/CorporateEvents/CorporateActions.rdf").read_text()
            assert f"&cmns-org;{local}" in text and onto["prefixes"][prefix] in text
            continue
        if prefix not in graphs:
            path = Path(SOURCES) / FILES[prefix]
            graphs[prefix] = rdflib.Graph().parse(path, format="xml" if path.suffix == ".rdf" else "turtle")
        assert (iri, RDF.type, OWL.Class) in graphs[prefix] or (iri, RDF.type, RDFS.Class) in graphs[prefix], name
