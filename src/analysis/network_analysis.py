"""
Enhanced Network Analysis for Revista SITIO TEI Corpus
=======================================================

This script performs comprehensive network analysis on the citation patterns
in the encoded TEI documents, generating metrics, statistics, and visualizations
for digital humanities research.

Outputs:
- Network metrics (centrality, clustering, communities)
- Statistical reports (CSV, JSON)
- Enhanced visualizations (HTML, GEXF)
- Author profiles and citation patterns
"""

import lxml.etree as ET
from pyvis.network import Network
import networkx as nx
import pandas as pd
import json
from collections import Counter, defaultdict
from pathlib import Path
import csv
from datetime import datetime

# --- CONFIGURATION ---
MAIN_FILE = "completo_1.xml"
FILE_PEOPLE = "listPerson.xml"
TARGET_SUBTYPES = ["essay", "teoría", "crítica", "text"]  # Expanded to catch more content
OUTPUT_DIR = Path("analysis_output")
NS = {'tei': 'http://www.tei-c.org/ns/1.0'}


def get_root(filename):
    """Load XML file with XInclude resolution."""
    try:
        parser = ET.XMLParser(resolve_entities=True)
        tree = ET.parse(filename, parser)
        tree.xinclude()
        return tree.getroot()
    except Exception as e:
        print(f"Error loading {filename}: {e}")
        return None


def clean_id(ref_string):
    """Extract clean ID from TEI reference."""
    if not ref_string:
        return None
    return ref_string.replace('#', '').strip()


def build_name_map(filename):
    """
    Build dictionary mapping xml:id -> human-readable name.
    Also extracts nationality and birth year for prosopographical analysis.
    """
    print(f"📚 Loading person data from {filename}...")
    root = get_root(filename)
    if not root:
        return {}, {}
    
    name_map = {}
    person_metadata = {}
    
    for person in root.xpath('//tei:person', namespaces=NS):
        pid = person.get('{http://www.w3.org/XML/1998/namespace}id')
        if not pid:
            continue
        
        # Extract name
        surname = person.xpath('.//tei:surname/text()', namespaces=NS)
        forename = person.xpath('.//tei:forename/text()', namespaces=NS)
        
        if surname and forename:
            full_name = f"{forename[0]} {surname[0]}"
        elif surname:
            full_name = surname[0]
        else:
            full_name = "".join(person.xpath('.//tei:persName//text()', namespaces=NS)).strip()
        
        if full_name:
            name_map[pid] = full_name
        
        # Extract metadata for prosopography
        birth_place = person.xpath('.//tei:birth/tei:placeName/text()', namespaces=NS)
        birth_date = person.xpath('.//tei:birth/tei:date/@when', namespaces=NS)
        death_date = person.xpath('.//tei:death/tei:date/@when', namespaces=NS)
        wikidata = person.xpath('.//tei:idno[@subtype="wikidata"]/text()', namespaces=NS)
        
        person_metadata[pid] = {
            'name': full_name,
            'birth_place': birth_place[0] if birth_place else None,
            'birth_year': extract_year(birth_date[0]) if birth_date else None,
            'death_year': extract_year(death_date[0]) if death_date else None,
            'wikidata': wikidata[0] if wikidata else None
        }
    
    print(f"   ✓ Loaded {len(name_map)} persons with metadata")
    return name_map, person_metadata


def extract_year(date_str):
    """Extract year from ISO date string, handling BCE dates."""
    if not date_str:
        return None
    try:
        date_str = str(date_str)
        if date_str.startswith('-'):
            return int(date_str[:5])  # BCE dates like -0384
        return int(date_str[:4])
    except:
        return None


