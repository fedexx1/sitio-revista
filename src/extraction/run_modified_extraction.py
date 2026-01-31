"""
Modified KG-GEN Extraction
==========================
Run extraction with modified KG-GEN prompts (forked version with domain-specific prompts).

This script uses a forked version of KG-GEN that has modified prompts in:
- src/kg_gen/steps/_1_get_entities.py - Focus on authors, theorists, concepts
- src/kg_gen/steps/_2_get_relations.py - 8 specific predicate types for intellectual history

Usage:
    python run_modified_extraction.py --text texts/gruner_entredichos_1.txt
    python run_modified_extraction.py --text texts/extracted_texts/01_Jorge\ Jinkis_Entredichos.txt
    python run_modified_extraction.py --all  # Process all texts
"""

import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv(Path(__file__).parent.parent.parent / ".env")

from kg_gen import KGGen

# =============================================================================
# CONFIGURATION
# =============================================================================

MODEL = "anthropic/claude-sonnet-4-20250514"
RESULTS_DIR = Path("results") / "modified_kggen"


# =============================================================================
# EXTRACTION FUNCTIONS
# =============================================================================

def init_kg_gen() -> KGGen:
    """Initialize KGGen with model configuration."""
    return KGGen(
        model=MODEL,
        temperature=0.0,  # Deterministic for reproducibility
    )


def extract_single_text(
    text_path: Path,
    output_dir: Optional[Path] = None,
    text_id: Optional[str] = None,
    save: bool = True
) -> dict:
    """
    Extract knowledge graph from a single text using modified KG-GEN.

    Args:
        text_path: Path to the text file
        output_dir: Directory to save results (default: results/modified_kggen)
        text_id: Normalized text ID for output filename (default: derived from text_path)
        save: Whether to save results to file

    Returns:
        Extraction result dictionary
    """
    text_path = Path(text_path)
    output_dir = output_dir or RESULTS_DIR
    text_id = text_id or text_path.stem

    # Read text
    with open(text_path, 'r', encoding='utf-8') as f:
        text = f.read()

    print(f"\n{'=' * 60}")
    print(f"MODIFIED KG-GEN EXTRACTION")
    print(f"{'=' * 60}")
    print(f"  File: {text_path.name}")
    print(f"  Text ID: {text_id}")
    print(f"  Text length: {len(text)} chars")
    print(f"{'=' * 60}")

    # Initialize KG-GEN
    kg = init_kg_gen()

    # Run extraction
    print("\nExtracting (this may take a minute)...")
    graph = kg.generate(input_data=text)

    # Convert to serializable format
    result = {
        "source_file": text_path.name,
        "text_id": text_id,
        "run_name": "modified_kggen",
        "timestamp": datetime.now().isoformat(),
        "extraction_method": "kg-gen with modified prompts",
        "text_length": len(text),
        "entities": list(graph.entities),
        "edges": list(graph.edges),
        "relations": [
            {"subject": s, "predicate": p, "object": o}
            for s, p, o in graph.relations
        ],
        "stats": {
            "num_entities": len(graph.entities),
            "num_edge_types": len(graph.edges),
            "num_relations": len(graph.relations),
        }
    }

    # Print summary
    print(f"\nResults:")
    print(f"  Entities: {result['stats']['num_entities']}")
    print(f"  Edge types: {result['stats']['num_edge_types']}")
    print(f"  Relations: {result['stats']['num_relations']}")

    print(f"\nSample entities (first 15):")
    for e in sorted(result['entities'])[:15]:
        print(f"  - {e}")
    if len(result['entities']) > 15:
        print(f"  ... and {len(result['entities']) - 15} more")

    print(f"\nSample relations (first 10):")
    for rel in result["relations"][:10]:
        print(f"  ({rel['subject']}, {rel['predicate']}, {rel['object']})")

    # Predicate distribution
    predicate_counts = {}
    for rel in result["relations"]:
        p = rel["predicate"]
        predicate_counts[p] = predicate_counts.get(p, 0) + 1

    print(f"\nPredicate distribution:")
    for pred, count in sorted(predicate_counts.items(), key=lambda x: -x[1])[:10]:
        print(f"  {pred}: {count}")

    # Check for target predicates
    target_predicates = [
        "uses_as_theoretical_framework",
        "mobilizes_concept_from",
        "cites_as_canonical_example",
        "positions_against",
        "references",
        "quotes",
        "distinguishes_from",
    ]

    print(f"\nTarget predicates found:")
    for tp in target_predicates:
        count = sum(1 for r in result['relations'] if tp.lower() in r['predicate'].lower())
        status = "+" if count > 0 else "-"
        print(f"  [{status}] {tp}: {count}")

    # Save if requested
    if save:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{text_id}_modified.json"

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        print(f"\nSaved: {output_path}")

    return result


def process_all_texts():
    """Process all texts from texts/ and texts/extracted_texts/."""
    from batch_pipeline import discover_all_texts

    texts = discover_all_texts()
    print(f"\nDiscovered {len(texts)} texts to process")

    results = []
    for i, text_meta in enumerate(texts, 1):
        print(f"\n[{i}/{len(texts)}] Processing {text_meta.text_id}")
        try:
            result = extract_single_text(
                text_path=text_meta.source_path,
                text_id=text_meta.text_id
            )
            results.append(result)
        except Exception as e:
            print(f"  ERROR: {e}")
            results.append({"text_id": text_meta.text_id, "error": str(e)})

    # Summary
    success = sum(1 for r in results if "error" not in r)
    print(f"\n{'=' * 60}")
    print(f"BATCH COMPLETE: {success}/{len(texts)} successful")
    print(f"{'=' * 60}")

    return results


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Run modified KG-GEN extraction on texts"
    )

    parser.add_argument(
        "--text",
        type=Path,
        help="Path to text file to process"
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=RESULTS_DIR,
        help="Output directory for results"
    )

    parser.add_argument(
        "--text-id",
        type=str,
        help="Custom text ID for output filename"
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all discovered texts"
    )

    args = parser.parse_args()

    if args.all:
        process_all_texts()
    elif args.text:
        if not args.text.exists():
            print(f"ERROR: File not found: {args.text}")
            return 1
        extract_single_text(
            text_path=args.text,
            output_dir=args.output_dir,
            text_id=args.text_id
        )
    else:
        # Default: run on Gruner text (backwards compatibility)
        default_text = Path("texts/gruner_entredichos_1.txt")
        if default_text.exists():
            extract_single_text(text_path=default_text, text_id="gruner_entredichos")
        else:
            parser.print_help()


if __name__ == "__main__":
    main()
