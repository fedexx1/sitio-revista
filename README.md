# A Self-Theorizing Corpus: Computational Methods and Their Limits in Revista SITIO (1981-1987)

**Revista SITIO (1981-1987) — Digital Edition and Knowledge Graph Extraction**

## Overview

This repository contains the data, code, and results for our hybrid methodology combining **TEI encoding** with **LLM-based knowledge graph extraction** to analyze knowledge circulation in *Revista SITIO*, an Argentine literary criticism journal published during the dictatorship and democratic transition (1981-1987).

**Key findings:**
- TEI citation network: **374 nodes, 438 edges, 10 intellectual communities**
- LLM-based entity extraction: **89% recall** against manually annotated ground truth
- Demonstration of "shadow influence" — constitutive intellectual debts that resist computational capture

## Methodology

Our approach integrates two complementary layers:

| Layer | Method | What it captures |
|-------|--------|------------------|
| **TEI Encoding** | Manual XML annotation | Explicit citation structures |
| **KG Extraction** | KG-GEN + Gemini 2.0 Flash | Entities and conceptual vocabulary |

The methodology reveals a significant asymmetry: Maurice Blanchot appears marginally in the network (2 explicit mentions), yet his conceptual vocabulary (*escritura*, *ausencia*, *afuera*) permeates the corpus with 201 occurrences across contributors.

## Repository Structure

```
sitio_publication/
├── data/
│   ├── tei_xml/              # TEI-encoded digital edition (5 XML files)
│   ├── texts/                # Source articles (24 .txt files)
│   └── ground_truth/         # Manual annotations for evaluation
│
├── src/
│   ├── extraction/           # KG extraction pipeline
│   ├── analysis/             # TEI parsing, evaluation, Blanchot analysis
│   └── visualization/        # Network visualization generation
│
├── results/
│   ├── tei_network/          # Citation network analysis (374 nodes, 438 edges)
│   ├── kg_extraction/        # Per-article knowledge graphs (26 JSON files)
│   ├── blanchot_analysis/    # Vocabulary frequency analysis
│   └── evaluation/           # Extraction quality metrics
│
└── visualization/            # Interactive D3.js visualizations
    ├── sitio_knowledge_circulation_v2.html
    └── tei_network.html
```

## Data

### TEI Digital Edition (`data/tei_xml/`)

- `completo_1.xml` — Full TEI encoding of Issue 1 (1981)
- `listPerson.xml` — Person authority file (contributors + cited figures)
- `listBibl.xml` — Bibliographic references
- `listPlaces2.xml` — Place authority file
- `listEd2.xml` — Editorial metadata

### Source Texts (`data/texts/`)

24 articles from SITIO Issue 1, including:
- Crítica (literary criticism)
- Teoría (theoretical essays)
- Entredichos (editorial exchanges)

Excludes: cuentos (fiction), poemas (poetry), cartas (letters)

## Results

### TEI Network (`results/tei_network/`)

| Metric | Value |
|--------|-------|
| Nodes | 374 |
| Edges | 438 |
| Communities | 10 |
| SITIO contributors | 16 |
| Cited figures | 358 |

**Top cited figures:** Borges, Beckett, Valéry, Joyce, Baudelaire, Nietzsche, Kafka

### KG Extraction (`results/kg_extraction/`)

26 JSON files with per-article extractions containing:
- `entities`: Extracted persons, concepts, works
- `relations`: Subject-predicate-object triples
- `stats`: Extraction metrics

**Extraction method:** Modified KG-GEN with domain-specific prompts for intellectual history predicates.

### Blanchot Analysis (`results/blanchot_analysis/`)

Vocabulary frequency analysis demonstrating "shadow influence":

| Metric | Value |
|--------|-------|
| Explicit "Blanchot" mentions | 2 |
| Core Blanchotian vocabulary | 201 occurrences |
| Ratio | 100:1 |

Top concepts: *escritura* (114), *muerte* (51), *olvido* (46), *mirada* (48), *lectura* (76)

## Reproduction

### Pre-computed Results

All results reported in the paper are included in the `results/` directory. The visualizations in `visualization/` can be opened directly in a browser without running any code.

### Re-running the Scripts

The scripts in `src/` are provided for methodological transparency. To re-run them:

1. **Path adjustments required**: The scripts were developed in a different directory structure. You will need to update file paths within the scripts to match this repository's layout:
   - `texts/extracted_texts/` → `data/texts/`
   - `results/modified_kggen/` → `results/kg_extraction/`
   - `tei/` → `results/tei_network/`

2. **Requirements**:
   ```bash
   pip install kg-gen litellm networkx pandas lxml
   ```

3. **Environment**:
   ```bash
   export GEMINI_API_KEY=your_key_here
   ```

4. **KG-GEN fork**: The extraction uses a modified version of KG-GEN with domain-specific prompts in:
   - `src/kg_gen/steps/_1_get_entities.py` — Focus on authors, theorists, concepts
   - `src/kg_gen/steps/_2_get_relations.py` — 8 predicate types for intellectual history

## Visualizations

Open in browser:
- `visualization/sitio_knowledge_circulation_v2.html` — Knowledge circulation network
- `visualization/tei_network.html` — TEI citation network


