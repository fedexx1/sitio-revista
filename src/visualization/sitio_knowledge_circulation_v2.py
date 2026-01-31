"""
SITIO Knowledge Circulation v2
==============================

Visualizes how SITIO contributors engage with intellectual figures and
what conceptual vocabulary they mobilize.

Key improvements over v1:
1. SITIO contributors are NODES (not just edge colors)
2. Only includes teoria/critica texts (excludes cuentos, poemas)
3. 3-level structure: SITIO contributor -> Cited figure -> Concept
4. Contributors distinguished by role (core editor, collaborator, translated)

This creates a CONNECTED graph where SITIO contributors serve as hubs
linking the intellectual figures they discuss.

Usage:
    python sitio_knowledge_circulation_v2.py
"""

import json
from pathlib import Path
from collections import defaultdict
import unicodedata

# =============================================================================
# CONFIGURATION
# =============================================================================

PROJECT_PATH = Path(__file__).parent
MODIFIED_DIR = PROJECT_PATH / "results" / "modified_kggen"
OUTPUT_DIR = PROJECT_PATH / "results" / "visualizations"

# Texts to EXCLUDE (cuento, poema, etc.)
EXCLUDED_PATTERNS = ['perez', 'lopez', 'grifasi', 'hombre_de_los_gansos']

# SITIO contributors by category
SITIO_CORE_EDITORS = {
    'gruner': 'Eduardo Grüner',
    'grüner': 'Eduardo Grüner',
    'jinkis': 'Jorge Jinkis',
    'gusman': 'Luis Gusmán',
    'gusmán': 'Luis Gusmán',
    'thonis': 'Luis Thonis',
    'levin': 'Mario Levin',
    'alcalde': 'Ramón Alcalde',
}

SITIO_COLLABORATORS = {
    'pezzoni': 'Enrique Pezzoni',
    'molloy': 'Sylvia Molloy',
    'barrenechea': 'Ana María Barrenechea',
    'chitarroni': 'Luis Chitarroni',
    'borre': 'Omar Borré',
    'borré': 'Omar Borré',
    'savino': 'Osvaldo Savino',
}

SITIO_TRANSLATED = {
    'berman': 'Antoine Berman',
    'bonitzer': 'Pascal Bonitzer',
    'traductores': 'Traductores (Ferdydurke)',
    'strauss': 'Leo Strauss',
    'leo strauss': 'Leo Strauss',
    'leo-strauss': 'Leo Strauss',
}

# Combine all
ALL_SITIO_CONTRIBUTORS = {**SITIO_CORE_EDITORS, **SITIO_COLLABORATORS, **SITIO_TRANSLATED}

# Intellectual figures
FIGURES = {
    'blanchot': 'Maurice Blanchot',
    'nietzsche': 'Friedrich Nietzsche',
    'lacan': 'Jacques Lacan',
    'neolacanismo': 'Jacques Lacan',  # Indirect reference
    'freud': 'Sigmund Freud',
    'foucault': 'Michel Foucault',
    'kafka': 'Franz Kafka',
    'joyce': 'James Joyce',
    'james joyce': 'James Joyce',
    'beckett': 'Samuel Beckett',
    'faulkner': 'William Faulkner',
    'borges': 'Jorge Luis Borges',
    'céline': 'Louis-Ferdinand Céline',
    'celine': 'Louis-Ferdinand Céline',
    'valéry': 'Paul Valéry',
    'valery': 'Paul Valéry',
    'pound': 'Ezra Pound',
    'mallarmé': 'Stéphane Mallarmé',
    'mallarme': 'Stéphane Mallarmé',
    'gombrowicz': 'Witold Gombrowicz',
    'w. gombrowicz': 'Witold Gombrowicz',
    'ferdydurke': 'Witold Gombrowicz',  # Novel title -> author
    'gide': 'André Gide',
    'joven gide': 'André Gide',
    'simónides': 'Simónides',
    'simonides': 'Simónides',
    'horacio': 'Horacio',
    'darío': 'Rubén Darío',
    'dario': 'Rubén Darío',
    'lugones': 'Leopoldo Lugones',
    'baudelaire': 'Charles Baudelaire',
    'bloy': 'Léon Bloy',
    'renan': 'Ernest Renan',
    'lutero': 'Martín Lutero',
    'strauss': 'Leo Strauss',
    'leo strauss': 'Leo Strauss',
    'leo-strauss': 'Leo Strauss',
    'm. blanchot': 'Maurice Blanchot',
    'grass': 'Günter Grass',
    'cabrera infante': 'Guillermo Cabrera Infante',
    'g. cabrera infante': 'Guillermo Cabrera Infante',
    'silvina ocampo': 'Silvina Ocampo',
    'ocampo': 'Silvina Ocampo',
    'echeverría': 'Esteban Echeverría',
    'echeverria': 'Esteban Echeverría',
    'xenofonte': 'Jenofonte',  # For Strauss references
    'xenophon': 'Jenofonte',
    'platón': 'Platón',
    'platon': 'Platón',
    'sócrates': 'Sócrates',
    'socrates': 'Sócrates',
}

