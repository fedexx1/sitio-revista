"""
Consistency Evaluator
=====================
Evaluates and compares baseline vs modified KG extraction approaches.
Generates metrics for scientific publication.

Usage:
    python consistency_evaluator.py
    python consistency_evaluator.py --text-id gruner_entredichos
    python consistency_evaluator.py --output results/consistency/report.json
"""

import json
import re
from pathlib import Path
from collections import Counter
from dataclasses import dataclass, asdict, field
from typing import Optional
import statistics

# =============================================================================
# CONFIGURATION
# =============================================================================

RESULTS_DIR = Path("results")
GROUND_TRUTH_DIR = Path("ground_truth")

# Predicate classification
GENERIC_PREDICATES = [
    "es", "es a", "es de", "tiene", "está", "produce",
    "se relaciona con", "menciona", "incluye", "contiene",
    "is", "has", "is a", "is of", "relates to"
]

INTELLECTUAL_PREDICATES = [
    "uses_as_theoretical_framework",
    "mobilizes_concept_from",
    "cites_as_canonical_example",
    "positions_against",
    "references",
    "quotes",
    "distinguishes_from",
    "influenced_by",
    "theoretically_influenced_by",
    "shares_position_with",
    "translates",
    "responds_to"
]

# Known person names for entity classification
KNOWN_PERSONS = [
    "blanchot", "nietzsche", "kafka", "joyce", "céline", "celine", "beckett",
    "faulkner", "borges", "valéry", "valery", "simónides", "simonides",
    "horacio", "horace", "pound", "grüner", "gruner", "gusmán", "gusman",
    "jinkis", "lacan", "freud", "heidegger", "derrida", "barthes", "foucault",
    "deleuze", "saussure", "eco", "poe", "darío", "dario", "echeverría",
    "echeverria", "ocampo", "cortázar", "cortazar", "arlt", "gombrowicz"
]


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class ExtractionMetrics:
    """Metrics for a single extraction result."""
    text_id: str
    approach: str

    # Entity metrics
    total_entities: int = 0
    person_entities: int = 0
    concept_entities: int = 0
    unique_entity_types: int = 0

    # Relation metrics
    total_relations: int = 0
    unique_predicates: int = 0
    predicate_distribution: dict = field(default_factory=dict)

    # Quality metrics
    generic_predicate_count: int = 0
    intellectual_predicate_count: int = 0
    generic_ratio: float = 0.0
    intellectual_ratio: float = 0.0

    # Ground truth metrics (if available)
    gt_entity_recall: Optional[float] = None
    gt_relation_pair_recall: Optional[float] = None
    gt_entities_found: int = 0
    gt_entities_expected: int = 0
    gt_pairs_found: int = 0
    gt_pairs_expected: int = 0


@dataclass
class ComparisonReport:
    """Comparison between baseline and modified extraction for one text."""
    text_id: str
    baseline: ExtractionMetrics
    modified: ExtractionMetrics

    # Comparison metrics
    entity_overlap_jaccard: float = 0.0
    relation_pair_overlap: float = 0.0
    predicate_divergence: float = 0.0  # How different are predicate distributions


@dataclass
class CorpusReport:
    """Aggregate statistics across all texts."""
    timestamp: str
    total_texts: int
    texts_with_both_approaches: int

    # Aggregate baseline metrics
    baseline_avg_entities: float = 0.0
    baseline_avg_relations: float = 0.0
    baseline_avg_predicates: float = 0.0
    baseline_avg_generic_ratio: float = 0.0
    baseline_avg_intellectual_ratio: float = 0.0

    # Aggregate modified metrics
    modified_avg_entities: float = 0.0
    modified_avg_relations: float = 0.0
    modified_avg_predicates: float = 0.0
    modified_avg_generic_ratio: float = 0.0
    modified_avg_intellectual_ratio: float = 0.0

    # Comparison aggregates
    avg_entity_overlap: float = 0.0
    avg_predicate_divergence: float = 0.0

    # Ground truth aggregates (if available)
    baseline_avg_entity_recall: Optional[float] = None
    baseline_avg_relation_recall: Optional[float] = None
    modified_avg_entity_recall: Optional[float] = None
    modified_avg_relation_recall: Optional[float] = None

    # Per-text details
    per_text: list = field(default_factory=list)


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def is_person_entity(entity: str) -> bool:
    """Check if entity is a person name."""
    entity_lower = entity.lower()
    return any(person in entity_lower for person in KNOWN_PERSONS)