def build_citation_network(root, names_dict, person_metadata):
    """
    Build directed citation network from TEI corpus.
    Returns graph and detailed edge data for analysis.
    """
    print("🔗 Building citation network...")
    
    G = nx.DiGraph()
    edge_details = []  # Track which text each citation comes from
    author_texts = defaultdict(list)  # Track texts per author
    
    all_texts = root.xpath('//tei:div[@type="text"] | //tei:div[@type="essay"] | //tei:div[@type="editorial"]', namespaces=NS)
    relevant_divs = []
    
    for div in all_texts:
        subtype = div.get("subtype")
        div_type = div.get("type")
        if subtype in TARGET_SUBTYPES or div_type in ["essay", "editorial"]:
            relevant_divs.append(div)
    
    print(f"   Analyzing {len(relevant_divs)} text divisions...")
    
    for div in relevant_divs:
        div_id = div.get('{http://www.w3.org/XML/1998/namespace}id', 'unknown')
        
        # Get author(s)
        author_refs = div.xpath('./tei:byline/tei:persName/@ref', namespaces=NS)
        if not author_refs:
            author_refs = div.xpath('./tei:byline/tei:docAuthor/@ref', namespaces=NS)
        if not author_refs:
            continue
        
        sources = [clean_id(ref) for ref in author_refs if clean_id(ref)]
        
        # Track author's texts
        for source in sources:
            author_texts[source].append(div_id)
        
        # Get cited persons (in body, not in byline)
        citation_nodes = div.xpath(
            './/*[self::tei:persName or self::tei:author or self::tei:name]/@ref', 
            namespaces=NS
        )
        
        targets = []
        for ref in citation_nodes:
            tid = clean_id(ref)
            if tid and tid not in sources:  # Exclude self-citations
                targets.append(tid)
        
        # Build edges with metadata
        for source in sources:
            source_label = names_dict.get(source, source)
            source_meta = person_metadata.get(source, {})
            
            G.add_node(source, 
                       label=str(source_label) if source_label else source,
                       node_type='author',
                       birth_year=source_meta.get('birth_year'),
                       birth_place=str(source_meta.get('birth_place')) if source_meta.get('birth_place') else None,
                       wikidata=str(source_meta.get('wikidata')) if source_meta.get('wikidata') else None)
            
            for target in targets:
                target_label = names_dict.get(target, target)
                target_meta = person_metadata.get(target, {})
                
                if target not in G:
                    G.add_node(target,
                               label=str(target_label) if target_label else target,
                               node_type='cited',
                               birth_year=target_meta.get('birth_year'),
                               birth_place=str(target_meta.get('birth_place')) if target_meta.get('birth_place') else None,
                               wikidata=str(target_meta.get('wikidata')) if target_meta.get('wikidata') else None)
                
                # Record edge detail
                edge_details.append({
                    'source': source,
                    'source_name': source_label,
                    'target': target,
                    'target_name': target_label,
                    'text_id': div_id
                })
                
                if G.has_edge(source, target):
                    G[source][target]['weight'] += 1
                else:
                    G.add_edge(source, target, weight=1)
    
    print(f"   ✓ Network: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    return G, edge_details, dict(author_texts)


def calculate_network_metrics(G):
    """Calculate comprehensive network metrics."""
    print("📊 Calculating network metrics...")
    
    metrics = {}
    
    # Basic metrics
    metrics['nodes'] = G.number_of_nodes()
    metrics['edges'] = G.number_of_edges()
    metrics['density'] = nx.density(G)
    
    # Identify authors (those with outgoing edges) vs cited (incoming only)
    authors = [n for n in G.nodes() if G.out_degree(n) > 0]
    cited_only = [n for n in G.nodes() if G.out_degree(n) == 0]
    metrics['num_authors'] = len(authors)
    metrics['num_cited_only'] = len(cited_only)
    
    # Degree statistics
    in_degrees = dict(G.in_degree())
    out_degrees = dict(G.out_degree())
    
    metrics['avg_in_degree'] = sum(in_degrees.values()) / len(in_degrees) if in_degrees else 0
    metrics['avg_out_degree'] = sum(out_degrees.values()) / len(out_degrees) if out_degrees else 0
    metrics['max_in_degree'] = max(in_degrees.values()) if in_degrees else 0
    metrics['max_out_degree'] = max(out_degrees.values()) if out_degrees else 0
    
    # Centrality measures
    print("   Computing centrality measures...")
    
    # In-degree centrality (who is most cited)
    in_degree_centrality = nx.in_degree_centrality(G)
    
    # Out-degree centrality (who cites most)
    out_degree_centrality = nx.out_degree_centrality(G)
    
    # Betweenness centrality (who bridges different clusters)
    betweenness = nx.betweenness_centrality(G)
    
    # PageRank (influence accounting for who cites you)
    pagerank = nx.pagerank(G, weight='weight')
    
    # Eigenvector centrality (connected to well-connected nodes)
    try:
        eigenvector = nx.eigenvector_centrality(G, max_iter=1000)
    except:
        eigenvector = {n: 0 for n in G.nodes()}
    
    # Store top 20 for each metric
    metrics['top_cited'] = sorted(in_degree_centrality.items(), key=lambda x: x[1], reverse=True)[:20]
    metrics['top_citers'] = sorted(out_degree_centrality.items(), key=lambda x: x[1], reverse=True)[:20]
    metrics['top_betweenness'] = sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[:20]
    metrics['top_pagerank'] = sorted(pagerank.items(), key=lambda x: x[1], reverse=True)[:20]
    metrics['top_eigenvector'] = sorted(eigenvector.items(), key=lambda x: x[1], reverse=True)[:20]
    
    # Node-level metrics dictionary
    node_metrics = {}
    for node in G.nodes():
        node_metrics[node] = {
            'in_degree': in_degrees[node],
            'out_degree': out_degrees[node],
            'in_degree_centrality': in_degree_centrality[node],
            'out_degree_centrality': out_degree_centrality[node],
            'betweenness': betweenness[node],
            'pagerank': pagerank[node],
            'eigenvector': eigenvector.get(node, 0)
        }
    
    # Community detection (on undirected version)
    print("   Detecting communities...")
    G_undirected = G.to_undirected()
    try:
        from networkx.algorithms.community import louvain_communities
        communities = louvain_communities(G_undirected, weight='weight', seed=42)
        metrics['num_communities'] = len(communities)
        metrics['communities'] = [list(c) for c in communities]
    except:
        # Fallback to connected components
        components = list(nx.connected_components(G_undirected))
        metrics['num_communities'] = len(components)
        metrics['communities'] = [list(c) for c in components]
    
    # Reciprocity (mutual citations)
    metrics['reciprocity'] = nx.reciprocity(G)
    
    print(f"   ✓ Metrics calculated")
    return metrics, node_metrics


def analyze_citation_patterns(G, edge_details, names_dict, author_texts):
    """Analyze specific citation patterns."""
    print("🔍 Analyzing citation patterns...")
    
    analysis = {}
    
    # Co-citation analysis: who is cited together
    print("   Computing co-citation matrix...")
    co_citations = defaultdict(lambda: defaultdict(int))
    
    # Group citations by text
    citations_by_text = defaultdict(set)
    for edge in edge_details:
        citations_by_text[edge['text_id']].add(edge['target'])
    
    # Count co-occurrences
    for text_id, cited_set in citations_by_text.items():
        cited_list = list(cited_set)
        for i, a in enumerate(cited_list):
            for b in cited_list[i+1:]:
                co_citations[a][b] += 1
                co_citations[b][a] += 1
    
    # Top co-cited pairs
    co_cited_pairs = []
    seen = set()
    for a in co_citations:
        for b, count in co_citations[a].items():
            pair = tuple(sorted([a, b]))
            if pair not in seen:
                seen.add(pair)
                co_cited_pairs.append({
                    'person_a': names_dict.get(a, a),
                    'person_b': names_dict.get(b, b),
                    'id_a': a,
                    'id_b': b,
                    'co_citation_count': count
                })
    
    co_cited_pairs.sort(key=lambda x: x['co_citation_count'], reverse=True)
    analysis['top_co_cited'] = co_cited_pairs[:30]
    
    # Citation diversity per author
    print("   Computing author citation profiles...")
    author_profiles = {}
    for author, texts in author_texts.items():
        # Get all persons cited by this author
        cited_by_author = set()
        for edge in edge_details:
            if edge['source'] == author:
                cited_by_author.add(edge['target'])
        
        author_profiles[author] = {
            'name': names_dict.get(author, author),
            'num_texts': len(texts),
            'unique_citations': len(cited_by_author),
            'cited_persons': [names_dict.get(p, p) for p in cited_by_author]
        }
    
    analysis['author_profiles'] = author_profiles
    
    # Most cited persons overall
    citation_counts = Counter(edge['target'] for edge in edge_details)
    analysis['most_cited'] = [
        {'id': pid, 'name': names_dict.get(pid, pid), 'count': count}
        for pid, count in citation_counts.most_common(30)
    ]
    
    print(f"   ✓ Pattern analysis complete")
    return analysis


def generate_enhanced_visualization(G, metrics, names_dict, output_path):
    """Generate enhanced interactive visualization."""
    print("🎨 Generating enhanced visualization...")
    
    # Assign communities as colors
    community_map = {}
    for i, community in enumerate(metrics.get('communities', [])):
        for node in community:
            community_map[node] = i
    
    net = Network(
        height="95vh", 
        width="100%", 
        bgcolor="#1a1a2e", 
        font_color="#eee",
        select_menu=True,
        filter_menu=True,
        cdn_resources='remote'
    )
    
    # Physics settings for better layout
    net.barnes_hut(
        gravity=-3000,
        central_gravity=0.3,
        spring_length=200,
        spring_strength=0.05,
        damping=0.09
    )
    
    # Calculate node sizes based on PageRank or total degree
    degrees = dict(G.degree())
    max_degree = max(degrees.values()) if degrees else 1
    
    # Color palette for communities
    colors = [
        '#e74c3c', '#3498db', '#2ecc71', '#f39c12', '#9b59b6',
        '#1abc9c', '#e91e63', '#00bcd4', '#ff9800', '#795548',
        '#607d8b', '#8bc34a', '#ffc107', '#03a9f4', '#673ab7'
    ]
    
    for node in G.nodes():
        node_data = G.nodes[node]
        label = node_data.get('label', node)
        node_type = node_data.get('node_type', 'unknown')
        community = community_map.get(node, 0)
        
        # Size based on degree
        size = 10 + (degrees.get(node, 0) / max_degree) * 40
        
        # Color based on community
        color = colors[community % len(colors)]
        
        # Build tooltip
        in_deg = G.in_degree(node)
        out_deg = G.out_degree(node)
        birth = node_data.get('birth_year', 'N/A')
        tooltip = f"""
        <b>{label}</b><br>
        Type: {node_type}<br>
        Birth: {birth}<br>
        Cited by: {in_deg}<br>
        Cites: {out_deg}<br>
        Community: {community}
        """
        
        # Shape: authors are squares, cited are circles
        shape = 'square' if node_type == 'author' else 'dot'
        
        net.add_node(
            node,
            label=label,
            title=tooltip,
            size=size,
            color=color,
            shape=shape,
            borderWidth=2,
            borderWidthSelected=4
        )
    
    for source, target, data in G.edges(data=True):
        weight = data.get('weight', 1)
        net.add_edge(
            source, 
            target, 
            value=weight,
            title=f"Citations: {weight}",
            arrows='to'
        )
    
    net.write_html(str(output_path))
    print(f"   ✓ Visualization saved to {output_path}")


def export_results(G, metrics, node_metrics, analysis, names_dict, person_metadata, output_dir):
    """Export all results to various formats."""
    print("💾 Exporting results...")
    
    output_dir.mkdir(exist_ok=True)
    
    # 1. Network metrics summary (JSON)
    summary = {
        'generated': datetime.now().isoformat(),
        'network_stats': {
            'nodes': metrics['nodes'],
            'edges': metrics['edges'],
            'density': metrics['density'],
            'num_authors': metrics['num_authors'],
            'num_cited_only': metrics['num_cited_only'],
            'num_communities': metrics['num_communities'],
            'reciprocity': metrics['reciprocity'],
            'avg_in_degree': metrics['avg_in_degree'],
            'avg_out_degree': metrics['avg_out_degree']
        },
        'top_cited': [
            {'id': id, 'name': names_dict.get(id, id), 'centrality': score}
            for id, score in metrics['top_cited']
        ],
        'top_pagerank': [
            {'id': id, 'name': names_dict.get(id, id), 'pagerank': score}
            for id, score in metrics['top_pagerank']
        ],
        'top_betweenness': [
            {'id': id, 'name': names_dict.get(id, id), 'betweenness': score}
            for id, score in metrics['top_betweenness']
        ]
    }
    
    with open(output_dir / 'network_summary.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    # 2. Node metrics (CSV)
    node_rows = []
    for node, m in node_metrics.items():
        node_data = G.nodes[node]
        node_rows.append({
            'id': node,
            'name': names_dict.get(node, node),
            'node_type': node_data.get('node_type', ''),
            'birth_year': node_data.get('birth_year', ''),
            'birth_place': node_data.get('birth_place', ''),
            'in_degree': m['in_degree'],
            'out_degree': m['out_degree'],
            'betweenness': round(m['betweenness'], 6),
            'pagerank': round(m['pagerank'], 6),
            'eigenvector': round(m['eigenvector'], 6)
        })
    
    df_nodes = pd.DataFrame(node_rows)
    df_nodes = df_nodes.sort_values('pagerank', ascending=False)
    df_nodes.to_csv(output_dir / 'node_metrics.csv', index=False, encoding='utf-8')
    
    # 3. Edge list (CSV)
    edge_rows = []
    for source, target, data in G.edges(data=True):
        edge_rows.append({
            'source_id': source,
            'source_name': names_dict.get(source, source),
            'target_id': target,
            'target_name': names_dict.get(target, target),
            'weight': data.get('weight', 1)
        })
    
    df_edges = pd.DataFrame(edge_rows)
    df_edges.to_csv(output_dir / 'edges.csv', index=False, encoding='utf-8')
    
    # 4. Co-citation analysis (CSV)
    df_cocite = pd.DataFrame(analysis['top_co_cited'])
    df_cocite.to_csv(output_dir / 'co_citations.csv', index=False, encoding='utf-8')
    
    # 5. Most cited (CSV)
    df_cited = pd.DataFrame(analysis['most_cited'])
    df_cited.to_csv(output_dir / 'most_cited.csv', index=False, encoding='utf-8')
    
    # 6. Author profiles (JSON)
    with open(output_dir / 'author_profiles.json', 'w', encoding='utf-8') as f:
        json.dump(analysis['author_profiles'], f, indent=2, ensure_ascii=False)
    
    # 7. Communities (JSON)
    communities_data = []
    for i, community in enumerate(metrics.get('communities', [])):
        members = [
            {'id': m, 'name': names_dict.get(m, m)}
            for m in community
        ]
        communities_data.append({
            'community_id': i,
            'size': len(community),
            'members': members
        })
    
    with open(output_dir / 'communities.json', 'w', encoding='utf-8') as f:
        json.dump(communities_data, f, indent=2, ensure_ascii=False)
    
    # 8. GEXF for Gephi (clean None values first)
    G_clean = G.copy()
    for node in G_clean.nodes():
        for key, value in list(G_clean.nodes[node].items()):
            if value is None:
                G_clean.nodes[node][key] = ''
            else:
                G_clean.nodes[node][key] = str(value)
    nx.write_gexf(G_clean, output_dir / 'network.gexf')
    
    print(f"   ✓ Results exported to {output_dir}/")


def print_report(metrics, analysis, names_dict):
    """Print summary report to console."""
    print("\n" + "="*70)
    print("📊 NETWORK ANALYSIS REPORT: REVISTA SITIO")
    print("="*70)
    
    print(f"\n🔢 BASIC STATISTICS")
    print(f"   Nodes: {metrics['nodes']}")
    print(f"   Edges: {metrics['edges']}")
    print(f"   Density: {metrics['density']:.4f}")
    print(f"   Authors (with outgoing): {metrics['num_authors']}")
    print(f"   Cited only (no outgoing): {metrics['num_cited_only']}")
    print(f"   Communities detected: {metrics['num_communities']}")
    print(f"   Reciprocity: {metrics['reciprocity']:.4f}")
    
    print(f"\n🏆 TOP 10 MOST CITED (In-Degree Centrality)")
    for i, (pid, score) in enumerate(metrics['top_cited'][:10], 1):
        name = names_dict.get(pid, pid)
        print(f"   {i:2}. {name:<30} (score: {score:.4f})")
    
    print(f"\n📝 TOP 10 AUTHORS BY CITATIONS MADE (Out-Degree)")
    for i, (pid, score) in enumerate(metrics['top_citers'][:10], 1):
        name = names_dict.get(pid, pid)
        print(f"   {i:2}. {name:<30} (score: {score:.4f})")
    
    print(f"\n🌉 TOP 10 BRIDGE FIGURES (Betweenness Centrality)")
    for i, (pid, score) in enumerate(metrics['top_betweenness'][:10], 1):
        name = names_dict.get(pid, pid)
        print(f"   {i:2}. {name:<30} (score: {score:.4f})")
    
    print(f"\n⭐ TOP 10 INFLUENTIAL (PageRank)")
    for i, (pid, score) in enumerate(metrics['top_pagerank'][:10], 1):
        name = names_dict.get(pid, pid)
        print(f"   {i:2}. {name:<30} (score: {score:.4f})")
    
    print(f"\n🔗 TOP 10 CO-CITED PAIRS")
    for i, pair in enumerate(analysis['top_co_cited'][:10], 1):
        print(f"   {i:2}. {pair['person_a']:<20} + {pair['person_b']:<20} ({pair['co_citation_count']} texts)")
    
    print("\n" + "="*70)


def main():
    print("\n" + "="*70)
    print("🔬 ENHANCED NETWORK ANALYSIS FOR REVISTA SITIO")
    print("="*70 + "\n")
    
    # 1. Load data
    names_dict, person_metadata = build_name_map(FILE_PEOPLE)
    
    root = get_root(MAIN_FILE)
    if root is None:
        print("❌ Failed to load main file. Exiting.")
        return
    
    # 2. Build network
    G, edge_details, author_texts = build_citation_network(root, names_dict, person_metadata)
    
    if G.number_of_nodes() == 0:
        print("❌ No nodes in network. Check your TEI file structure.")
        return
    
    # 3. Calculate metrics
    metrics, node_metrics = calculate_network_metrics(G)
    
    # 4. Analyze patterns
    analysis = analyze_citation_patterns(G, edge_details, names_dict, author_texts)
    
    # 5. Generate visualization
    OUTPUT_DIR.mkdir(exist_ok=True)
    generate_enhanced_visualization(G, metrics, names_dict, OUTPUT_DIR / 'network_visualization.html')
    
    # 6. Export data
    export_results(G, metrics, node_metrics, analysis, names_dict, person_metadata, OUTPUT_DIR)
    
    # 7. Print report
    print_report(metrics, analysis, names_dict)
    
    print(f"\n✅ Analysis complete! Results saved to: {OUTPUT_DIR.absolute()}")
    print(f"   - network_visualization.html  (interactive graph)")
    print(f"   - network_summary.json        (overall metrics)")
    print(f"   - node_metrics.csv            (per-node centrality)")
    print(f"   - edges.csv                   (edge list with weights)")
    print(f"   - co_citations.csv            (co-citation pairs)")
    print(f"   - most_cited.csv              (citation counts)")
    print(f"   - author_profiles.json        (per-author analysis)")
    print(f"   - communities.json            (detected clusters)")
    print(f"   - network.gexf                (Gephi export)")


if __name__ == "__main__":
    main()