# Concepts to exclude
EXCLUDE_CONCEPTS = {
    'eduardo grüner', 'jorge jinkis', 'luis gusmán', 'sylvia molloy',
    'sitio', 'revista', 'texto', 'autor', 'obra', 'libro', 'página',
    'cosa', 'algo', 'nada', 'todo', 'parte', 'forma', 'modo', 'manera',
    'vez', 'caso', 'hecho', 'punto', 'lugar', 'tiempo', 'momento',
    'año', 'años', 'día', 'días',
}

# Colors
COLORS = {
    'core_editor': '#e74c3c',      # Red
    'collaborator': '#3498db',      # Blue
    'translated': '#9b59b6',        # Purple
    'figure': '#2ecc71',            # Green
    'concept': '#f39c12',           # Orange
}


# =============================================================================
# DATA EXTRACTION
# =============================================================================

def normalize_text(s):
    """Remove accents and lowercase."""
    nfd = unicodedata.normalize('NFD', s)
    return ''.join(c for c in nfd if unicodedata.category(c) != 'Mn').lower()


def is_excluded_text(text_id):
    """Check if text should be excluded (cuento, poema, etc.)."""
    text_lower = text_id.lower()
    return any(pattern in text_lower for pattern in EXCLUDED_PATTERNS)


def get_contributor_info(text_id):
    """Extract contributor name and category from text_id."""
    parts = text_id.lower().split('_')
    raw_name = parts[1] if len(parts) > 1 and parts[0].isdigit() else parts[0]

    # Normalize
    raw_name_norm = normalize_text(raw_name)

    # Find in categories
    for key, name in SITIO_CORE_EDITORS.items():
        if normalize_text(key) in raw_name_norm or raw_name_norm in normalize_text(key):
            return name, 'core_editor'

    for key, name in SITIO_COLLABORATORS.items():
        if normalize_text(key) in raw_name_norm or raw_name_norm in normalize_text(key):
            return name, 'collaborator'

    for key, name in SITIO_TRANSLATED.items():
        if normalize_text(key) in raw_name_norm or raw_name_norm in normalize_text(key):
            return name, 'translated'

    return raw_name.title(), 'unknown'


def normalize_figure(name):
    """Normalize a figure name to canonical form."""
    name_lower = name.lower().strip()
    for key, canonical in FIGURES.items():
        if key in name_lower:
            return canonical
    return None


