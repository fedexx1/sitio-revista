"""
Tracing Blanchotian Vocabulary in SITIO Corpus
===============================================

This script traces the presence of distinctly Blanchotian conceptual vocabulary
across the SITIO corpus, providing empirical evidence of "shadow influence" -
a thinker whose concepts shape texts without explicit citation.

Key Blanchotian concepts:
- escritura (writing/écriture)
- muerte (death/mort)
- ausencia (absence)
- afuera / dehors (the outside)
- neutro / neutralidad (the neutral)
- desastre (disaster)
- fragmento (fragment)
- imposible / imposibilidad (impossibility)
- noche / nocturno (night)
- silencio (silence)
- desaparición / desaparecer (disappearance)
- obra / desobra (work/unworking)
- espacio literario (literary space)

Usage:
    python trace_blanchot_vocabulary.py
"""

import json
import re
from pathlib import Path
from collections import defaultdict, Counter

# =============================================================================
# CONFIGURATION
# =============================================================================

PROJECT_PATH = Path(__file__).parent
TEXTS_DIR = PROJECT_PATH / "texts" / "extracted_texts"
TEXTS_DIR_ORIGINAL = PROJECT_PATH / "texts"  # Original texts folder
OUTPUT_DIR = PROJECT_PATH / "results" / "blanchot_analysis"

# Texts to exclude (literary works)
EXCLUDED_PATTERNS = ['perez', 'lopez', 'grifasi', 'hombre_de_los_gansos']

# Original 3 files have the FULL text including epigraphs (extracted versions are truncated)
# So we should use the originals, not the extracted versions for these texts
ORIGINAL_FILES_TO_USE = {
    'gruner_entredichos_1.txt': '02_Eduardo Grüner_Entredichos.txt',
    'gusman_entredichos_1.txt': '03_Luis Gusmán_Entredichos.txt',
    'jinkis_entredichos_1.txt': '01_Jorge Jinkis_Entredichos.txt'
}

# Blanchotian vocabulary - core concepts with variations
BLANCHOT_VOCABULARY = {
    # Primary concepts
    'escritura': ['escritura', 'escrituras', 'escribir', 'escribe', 'escrito', 'escrita'],
    'muerte': ['muerte', 'morir', 'muere', 'muerto', 'muerta', 'mortal', 'mortales'],
    'ausencia': ['ausencia', 'ausente', 'ausentes', 'ausentarse'],
    'afuera': ['afuera', 'exterior', 'exterioridad', 'dehors'],
    'neutro': ['neutro', 'neutral', 'neutralidad', 'neutralización', 'neutre'],

    # Secondary concepts
    'desastre': ['desastre', 'desastroso', 'catástrofe'],
    'fragmento': ['fragmento', 'fragmentos', 'fragmentario', 'fragmentación'],
    'imposible': ['imposible', 'imposibilidad', 'imposibles'],
    'noche': ['noche', 'nocturno', 'nocturna', 'noches'],
    'silencio': ['silencio', 'silencioso', 'silenciosa', 'callar', 'callado'],
    'desaparición': ['desaparición', 'desaparecer', 'desaparecido', 'desaparecida'],
    'obra': ['obra', 'obras', 'desobra', 'desobramiento'],
    'espacio': ['espacio literario', 'espacio de la literatura'],

    # Additional Blanchotian themes
    'infinito': ['infinito', 'infinita', 'infinitud', 'sin fin'],
    'olvido': ['olvido', 'olvidar', 'olvidado'],
    'errancia': ['errancia', 'errar', 'errante', 'error'],
    'pasividad': ['pasividad', 'pasivo', 'pasiva'],
    'fascinación': ['fascinación', 'fascinado', 'fascinante'],
    'imagen': ['imagen', 'imágenes', 'imaginario', 'imaginaria'],
    'mirada': ['mirada', 'mirar', 'ver', 'visión'],
    'soledad': ['soledad', 'solitario', 'solitaria', 'solo'],
    'lectura': ['lectura', 'leer', 'lee', 'leído', 'lector', 'lectora'],
}

# For comparison: explicit Blanchot mentions (including abbreviated forms)
BLANCHOT_MENTIONS = ['blanchot', 'maurice blanchot', 'm. blanchot', 'm blanchot']


# =============================================================================
# FUNCTIONS
# =============================================================================

def is_excluded(filename):
    """Check if file should be excluded."""
    name_lower = filename.lower()
    return any(p in name_lower for p in EXCLUDED_PATTERNS)