def classify_predicate(predicate: str) -> str:
    """Classify predicate as generic, intellectual, or other."""
    pred_lower = predicate.lower()

    for gp in GENERIC_PREDICATES:
        if gp == pred_lower or pred_lower.startswith(gp + " "):
            return "generic"

    for ip in INTELLECTUAL_PREDICATES:
        if ip in pred_lower:
            return "intellectual"

    return "other"


def jaccard_similarity(set1: set, set2: set) -> float:
    """Calculate Jaccard similarity between two sets."""
    if not set1 and not set2:
        return 1.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


def predicate_distribution_divergence(dist1: dict, dist2: dict) -> float:
    """
    Calculate divergence between two predicate distributions.
    Uses normalized symmetric difference of predicate sets.
    """
    preds1 = set(dist1.keys())
    preds2 = set(dist2.keys())

    if not preds1 and not preds2:
        return 0.0

    symmetric_diff = len(preds1 ^ preds2)
    union = len(preds1 | preds2)

    return symmetric_diff / union if union > 0 else 0.0


# =============================================================================
# EVALUATION FUNCTIONS
# =============================================================================

def load_extraction(path: Path) -> Optional[dict]:
    """Load extraction result from JSON file."""
    if not path.exists():
        return None
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_ground_truth(text_id: str) -> Optional[dict]:
    """Load ground truth for a text if available."""
    # Try common naming patterns
    patterns = [
        f"{text_id}_known_relations.json",
        f"{text_id.split('_')[0]}_known_relations.json",  # Try first part
        "gruner_known_relations.json" if "gruner" in text_id.lower() else None,
    ]

    for pattern in patterns:
        if pattern:
            path = GROUND_TRUTH_DIR / pattern
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
    return None


def evaluate_extraction(
    result: dict,
    ground_truth: Optional[dict] = None
) -> ExtractionMetrics:
    """
    Compute metrics for a single extraction result.

    Args:
        result: Extraction result dictionary
        ground_truth: Optional ground truth for comparison

    Returns:
        ExtractionMetrics with computed values
    """
    text_id = result.get("text_id", result.get("source_file", "unknown"))
    approach = result.get("run_name", "unknown")

    entities = result.get("entities", [])
    relations = result.get("relations", [])

    # Entity metrics
    person_count = sum(1 for e in entities if is_person_entity(e))
    concept_count = len(entities) - person_count

    # Predicate distribution
    predicate_dist = Counter(r["predicate"] for r in relations)

    # Quality metrics
    generic_count = sum(
        count for pred, count in predicate_dist.items()
        if classify_predicate(pred) == "generic"
    )
    intellectual_count = sum(
        count for pred, count in predicate_dist.items()
        if classify_predicate(pred) == "intellectual"
    )

    total_rels = len(relations)
    generic_ratio = generic_count / total_rels if total_rels > 0 else 0.0
    intellectual_ratio = intellectual_count / total_rels if total_rels > 0 else 0.0

    metrics = ExtractionMetrics(
        text_id=text_id,
        approach=approach,
        total_entities=len(entities),
        person_entities=person_count,
        concept_entities=concept_count,
        unique_entity_types=len(set(entities)),
        total_relations=total_rels,
        unique_predicates=len(predicate_dist),
        predicate_distribution=dict(predicate_dist),
        generic_predicate_count=generic_count,
        intellectual_predicate_count=intellectual_count,
        generic_ratio=generic_ratio,
        intellectual_ratio=intellectual_ratio,
    )

    # Ground truth evaluation
    if ground_truth:
        # Expected entities
        expected_entities = set()
        for rel in ground_truth.get("known_relations", []):
            expected_entities.add(rel["subject"].lower())
            expected_entities.add(rel["object"].lower())

        # Extracted entities (lowercase for matching)
        extracted_entities = set(e.lower() for e in entities)

        # Entity recall (with partial matching)
        found_entities = 0
        for expected in expected_entities:
            if any(expected in ext or ext in expected for ext in extracted_entities):
                found_entities += 1

        metrics.gt_entities_found = found_entities
        metrics.gt_entities_expected = len(expected_entities)
        metrics.gt_entity_recall = (
            found_entities / len(expected_entities)
            if expected_entities else None
        )

        # Relation pair recall
        extracted_pairs = {
            (r["subject"].lower(), r["object"].lower())
            for r in relations
        }
        # Also include reversed pairs
        extracted_pairs_both = extracted_pairs | {(o, s) for s, o in extracted_pairs}

        expected_pairs = [
            (rel["subject"].lower(), rel["object"].lower())
            for rel in ground_truth.get("known_relations", [])
        ]

        found_pairs = 0
        for subj, obj in expected_pairs:
            if any(
                (subj in s or s in subj) and (obj in o or o in obj)
                for s, o in extracted_pairs_both
            ):
                found_pairs += 1

        metrics.gt_pairs_found = found_pairs
        metrics.gt_pairs_expected = len(expected_pairs)
        metrics.gt_relation_pair_recall = (
            found_pairs / len(expected_pairs)
            if expected_pairs else None
        )

    return metrics