def extract_associations():
    """
    Extract SITIO contributor -> Figure -> Concept associations.

    Returns:
        - contributor_figures: {contributor: {figure: [predicates]}}
        - figure_concepts: {figure: {concept: [(predicate, contributor)]}}
    """
    contributor_figures = defaultdict(lambda: defaultdict(list))
    figure_concepts = defaultdict(lambda: defaultdict(list))
    contributor_info = {}

    for f in MODIFIED_DIR.glob('*.json'):
        text_id = f.stem.replace('_modified', '')

        # Skip excluded texts
        if is_excluded_text(text_id):
            continue

        with open(f, 'r', encoding='utf-8') as fp:
            data = json.load(fp)

        contributor, category = get_contributor_info(text_id)
        contributor_info[contributor] = category

        for rel in data.get('relations', []):
            subj = rel['subject']
            obj = rel['object']
            pred = rel['predicate']

            subj_lower = subj.lower()
            obj_lower = obj.lower()

            # Check for figure in subject or object
            figure_from_subj = normalize_figure(subj_lower)
            figure_from_obj = normalize_figure(obj_lower)

            if figure_from_subj:
                # Contributor discusses this figure
                contributor_figures[contributor][figure_from_subj].append(pred)

                # If object is a concept, associate it
                if not figure_from_obj and obj_lower not in EXCLUDE_CONCEPTS and len(obj) > 2:
                    figure_concepts[figure_from_subj][obj_lower].append((pred, contributor))

            if figure_from_obj:
                # Contributor discusses this figure
                contributor_figures[contributor][figure_from_obj].append(pred)

                # If subject is a concept, associate it
                if not figure_from_subj and subj_lower not in EXCLUDE_CONCEPTS and len(subj) > 2:
                    figure_concepts[figure_from_obj][subj_lower].append((pred, contributor))

    return contributor_figures, figure_concepts, contributor_info


# =============================================================================
# VISUALIZATION
# =============================================================================

