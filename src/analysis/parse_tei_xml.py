"""
TEI XML Parser
==============
Parse TEI XML files for person data and bibliography.

Usage:
    from parse_tei_xml import parse_list_person, parse_list_bibl

    persons = parse_list_person(Path("texts/xml/listPerson.xml"))
    bibls = parse_list_bibl(Path("texts/xml/listBibl.xml"))
"""

import xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional
import re

# TEI namespace
TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class TEIPerson:
    """A person from TEI listPerson."""
    xml_id: str
    surname: str
    forename: str
    full_name: str
    birth_date: Optional[str] = None
    birth_place: Optional[str] = None
    death_date: Optional[str] = None
    death_place: Optional[str] = None
    wikidata_uri: Optional[str] = None

    def to_dict(self):
        return asdict(self)


@dataclass
class TEIBibl:
    """A bibliographic entry from TEI listBibl."""
    xml_id: str
    author_ref: Optional[str]  # Reference to person xml:id
    author_name: str
    title: str
    date: Optional[str] = None
    wikidata_uri: Optional[str] = None

    def to_dict(self):
        return asdict(self)


# =============================================================================
# PARSING FUNCTIONS
# =============================================================================

def parse_list_person(xml_path: Path) -> list[TEIPerson]:
    """
    Parse TEI listPerson.xml file.

    Args:
        xml_path: Path to listPerson.xml

    Returns:
        List of TEIPerson objects
    """
    xml_path = Path(xml_path)
    if not xml_path.exists():
        raise FileNotFoundError(f"listPerson.xml not found: {xml_path}")

    tree = ET.parse(xml_path)
    root = tree.getroot()

    persons = []

    # Handle both namespaced and non-namespaced XML
    person_elements = root.findall(".//tei:person", TEI_NS)
    if not person_elements:
        person_elements = root.findall(".//person")

    for person in person_elements:
        # Get xml:id
        xml_id = person.get("{http://www.w3.org/XML/1998/namespace}id") or person.get("xml:id") or ""

        # Get name components
        pers_name = person.find("tei:persName", TEI_NS)
        if pers_name is None:
            pers_name = person.find("persName")

        surname = ""
        forename = ""
        if pers_name is not None:
            surname_el = pers_name.find("tei:surname", TEI_NS) or pers_name.find("surname")
            forename_el = pers_name.find("tei:forename", TEI_NS) or pers_name.find("forename")
            if surname_el is not None and surname_el.text:
                surname = surname_el.text.strip()
            if forename_el is not None and forename_el.text:
                forename = forename_el.text.strip()

        full_name = f"{forename} {surname}".strip() if forename or surname else xml_id

        # Get birth info
        birth_date = None
        birth_place = None
        birth = person.find("tei:birth", TEI_NS) or person.find("birth")
        if birth is not None:
            birth_date_el = birth.find("tei:date", TEI_NS) or birth.find("date")
            if birth_date_el is not None:
                birth_date = birth_date_el.get("when") or birth_date_el.text
            birth_place_el = birth.find("tei:placeName", TEI_NS) or birth.find("placeName")
            if birth_place_el is not None and birth_place_el.text:
                birth_place = birth_place_el.text.strip()

        # Get death info
        death_date = None
        death_place = None
        death = person.find("tei:death", TEI_NS) or person.find("death")
        if death is not None:
            death_date_el = death.find("tei:date", TEI_NS) or death.find("date")
            if death_date_el is not None:
                death_date = death_date_el.get("when") or death_date_el.text
            death_place_el = death.find("tei:placeName", TEI_NS) or death.find("placeName")
            if death_place_el is not None and death_place_el.text:
                death_place = death_place_el.text.strip()

        # Get Wikidata URI
        wikidata_uri = None
        idno = person.find("tei:idno[@subtype='wikidata']", TEI_NS)
        if idno is None:
            idno = person.find("idno[@subtype='wikidata']")
        if idno is not None and idno.text:
            wikidata_uri = idno.text.strip()

        persons.append(TEIPerson(
            xml_id=xml_id,
            surname=surname,
            forename=forename,
            full_name=full_name,
            birth_date=birth_date,
            birth_place=birth_place,
            death_date=death_date,
            death_place=death_place,
            wikidata_uri=wikidata_uri,
        ))

    return persons


def parse_list_bibl(xml_path: Path) -> list[TEIBibl]:
    """
    Parse TEI listBibl.xml file.

    Args:
        xml_path: Path to listBibl.xml

    Returns:
        List of TEIBibl objects
    """
    xml_path = Path(xml_path)
    if not xml_path.exists():
        raise FileNotFoundError(f"listBibl.xml not found: {xml_path}")

    tree = ET.parse(xml_path)
    root = tree.getroot()

    bibls = []

    bibl_elements = root.findall(".//tei:bibl", TEI_NS)
    if not bibl_elements:
        bibl_elements = root.findall(".//bibl")

    for bibl in bibl_elements:
        xml_id = bibl.get("{http://www.w3.org/XML/1998/namespace}id") or bibl.get("xml:id") or ""

        # Get author
        author_el = bibl.find("tei:author", TEI_NS) or bibl.find("author")
        author_ref = None
        author_name = ""
        if author_el is not None:
            author_ref = author_el.get("ref", "").lstrip("#") or None
            author_name = author_el.text.strip() if author_el.text else ""

        # Get title
        title_el = bibl.find("tei:title", TEI_NS) or bibl.find("title")
        title = title_el.text.strip() if title_el is not None and title_el.text else ""

        # Get date
        date_el = bibl.find("tei:date", TEI_NS) or bibl.find("date")
        date = None
        if date_el is not None:
            date = date_el.get("when") or date_el.get("from") or date_el.text

        # Get Wikidata URI
        wikidata_uri = None
        idno = bibl.find("tei:idno[@subtype='wikidata']", TEI_NS)
        if idno is None:
            idno = bibl.find("idno[@subtype='wikidata']")
        if idno is not None and idno.text:
            wikidata_uri = idno.text.strip()

        bibls.append(TEIBibl(
            xml_id=xml_id,
            author_ref=author_ref,
            author_name=author_name,
            title=title,
            date=date,
            wikidata_uri=wikidata_uri,
        ))

    return bibls