def compare_approaches(
    baseline: dict,
    modified: dict,
    ground_truth: Optional[dict] = None
) -> ComparisonReport:
    """
    Compare baseline vs modified extraction for one text.

    Args:
        baseline: Baseline extraction result
        modified: Modified extraction result
        ground_truth: Optional ground truth

    Returns:
        ComparisonReport with comparison metrics
    """
    baseline_metrics = evaluate_extraction(baseline, ground_truth)
    modified_metrics = evaluate_extraction(modified, ground_truth)

    # Entity overlap (Jaccard)
    baseline_entities = set(e.lower() for e in baseline.get("entities", []))
    modified_entities = set(e.lower() for e in modified.get("entities", []))
    entity_overlap = jaccard_similarity(baseline_entities, modified_entities)

    # Relation pair overlap
    baseline_pairs = {
        (r["subject"].lower(), r["object"].lower())
        for r in baseline.get("relations", [])
    }
    modified_pairs = {
        (r["subject"].lower(), r["object"].lower())
        for r in modified.get("relations", [])
    }
    pair_overlap = jaccard_similarity(baseline_pairs, modified_pairs)

    # Predicate divergence
    pred_divergence = predicate_distribution_divergence(
        baseline_metrics.predicate_distribution,
        modified_metrics.predicate_distribution
    )

    return ComparisonReport(
        text_id=baseline_metrics.text_id,
        baseline=baseline_metrics,
        modified=modified_metrics,
        entity_overlap_jaccard=entity_overlap,
        relation_pair_overlap=pair_overlap,
        predicate_divergence=pred_divergence,
    )