def generate_html(contributor_figures, figure_concepts, contributor_info):
    """Generate D3.js visualization with 3-level structure."""

    nodes = []
    edges = []
    node_ids = set()

    # 1. Add SITIO contributor nodes
    for contributor, category in contributor_info.items():
        node_id = normalize_text(contributor).replace(' ', '_')
        if node_id not in node_ids:
            nodes.append({
                'id': node_id,
                'label': contributor,
                'type': 'contributor',
                'category': category,
                'figure_count': len(contributor_figures.get(contributor, {})),
            })
            node_ids.add(node_id)

    # 2. Add figure nodes and contributor->figure edges
    for contributor, figures in contributor_figures.items():
        contributor_id = normalize_text(contributor).replace(' ', '_')

        for figure, predicates in figures.items():
            figure_id = normalize_text(figure).replace(' ', '_')

            if figure_id not in node_ids:
                # Count how many contributors discuss this figure
                contributors_discussing = set()
                for c, figs in contributor_figures.items():
                    if figure in figs:
                        contributors_discussing.add(c)

                nodes.append({
                    'id': figure_id,
                    'label': figure,
                    'type': 'figure',
                    'contributor_count': len(contributors_discussing),
                })
                node_ids.add(figure_id)

            # Add edge: contributor -> figure
            edges.append({
                'source': contributor_id,
                'target': figure_id,
                'type': 'discusses',
                'predicate_count': len(predicates),
            })

    # 3. Add concept nodes and figure->concept edges (top concepts only)
    concept_scores = defaultdict(int)
    for figure, concepts in figure_concepts.items():
        for concept, assocs in concepts.items():
            concept_scores[concept] += len(assocs)

    # Keep top 80 concepts
    top_concepts = sorted(concept_scores.items(), key=lambda x: -x[1])[:80]
    top_concept_set = {c for c, _ in top_concepts}

    for figure, concepts in figure_concepts.items():
        figure_id = normalize_text(figure).replace(' ', '_')

        for concept, assocs in concepts.items():
            if concept not in top_concept_set:
                continue

            concept_id = concept.replace(' ', '_')

            if concept_id not in node_ids:
                # Count how many figures are associated with this concept
                figures_with_concept = sum(
                    1 for f, cs in figure_concepts.items() if concept in cs
                )

                nodes.append({
                    'id': concept_id,
                    'label': concept.title(),
                    'type': 'concept',
                    'figure_count': figures_with_concept,
                })
                node_ids.add(concept_id)

            # Add edge: figure -> concept
            # Get which contributors made this association
            contributors = list(set(a[1] for a in assocs))
            edges.append({
                'source': figure_id,
                'target': concept_id,
                'type': 'associated_with',
                'contributors': contributors,
            })

    # Count stats
    contributors = [n for n in nodes if n['type'] == 'contributor']
    figures = [n for n in nodes if n['type'] == 'figure']
    concepts = [n for n in nodes if n['type'] == 'concept']

    # Generate legend
    legend_items = f'''
        <div style="margin-bottom:15px;">
            <div style="font-weight:bold;margin-bottom:8px;">Node Types</div>
            <div style="display:flex;align-items:center;margin:4px 0;">
                <div style="width:20px;height:20px;background:{COLORS['core_editor']};margin-right:8px;border-radius:10px;"></div>
                <span>Core Editor ({len([c for c in contributors if c.get('category')=='core_editor'])})</span>
            </div>
            <div style="display:flex;align-items:center;margin:4px 0;">
                <div style="width:20px;height:20px;background:{COLORS['collaborator']};margin-right:8px;border-radius:10px;"></div>
                <span>Collaborator ({len([c for c in contributors if c.get('category')=='collaborator'])})</span>
            </div>
            <div style="display:flex;align-items:center;margin:4px 0;">
                <div style="width:20px;height:20px;background:{COLORS['translated']};margin-right:8px;border-radius:10px;"></div>
                <span>Translated ({len([c for c in contributors if c.get('category')=='translated'])})</span>
            </div>
            <div style="display:flex;align-items:center;margin:4px 0;">
                <div style="width:20px;height:20px;background:{COLORS['figure']};margin-right:8px;border-radius:10px;"></div>
                <span>Intellectual Figure ({len(figures)})</span>
            </div>
            <div style="display:flex;align-items:center;margin:4px 0;">
                <div style="width:16px;height:16px;background:{COLORS['concept']};margin-right:10px;border-radius:3px;"></div>
                <span>Concept ({len(concepts)})</span>
            </div>
        </div>
    '''

    html = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>SITIO Knowledge Circulation v2</title>
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            margin: 0;
            background: #1a1a2e;
            color: #eee;
        }}
        #container {{
            display: flex;
            height: 100vh;
        }}
        #graph {{
            flex: 1;
        }}
        #sidebar {{
            width: 300px;
            padding: 20px;
            background: #16213e;
            overflow-y: auto;
        }}
        h1 {{
            font-size: 18px;
            margin: 0 0 8px 0;
            color: #fff;
        }}
        h2 {{
            font-size: 14px;
            margin: 20px 0 10px 0;
            color: #aaa;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .subtitle {{
            font-size: 12px;
            color: #888;
            margin-bottom: 20px;
            line-height: 1.5;
        }}
        .stat {{
            display: flex;
            justify-content: space-between;
            padding: 6px 0;
            border-bottom: 1px solid #2a2a4a;
        }}
        .stat-label {{ color: #888; }}
        .stat-value {{ color: #fff; font-weight: bold; }}

        #tooltip {{
            position: absolute;
            background: #16213e;
            border: 1px solid #3a3a5a;
            padding: 12px;
            border-radius: 4px;
            font-size: 12px;
            pointer-events: none;
            max-width: 300px;
            z-index: 1000;
        }}
        .tooltip-title {{
            font-weight: bold;
            margin-bottom: 8px;
            color: #fff;
        }}
        .tooltip-row {{
            margin: 4px 0;
            color: #ccc;
        }}
    </style>
</head>
<body>
    <div id="container">
        <svg id="graph"></svg>
        <div id="sidebar">
            <h1>SITIO Knowledge Circulation</h1>
            <div class="subtitle">
                How SITIO contributors engage with intellectual figures
                and what conceptual vocabulary they mobilize.
                <br><br>
                <strong>Only teoria/critica texts</strong> (cuentos and poemas excluded)
            </div>

            <h2>Statistics</h2>
            <div class="stat">
                <span class="stat-label">SITIO Contributors</span>
                <span class="stat-value">{len(contributors)}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Intellectual Figures</span>
                <span class="stat-value">{len(figures)}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Concepts</span>
                <span class="stat-value">{len(concepts)}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Connections</span>
                <span class="stat-value">{len(edges)}</span>
            </div>

            <h2>Legend</h2>
            {legend_items}

            <h2>Reading the Graph</h2>
            <div style="font-size:12px;color:#888;line-height:1.6;">
                <p><strong>SITIO contributors</strong> (large colored circles) are connected to the <strong>intellectual figures</strong> (green) they discuss.</p>
                <p><strong>Figures</strong> are connected to <strong>concepts</strong> (orange squares) mobilized in their discussion.</p>
                <p>Contributors who discuss the same figures will cluster together, revealing intellectual affinities.</p>
            </div>
        </div>
    </div>

    <div id="tooltip" style="display:none;"></div>

    <script>
        const nodes = {json.dumps(nodes)};
        const edges = {json.dumps(edges)};

        const colors = {json.dumps(COLORS)};

        const width = window.innerWidth - 300;
        const height = window.innerHeight;

        const svg = d3.select('#graph')
            .attr('width', width)
            .attr('height', height);

        const g = svg.append('g');

        // Zoom
        svg.call(d3.zoom()
            .scaleExtent([0.1, 4])
            .on('zoom', (e) => g.attr('transform', e.transform)));

        // Force simulation with stronger separation
        const simulation = d3.forceSimulation(nodes)
            .force('link', d3.forceLink(edges).id(d => d.id).distance(d => {{
                if (d.type === 'discusses') return 120;
                return 80;
            }}))
            .force('charge', d3.forceManyBody().strength(d => {{
                if (d.type === 'contributor') return -500;
                if (d.type === 'figure') return -300;
                return -100;
            }}))
            .force('center', d3.forceCenter(width/2, height/2))
            .force('collision', d3.forceCollide(d => {{
                if (d.type === 'contributor') return 50;
                if (d.type === 'figure') return 30;
                return 15;
            }}));

        // Draw edges
        const link = g.append('g').selectAll('line').data(edges).join('line')
            .attr('stroke', d => d.type === 'discusses' ? '#666' : '#444')
            .attr('stroke-width', d => d.type === 'discusses' ? 2 : 1)
            .attr('stroke-opacity', 0.6);

        // Draw nodes
        const node = g.append('g').selectAll('g').data(nodes).join('g')
            .call(d3.drag()
                .on('start', dragstarted)
                .on('drag', dragged)
                .on('end', dragended));

        // Contributor nodes (circles)
        node.filter(d => d.type === 'contributor')
            .append('circle')
            .attr('r', d => 20 + d.figure_count * 2)
            .attr('fill', d => colors[d.category] || '#666')
            .attr('stroke', '#fff')
            .attr('stroke-width', 2);

        // Figure nodes (circles)
        node.filter(d => d.type === 'figure')
            .append('circle')
            .attr('r', d => 12 + d.contributor_count * 3)
            .attr('fill', colors.figure)
            .attr('stroke', '#fff')
            .attr('stroke-width', 1.5);

        // Concept nodes (squares)
        node.filter(d => d.type === 'concept')
            .append('rect')
            .attr('width', d => 10 + d.figure_count * 3)
            .attr('height', d => 10 + d.figure_count * 3)
            .attr('x', d => -(10 + d.figure_count * 3) / 2)
            .attr('y', d => -(10 + d.figure_count * 3) / 2)
            .attr('fill', colors.concept)
            .attr('stroke', '#fff')
            .attr('stroke-width', 1);

        // Labels
        node.append('text')
            .text(d => d.label)
            .attr('x', d => {{
                if (d.type === 'contributor') return 25 + d.figure_count * 2;
                if (d.type === 'figure') return 15 + d.contributor_count * 3;
                return 10 + d.figure_count * 2;
            }})
            .attr('y', 4)
            .attr('font-size', d => d.type === 'contributor' ? '13px' : d.type === 'figure' ? '11px' : '10px')
            .attr('fill', '#fff')
            .attr('font-weight', d => d.type === 'contributor' ? 'bold' : 'normal');

        // Tooltip
        const tooltip = d3.select('#tooltip');

        node.on('mouseover', (event, d) => {{
            let content = `<div class="tooltip-title">${{d.label}}</div>`;

            if (d.type === 'contributor') {{
                content += `<div class="tooltip-row"><strong>Role:</strong> ${{d.category.replace('_', ' ')}}</div>`;
                content += `<div class="tooltip-row"><strong>Figures discussed:</strong> ${{d.figure_count}}</div>`;
            }} else if (d.type === 'figure') {{
                content += `<div class="tooltip-row"><strong>Type:</strong> Intellectual Figure</div>`;
                content += `<div class="tooltip-row"><strong>Discussed by:</strong> ${{d.contributor_count}} contributors</div>`;
            }} else {{
                content += `<div class="tooltip-row"><strong>Type:</strong> Concept</div>`;
                content += `<div class="tooltip-row"><strong>Associated with:</strong> ${{d.figure_count}} figures</div>`;
            }}

            tooltip.style('display', 'block')
                .style('left', (event.pageX + 15) + 'px')
                .style('top', (event.pageY + 15) + 'px')
                .html(content);
        }}).on('mouseout', () => tooltip.style('display', 'none'));

        // Simulation tick
        simulation.on('tick', () => {{
            link
                .attr('x1', d => d.source.x)
                .attr('y1', d => d.source.y)
                .attr('x2', d => d.target.x)
                .attr('y2', d => d.target.y);
            node.attr('transform', d => `translate(${{d.x}},${{d.y}})`);
        }});

        function dragstarted(event) {{
            if (!event.active) simulation.alphaTarget(0.3).restart();
            event.subject.fx = event.subject.x;
            event.subject.fy = event.subject.y;
        }}

        function dragged(event) {{
            event.subject.fx = event.x;
            event.subject.fy = event.y;
        }}

        function dragended(event) {{
            if (!event.active) simulation.alphaTarget(0);
            event.subject.fx = null;
            event.subject.fy = null;
        }}
    </script>
</body>
</html>'''

    return html


# =============================================================================
# MAIN
# =============================================================================

def main():
    print("=" * 60)
    print("SITIO Knowledge Circulation v2")
    print("=" * 60)

    print("\n[1/3] Extracting associations (teoria/critica only)...")
    contributor_figures, figure_concepts, contributor_info = extract_associations()

    print(f"  {len(contributor_info)} SITIO contributors")
    print(f"  {len(set(f for figs in contributor_figures.values() for f in figs))} intellectual figures")

    # Show contributor breakdown
    print("\n  Contributors by category:")
    by_category = defaultdict(list)
    for c, cat in contributor_info.items():
        by_category[cat].append(c)
    for cat, contributors in sorted(by_category.items()):
        print(f"    {cat}: {', '.join(contributors)}")

    print("\n[2/3] Building graph structure...")

    print("\n[3/3] Generating visualization...")
    html = generate_html(contributor_figures, figure_concepts, contributor_info)

    output_path = OUTPUT_DIR / "sitio_knowledge_circulation_v2.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"\n  Saved: {output_path}")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  SITIO Contributors: {len(contributor_info)}")
    print(f"  Intellectual Figures: {len(set(f for figs in contributor_figures.values() for f in figs))}")

    all_concepts = set()
    for concepts in figure_concepts.values():
        all_concepts.update(concepts.keys())
    print(f"  Concepts (top 80): 80 of {len(all_concepts)} total")


if __name__ == '__main__':
    main()