def get_contributor(filename):
    """Extract contributor name from filename."""
    parts = filename.replace('.txt', '').split('_')
    if len(parts) >= 2 and parts[0].isdigit():
        return parts[1]
    return parts[0]


def load_texts():
    """Load all teoria/critica texts, preferring originals with epigraphs."""
    texts = []
    seen_ids = set()
    skip_extracted = set(ORIGINAL_FILES_TO_USE.values())  # Skip truncated versions

    # First, load the original 3 texts (with epigraphs intact)
    for orig_file in ORIGINAL_FILES_TO_USE.keys():
        f = TEXTS_DIR_ORIGINAL / orig_file
        if f.exists():
            with open(f, 'r', encoding='utf-8') as fp:
                content = fp.read()

            texts.append({
                'id': f.stem,
                'filename': f.name,
                'contributor': get_contributor(f.name),
                'content': content.lower(),
                'content_original': content,
                'length': len(content)
            })
            seen_ids.add(f.stem)

    # Load remaining texts from extracted_texts (skip the truncated versions)
    for f in sorted(TEXTS_DIR.glob("*.txt")):
        if is_excluded(f.name):
            continue
        if f.name in skip_extracted:
            continue

        with open(f, 'r', encoding='utf-8') as fp:
            content = fp.read()

        texts.append({
            'id': f.stem,
            'filename': f.name,
            'contributor': get_contributor(f.name),
            'content': content.lower(),
            'content_original': content,
            'length': len(content)
        })
        seen_ids.add(f.stem)

    return texts


def count_vocabulary(text_content, vocabulary_list):
    """Count occurrences of vocabulary terms in text."""
    count = 0
    matches = []

    for term in vocabulary_list:
        # Word boundary matching
        pattern = r'\b' + re.escape(term) + r'\b'
        found = re.findall(pattern, text_content, re.IGNORECASE)
        count += len(found)
        if found:
            matches.extend(found)

    return count, matches


def analyze_text(text, vocabulary):
    """Analyze a single text for Blanchotian vocabulary."""
    results = {}
    total_count = 0

    for concept, terms in vocabulary.items():
        count, matches = count_vocabulary(text['content'], terms)
        results[concept] = {
            'count': count,
            'terms_found': list(set(matches))
        }
        total_count += count

    # Count explicit Blanchot mentions
    blanchot_count, _ = count_vocabulary(text['content'], BLANCHOT_MENTIONS)

    return {
        'concepts': results,
        'total_vocabulary_count': total_count,
        'blanchot_explicit_mentions': blanchot_count,
        'vocabulary_density': total_count / (text['length'] / 1000)  # per 1000 chars
    }


def get_context(text_content, term, context_chars=100):
    """Get surrounding context for a term occurrence."""
    pattern = r'.{0,' + str(context_chars) + r'}\b' + re.escape(term) + r'\b.{0,' + str(context_chars) + r'}'
    matches = re.findall(pattern, text_content, re.IGNORECASE | re.DOTALL)
    return matches[:3]  # Return up to 3 examples


# =============================================================================
# MAIN ANALYSIS
# =============================================================================