def generate_corpus_report(
    baseline_dir: Path,
    modified_dir: Path,
    output_path: Optional[Path] = None
) -> CorpusReport:
    """
    Generate aggregate statistics across all texts.

    Args:
        baseline_dir: Directory containing baseline extractions
        modified_dir: Directory containing modified extractions
        output_path: Optional path to save JSON report

    Returns:
        CorpusReport with aggregate statistics
    """
    from datetime import datetime

    baseline_dir = Path(baseline_dir)
    modified_dir = Path(modified_dir)

    # Discover all extraction files
    baseline_files = {f.stem.replace("_baseline", ""): f for f in baseline_dir.glob("*_baseline.json")}
    modified_files = {f.stem.replace("_modified", ""): f for f in modified_dir.glob("*_modified.json")}

    # Also check for older naming convention
    for f in modified_dir.glob("*_modified_kggen.json"):
        key = f.stem.replace("_modified_kggen", "")
        if key not in modified_files:
            modified_files[key] = f

    all_text_ids = set(baseline_files.keys()) | set(modified_files.keys())

    print(f"\nFound {len(baseline_files)} baseline files")
    print(f"Found {len(modified_files)} modified files")
    print(f"Total unique text IDs: {len(all_text_ids)}")

    comparisons = []
    baseline_only = []
    modified_only = []

    for text_id in sorted(all_text_ids):
        baseline_path = baseline_files.get(text_id)
        modified_path = modified_files.get(text_id)

        ground_truth = load_ground_truth(text_id)

        if baseline_path and modified_path:
            baseline = load_extraction(baseline_path)
            modified = load_extraction(modified_path)
            if baseline and modified:
                comparison = compare_approaches(baseline, modified, ground_truth)
                comparisons.append(comparison)
                print(f"  [BOTH] {text_id}")
        elif baseline_path:
            baseline = load_extraction(baseline_path)
            if baseline:
                metrics = evaluate_extraction(baseline, ground_truth)
                baseline_only.append(metrics)
                print(f"  [BASE] {text_id}")
        elif modified_path:
            modified = load_extraction(modified_path)
            if modified:
                metrics = evaluate_extraction(modified, ground_truth)
                modified_only.append(metrics)
                print(f"  [MOD]  {text_id}")

    # Calculate aggregates
    def safe_mean(values):
        return statistics.mean(values) if values else 0.0

    def safe_stdev(values):
        return statistics.stdev(values) if len(values) > 1 else 0.0

    # Baseline aggregates (from comparisons + baseline_only)
    baseline_metrics = [c.baseline for c in comparisons] + baseline_only
    modified_metrics = [c.modified for c in comparisons] + modified_only

    report = CorpusReport(
        timestamp=datetime.now().isoformat(),
        total_texts=len(all_text_ids),
        texts_with_both_approaches=len(comparisons),

        # Baseline aggregates
        baseline_avg_entities=safe_mean([m.total_entities for m in baseline_metrics]),
        baseline_avg_relations=safe_mean([m.total_relations for m in baseline_metrics]),
        baseline_avg_predicates=safe_mean([m.unique_predicates for m in baseline_metrics]),
        baseline_avg_generic_ratio=safe_mean([m.generic_ratio for m in baseline_metrics]),
        baseline_avg_intellectual_ratio=safe_mean([m.intellectual_ratio for m in baseline_metrics]),

        # Modified aggregates
        modified_avg_entities=safe_mean([m.total_entities for m in modified_metrics]),
        modified_avg_relations=safe_mean([m.total_relations for m in modified_metrics]),
        modified_avg_predicates=safe_mean([m.unique_predicates for m in modified_metrics]),
        modified_avg_generic_ratio=safe_mean([m.generic_ratio for m in modified_metrics]),
        modified_avg_intellectual_ratio=safe_mean([m.intellectual_ratio for m in modified_metrics]),

        # Comparison aggregates
        avg_entity_overlap=safe_mean([c.entity_overlap_jaccard for c in comparisons]),
        avg_predicate_divergence=safe_mean([c.predicate_divergence for c in comparisons]),

        # Per-text details
        per_text=[asdict(c) for c in comparisons],
    )

    # Ground truth aggregates (if available)
    baseline_gt_recalls = [m.gt_entity_recall for m in baseline_metrics if m.gt_entity_recall is not None]
    modified_gt_recalls = [m.gt_entity_recall for m in modified_metrics if m.gt_entity_recall is not None]
    baseline_rel_recalls = [m.gt_relation_pair_recall for m in baseline_metrics if m.gt_relation_pair_recall is not None]
    modified_rel_recalls = [m.gt_relation_pair_recall for m in modified_metrics if m.gt_relation_pair_recall is not None]

    if baseline_gt_recalls:
        report.baseline_avg_entity_recall = safe_mean(baseline_gt_recalls)
    if modified_gt_recalls:
        report.modified_avg_entity_recall = safe_mean(modified_gt_recalls)
    if baseline_rel_recalls:
        report.baseline_avg_relation_recall = safe_mean(baseline_rel_recalls)
    if modified_rel_recalls:
        report.modified_avg_relation_recall = safe_mean(modified_rel_recalls)

    # Save if output path provided
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(asdict(report), f, indent=2, ensure_ascii=False)
        print(f"\nReport saved to: {output_path}")

    # Print summary
    print("\n" + "=" * 70)
    print("CORPUS EVALUATION SUMMARY")
    print("=" * 70)
    print(f"\nTexts evaluated: {report.total_texts}")
    print(f"Texts with both approaches: {report.texts_with_both_approaches}")

    print("\n--- BASELINE APPROACH ---")
    print(f"  Avg entities: {report.baseline_avg_entities:.1f}")
    print(f"  Avg relations: {report.baseline_avg_relations:.1f}")
    print(f"  Avg unique predicates: {report.baseline_avg_predicates:.1f}")
    print(f"  Avg generic ratio: {report.baseline_avg_generic_ratio:.2%}")
    print(f"  Avg intellectual ratio: {report.baseline_avg_intellectual_ratio:.2%}")
    if report.baseline_avg_entity_recall is not None:
        print(f"  Avg GT entity recall: {report.baseline_avg_entity_recall:.2%}")
    if report.baseline_avg_relation_recall is not None:
        print(f"  Avg GT relation recall: {report.baseline_avg_relation_recall:.2%}")

    print("\n--- MODIFIED APPROACH ---")
    print(f"  Avg entities: {report.modified_avg_entities:.1f}")
    print(f"  Avg relations: {report.modified_avg_relations:.1f}")
    print(f"  Avg unique predicates: {report.modified_avg_predicates:.1f}")
    print(f"  Avg generic ratio: {report.modified_avg_generic_ratio:.2%}")
    print(f"  Avg intellectual ratio: {report.modified_avg_intellectual_ratio:.2%}")
    if report.modified_avg_entity_recall is not None:
        print(f"  Avg GT entity recall: {report.modified_avg_entity_recall:.2%}")
    if report.modified_avg_relation_recall is not None:
        print(f"  Avg GT relation recall: {report.modified_avg_relation_recall:.2%}")

    print("\n--- APPROACH COMPARISON ---")
    print(f"  Avg entity overlap (Jaccard): {report.avg_entity_overlap:.2%}")
    print(f"  Avg predicate divergence: {report.avg_predicate_divergence:.2%}")

    return report


