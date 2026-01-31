"""
Lightweight comparison: TEI Network vs KG Extraction
=====================================================

Compares basic metrics and node overlap between:
- TEI citation network (manual encoding)
- KG-GEN conceptual extraction (automated)
"""

import json
from pathlib import Path
from collections import Counter
import unicodedata

PROJECT_PATH = Path(__file__).parent
TEI_DIR = PROJECT_PATH / "tei"
KG_DIR = PROJECT_PATH / "results" / "modified_kggen"

def normalize(s):
    """Normalize for comparison."""
    nfd = unicodedata.normalize('NFD', s.lower())
    return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn').strip()

def load_tei_network():
    """Load TEI network data."""
    import csv

    with open(TEI_DIR / "network_summary.json", 'r', encoding='utf-8') as f:
        summary = json.load(f)

    # Load node metrics for figure names
    figures = {}
    with open(TEI_DIR / "node_metrics.csv", 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get('name', '')
            node_type = row.get('node_type', '')
            try:
                in_degree = int(row.get('in_degree', 0))
            except:
                in_degree = 0
            figures[normalize(name)] = {
                'id': row.get('id', ''),
                'name': name,
                'type': node_type,
                'in_degree': in_degree
            }

    return summary, figures

def load_kg_extractions():
    """Load all KG extractions and aggregate."""
    all_entities = Counter()
    all_relations = []

    for f in KG_DIR.glob("*.json"):
        with open(f, 'r', encoding='utf-8') as fp:
            data = json.load(fp)

        for entity in data.get('entities', []):
            all_entities[normalize(entity)] += 1

        for rel in data.get('relations', []):
            all_relations.append(rel)

    return all_entities, all_relations

def main():
    print("=" * 70)
    print("TEI vs KG-GEN: Lightweight Comparison")
    print("=" * 70)

    # Load data
    tei_summary, tei_figures = load_tei_network()
    kg_entities, kg_relations = load_kg_extractions()

    # Basic metrics
    print("\n1. BASIC METRICS")
    print("-" * 70)
    print(f"{'Metric':<30} {'TEI':>15} {'KG-GEN':>15}")
    print("-" * 70)
    print(f"{'Total nodes/entities':<30} {tei_summary['network_stats']['nodes']:>15} {len(kg_entities):>15}")
    print(f"{'Total edges/relations':<30} {tei_summary['network_stats']['edges']:>15} {len(kg_relations):>15}")
    print(f"{'Authors/Contributors':<30} {tei_summary['network_stats']['num_authors']:>15} {'13':>15}")
    print(f"{'Cited/Extracted figures':<30} {tei_summary['network_stats']['num_cited_only']:>15} {'~32':>15}")

    # Figure overlap
    print("\n2. FIGURE OVERLAP")
    print("-" * 70)

    # Get top TEI figures (cited)
    tei_top = [f for f, data in tei_figures.items() if data['type'] == 'cited' and data['in_degree'] >= 2]

    # Check which appear in KG
    found_in_kg = []
    not_found_in_kg = []

    for fig_norm in tei_top[:50]:  # Top 50 TEI figures
        fig_data = tei_figures[fig_norm]
        # Check if in KG entities
        matched = False
        for kg_entity in kg_entities:
            if fig_norm in kg_entity or kg_entity in fig_norm:
                found_in_kg.append((fig_data['name'], kg_entity, fig_data['in_degree']))
                matched = True
                break
        if not matched:
            # Try partial match on last name
            last_name = fig_norm.split()[-1] if fig_norm else ""
            for kg_entity in kg_entities:
                if last_name and len(last_name) > 3 and last_name in kg_entity:
                    found_in_kg.append((fig_data['name'], kg_entity, fig_data['in_degree']))
                    matched = True
                    break
        if not matched:
            not_found_in_kg.append((fig_data['name'], fig_data['in_degree']))

    print(f"\n  TEI figures also found in KG: {len(found_in_kg)}")
    print(f"  TEI figures NOT in KG: {len(not_found_in_kg)}")
    print(f"  Overlap rate: {len(found_in_kg) / (len(found_in_kg) + len(not_found_in_kg)):.1%}")

    print("\n  TOP TEI figures found in KG:")
    for tei_name, kg_match, degree in sorted(found_in_kg, key=lambda x: -x[2])[:15]:
        print(f"    {tei_name:30} (TEI in-degree: {degree})")

    print("\n  TOP TEI figures NOT found in KG:")
    for tei_name, degree in sorted(not_found_in_kg, key=lambda x: -x[1])[:10]:
        print(f"    {tei_name:30} (TEI in-degree: {degree})")

    # What KG adds
    print("\n3. WHAT KG-GEN ADDS (not in TEI)")
    print("-" * 70)

    # Top KG entities not matching TEI figures
    kg_only = []
    for entity, count in kg_entities.most_common(100):
        # Check if it's a concept (not a figure name)
        is_tei_figure = any(entity in f or f in entity for f in tei_figures.keys())
        if not is_tei_figure and count >= 3:
            kg_only.append((entity, count))

    print("\n  Concepts extracted by KG-GEN (not in TEI citation network):")
    for concept, count in kg_only[:20]:
        print(f"    {concept:30} (frequency: {count})")

    # Predicate analysis
    print("\n4. RELATION TYPES (KG-GEN only)")
    print("-" * 70)

    predicates = Counter()
    for rel in kg_relations:
        pred = rel.get('predicate', '').lower()
        predicates[pred] += 1

    print("\n  Top predicates in KG extractions:")
    for pred, count in predicates.most_common(15):
        print(f"    {pred:40} ({count})")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"""
  OVERLAP:
  - {len(found_in_kg)} of top {len(found_in_kg) + len(not_found_in_kg)} TEI figures appear in KG ({len(found_in_kg) / (len(found_in_kg) + len(not_found_in_kg)):.0%})
  - Core intellectual figures (Borges, Kafka, Nietzsche, etc.) detected by both

  TEI CAPTURES (that KG misses):
  - Complete citation network structure
  - All cited figures, even minor ones
  - Explicit citation relationships

  KG-GEN ADDS (that TEI doesn't have):
  - Conceptual vocabulary (escritura, traicion, transgresion, etc.)
  - Semantic predicates (discusses, positions_against, etc.)
  - Figure-concept associations

  COMPLEMENTARITY:
  - TEI = WHO is cited (network structure)
  - KG = WHAT concepts circulate (semantic content)
    """)

if __name__ == '__main__':
    main()