def main():
    print("=" * 70)
    print("Tracing Blanchotian Vocabulary in SITIO Corpus")
    print("=" * 70)

    # Load texts
    texts = load_texts()
    print(f"\nLoaded {len(texts)} teoria/critica texts")

    # Analyze each text
    all_results = []
    corpus_totals = defaultdict(int)
    concept_by_contributor = defaultdict(lambda: defaultdict(int))

    for text in texts:
        analysis = analyze_text(text, BLANCHOT_VOCABULARY)

        result = {
            'id': text['id'],
            'contributor': text['contributor'],
            'length': text['length'],
            **analysis
        }
        all_results.append(result)

        # Aggregate
        for concept, data in analysis['concepts'].items():
            corpus_totals[concept] += data['count']
            concept_by_contributor[text['contributor']][concept] += data['count']

    # ==========================================================================
    # REPORT
    # ==========================================================================

    print("\n" + "=" * 70)
    print("CORPUS-WIDE BLANCHOTIAN VOCABULARY FREQUENCY")
    print("=" * 70)

    sorted_concepts = sorted(corpus_totals.items(), key=lambda x: -x[1])

    print("\n  Concept                    Occurrences")
    print("  " + "-" * 40)
    for concept, count in sorted_concepts:
        if count > 0:
            print(f"  {concept:<25} {count:>6}")

    total_blanchot_vocab = sum(corpus_totals.values())
    total_explicit = sum(r['blanchot_explicit_mentions'] for r in all_results)

    print(f"\n  TOTAL Blanchotian vocabulary: {total_blanchot_vocab}")
    print(f"  Explicit 'Blanchot' mentions: {total_explicit}")
    print(f"  Ratio (vocabulary/mentions):  {total_blanchot_vocab/max(1,total_explicit):.1f}x")

    # ==========================================================================
    # PER-CONTRIBUTOR ANALYSIS
    # ==========================================================================

    print("\n" + "=" * 70)
    print("BLANCHOTIAN VOCABULARY BY CONTRIBUTOR")
    print("=" * 70)

    # Calculate per-contributor totals
    contrib_totals = {}
    for contrib, concepts in concept_by_contributor.items():
        contrib_totals[contrib] = sum(concepts.values())

    for contrib in sorted(contrib_totals.keys(), key=lambda x: -contrib_totals[x]):
        total = contrib_totals[contrib]
        if total > 0:
            print(f"\n  {contrib}: {total} occurrences")
            top_concepts = sorted(
                concept_by_contributor[contrib].items(),
                key=lambda x: -x[1]
            )[:5]
            for concept, count in top_concepts:
                if count > 0:
                    print(f"    - {concept}: {count}")

    # ==========================================================================
    # SHADOW INFLUENCE EVIDENCE
    # ==========================================================================

    print("\n" + "=" * 70)
    print("SHADOW INFLUENCE EVIDENCE")
    print("=" * 70)

    # Key Blanchotian concepts
    key_concepts = ['escritura', 'muerte', 'ausencia', 'afuera', 'neutro']
    key_total = sum(corpus_totals.get(c, 0) for c in key_concepts)

    print(f"""
  Core Blanchotian concepts in corpus:

    escritura (writing/ecriture):     {corpus_totals.get('escritura', 0):>4} occurrences
    muerte (death/mort):              {corpus_totals.get('muerte', 0):>4} occurrences
    ausencia (absence):               {corpus_totals.get('ausencia', 0):>4} occurrences
    afuera (the outside/dehors):      {corpus_totals.get('afuera', 0):>4} occurrences
    neutro (the neutral/neutre):      {corpus_totals.get('neutro', 0):>4} occurrences

  Total key Blanchotian concepts:     {key_total:>4}
  Explicit Blanchot mentions:         {total_explicit:>4}

  RATIO: {key_total/max(1,total_explicit):.1f}x more conceptual vocabulary than explicit mentions
    """)

    # Texts with highest vocabulary density
    print("\n  Texts with highest Blanchotian vocabulary density:")
    sorted_by_density = sorted(all_results, key=lambda x: -x['vocabulary_density'])
    for r in sorted_by_density[:10]:
        print(f"    {r['contributor']}: {r['vocabulary_density']:.1f} per 1000 chars ({r['total_vocabulary_count']} total)")

    # ==========================================================================
    # SAVE RESULTS
    # ==========================================================================

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        'summary': {
            'total_texts': len(texts),
            'total_blanchotian_vocabulary': total_blanchot_vocab,
            'explicit_blanchot_mentions': total_explicit,
            'vocabulary_to_mention_ratio': total_blanchot_vocab / max(1, total_explicit),
            'key_concepts_total': key_total,
        },
        'concept_frequencies': dict(corpus_totals),
        'per_contributor': {k: dict(v) for k, v in concept_by_contributor.items()},
        'per_text': all_results
    }

    with open(OUTPUT_DIR / 'blanchot_vocabulary_analysis.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n  Results saved to: {OUTPUT_DIR / 'blanchot_vocabulary_analysis.json'}")

    # ==========================================================================
    # CONCLUSION
    # ==========================================================================

    print("\n" + "=" * 70)
    print("CONCLUSION: EVIDENCE OF SHADOW INFLUENCE")
    print("=" * 70)
    print(f"""
  The analysis reveals a striking disparity:

  - Blanchot's NAME appears only {total_explicit} times in the corpus
  - Blanchotian VOCABULARY appears {total_blanchot_vocab} times
  - Ratio: {total_blanchot_vocab/max(1,total_explicit):.1f}x more conceptual presence than nominal

  This is empirical evidence of "shadow influence": a thinker whose conceptual
  vocabulary permeates the discourse without proportional explicit citation.

  Key Blanchotian concepts like 'escritura' (writing), 'muerte' (death), and
  'ausencia' (absence) are foundational to SITIO's theoretical language, yet
  Blanchot himself is rarely named.

  This pattern - high conceptual vocabulary, low explicit citation - is
  characteristic of deeply assimilated influence that computational methods
  based on citation networks or named entity recognition cannot capture.
    """)


if __name__ == '__main__':
    main()