# =============================================================================
# CLI
# =============================================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Evaluate and compare KG extraction approaches"
    )

    parser.add_argument(
        "--baseline-dir",
        type=Path,
        default=RESULTS_DIR / "baseline",
        help="Directory with baseline extractions"
    )

    parser.add_argument(
        "--modified-dir",
        type=Path,
        default=RESULTS_DIR / "modified_kggen",
        help="Directory with modified extractions"
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=RESULTS_DIR / "consistency" / "corpus_report.json",
        help="Output path for JSON report"
    )

    parser.add_argument(
        "--text-id",
        type=str,
        help="Evaluate single text by ID"
    )

    args = parser.parse_args()

    if args.text_id:
        # Evaluate single text
        baseline_path = args.baseline_dir / f"{args.text_id}_baseline.json"
        modified_path = args.modified_dir / f"{args.text_id}_modified.json"

        if not baseline_path.exists():
            modified_path = args.modified_dir / f"{args.text_id}_modified_kggen.json"

        baseline = load_extraction(baseline_path)
        modified = load_extraction(modified_path)
        ground_truth = load_ground_truth(args.text_id)

        if baseline and modified:
            report = compare_approaches(baseline, modified, ground_truth)
            print(json.dumps(asdict(report), indent=2))
        elif baseline:
            metrics = evaluate_extraction(baseline, ground_truth)
            print(json.dumps(asdict(metrics), indent=2))
        elif modified:
            metrics = evaluate_extraction(modified, ground_truth)
            print(json.dumps(asdict(metrics), indent=2))
        else:
            print(f"No extractions found for text_id: {args.text_id}")
    else:
        # Generate full corpus report
        generate_corpus_report(
            baseline_dir=args.baseline_dir,
            modified_dir=args.modified_dir,
            output_path=args.output
        )


if __name__ == "__main__":
    main()