def extract_citations_from_html(html_path: Path) -> tuple[list[dict], list[dict]]:
    """
    Extract citation network from pre-generated HTML visualization.

    This is a fallback when direct citation data isn't available in XML.
    The HTML contains vis.js DataSet declarations.

    Args:
        html_path: Path to network_visualization.html

    Returns:
        tuple: (nodes_list, edges_list)
    """
    import json
    import re

    html_path = Path(html_path)
    if not html_path.exists():
        raise FileNotFoundError(f"HTML visualization not found: {html_path}")

    with open(html_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extract nodes
    nodes_match = re.search(r'nodes = new vis\.DataSet\((\[.*?\])\);', content, re.DOTALL)
    if not nodes_match:
        raise ValueError("Could not find nodes DataSet in HTML file")
    nodes = json.loads(nodes_match.group(1))

    # Extract edges
    edges_match = re.search(r'edges = new vis\.DataSet\((\[.*?\])\);', content, re.DOTALL)
    if not edges_match:
        raise ValueError("Could not find edges DataSet in HTML file")
    edges = json.loads(edges_match.group(1))

    return nodes, edges


def persons_to_graph_nodes(persons: list[TEIPerson]) -> list[dict]:
    """
    Convert TEI persons to graph node format.

    Args:
        persons: List of TEIPerson objects

    Returns:
        List of node dictionaries for visualization
    """
    # SITIO authors (special highlighting)
    sitio_authors = {
        "jorge_jinkis", "eduardo_gruner", "luis_gusman",
        "ramon_alcalde", "mario_levin", "luis_thonis"
    }

    nodes = []
    for p in persons:
        node_type = "Author" if p.xml_id in sitio_authors else "Cited"
        nodes.append({
            "id": p.xml_id,
            "label": p.full_name,
            "type": node_type,
            "layer": "tei",
            "wikidata": p.wikidata_uri,
            "birth": p.birth_date,
            "death": p.death_date,
        })

    return nodes


def create_person_name_index(persons: list[TEIPerson]) -> dict[str, str]:
    """
    Create an index mapping various name forms to xml:id.

    Useful for fuzzy matching between KG-extracted names and TEI persons.

    Args:
        persons: List of TEIPerson objects

    Returns:
        Dictionary mapping name variants to xml:id
    """
    index = {}

    for p in persons:
        # Map xml_id itself
        index[p.xml_id.lower()] = p.xml_id

        # Map full name
        if p.full_name:
            index[p.full_name.lower()] = p.xml_id

        # Map surname only
        if p.surname:
            index[p.surname.lower()] = p.xml_id

        # Map forename + surname variants
        if p.forename and p.surname:
            index[f"{p.forename} {p.surname}".lower()] = p.xml_id
            index[f"{p.surname}, {p.forename}".lower()] = p.xml_id

        # Map without accents (approximate)
        name_no_accents = p.full_name.lower()
        for old, new in [("é", "e"), ("ü", "u"), ("á", "a"), ("í", "i"), ("ó", "o"), ("ñ", "n")]:
            name_no_accents = name_no_accents.replace(old, new)
        if name_no_accents != p.full_name.lower():
            index[name_no_accents] = p.xml_id

    return index


# =============================================================================
# CLI
# =============================================================================

def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Parse TEI XML files")
    parser.add_argument("--persons", type=Path, default=Path("texts/xml/listPerson.xml"))
    parser.add_argument("--bibl", type=Path, default=Path("texts/xml/listBibl.xml"))
    parser.add_argument("--output", type=Path, help="Output JSON file")

    args = parser.parse_args()

    print("Parsing TEI XML files...\n")

    # Parse persons
    if args.persons.exists():
        persons = parse_list_person(args.persons)
        print(f"Persons: {len(persons)}")
        for p in persons[:5]:
            print(f"  - {p.xml_id}: {p.full_name}")
            if p.wikidata_uri:
                print(f"    Wikidata: {p.wikidata_uri}")
        if len(persons) > 5:
            print(f"  ... and {len(persons) - 5} more")

    # Parse bibliography
    if args.bibl.exists():
        bibls = parse_list_bibl(args.bibl)
        print(f"\nBibliography: {len(bibls)}")
        for b in bibls[:5]:
            print(f"  - {b.xml_id}: {b.title[:50]}...")
        if len(bibls) > 5:
            print(f"  ... and {len(bibls) - 5} more")

    # Output to JSON if requested
    if args.output:
        data = {
            "persons": [p.to_dict() for p in persons] if args.persons.exists() else [],
            "bibliography": [b.to_dict() for b in bibls] if args.bibl.exists() else [],
        }
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"\nSaved to: {args.output}")


if __name__ == "__main__":
    main()
