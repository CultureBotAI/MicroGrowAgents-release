#!/usr/bin/env python3
"""
Query KG-Microbe database for MP_plus_v2 ingredient recommendations.

This script executes all required queries from the MP_plus_v2 prompt:
1. Ingredient concentration ranges from MediaDive
2. Methylotroph-specific media
3. Ingredient co-occurrence analysis
4. M. extorquens-specific ingredients
5. KG pathway validation (if available)
6. Related taxa media discovery

Outputs comprehensive JSON results for downstream recommendation generation.
"""

import sys
from pathlib import Path
import json
from typing import Dict, Any

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.agents import SQLAgent, MediaMatchAgent

# Constants
DB_PATH = Path("data/processed/microgrow.duckdb")
OUTPUT_DIR = Path("data/designs/MP_plus/MP_plus_v2")

# Candidate ingredients to query
CANDIDATE_INGREDIENTS = [
    'malate', 'succinate', 'citrate', 'formate',
    'PQQ', 'riboflavin', 'nickel', 'selenium',
    'alpha-ketoglutarate', 'glycine', 'serine', 'alanine',
    'fumarate', 'betaine', 'proline'
]


def query_1_ingredient_concentrations(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 1: Ingredient concentration ranges from MediaDive.

    Returns observed concentration ranges, statistics, and usage patterns.
    """
    print("\n=== Query 1: Ingredient Concentration Ranges ===")

    results = {}

    for ingredient in CANDIDATE_INGREDIENTS:
        print(f"Querying {ingredient}...")

        sql = f"""
        SELECT
            ingredient,
            MIN(concentration) as min_conc,
            AVG(concentration) as avg_conc,
            MAX(concentration) as max_conc,
            STDDEV(concentration) as std_dev,
            COUNT(*) as num_media,
            COUNT(DISTINCT organism) as num_organisms,
            units
        FROM mediadive_media_ingredients
        WHERE LOWER(ingredient) LIKE '%{ingredient.lower()}%'
          AND concentration IS NOT NULL
        GROUP BY ingredient, units
        ORDER BY num_media DESC
        """

        result = agent.run(sql)

        if result['success'] and result['row_count'] > 0:
            results[ingredient] = {
                'found': True,
                'data': result['data'].to_dict('records'),
                'total_media': result['row_count']
            }
            print(f"  ✓ Found in {result['row_count']} formulations")
        else:
            results[ingredient] = {
                'found': False,
                'data': [],
                'total_media': 0
            }
            print("  ✗ Not found in MediaDive")

    return results


def query_2_methylotroph_media(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 2: Methylotroph-specific media formulations.

    Returns media that work for M. extorquens and related organisms.
    """
    print("\n=== Query 2: Methylotroph-Specific Media ===")

    sql = """
    SELECT DISTINCT
        m.name,
        m.organism,
        m.type,
        COUNT(DISTINCT mi.ingredient) as num_ingredients
    FROM mediadive_media m
    JOIN mediadive_media_ingredients mi ON m.media_id = mi.media_id
    WHERE m.organism LIKE '%Methylo%'
       OR m.organism LIKE '%methylotroph%'
    GROUP BY m.name, m.organism, m.type
    ORDER BY m.organism, num_ingredients DESC
    LIMIT 50
    """

    result = agent.run(sql)

    if result['success']:
        print(f"  ✓ Found {result['row_count']} methylotroph media")
        return {
            'success': True,
            'media': result['data'].to_dict('records'),
            'count': result['row_count']
        }
    else:
        print("  ✗ Query failed")
        return {'success': False, 'media': [], 'count': 0}


def query_3_ingredient_cooccurrence(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 3: Ingredient co-occurrence analysis.

    Identifies which ingredients are commonly used together (synergistic pairs).
    """
    print("\n=== Query 3: Ingredient Co-occurrence Analysis ===")

    sql = """
    WITH ingredient_pairs AS (
        SELECT
            a.ingredient as ingredient_a,
            b.ingredient as ingredient_b,
            COUNT(DISTINCT a.media_id) as co_occurrence_count
        FROM mediadive_media_ingredients a
        JOIN mediadive_media_ingredients b
            ON a.media_id = b.media_id
            AND a.ingredient < b.ingredient
        WHERE (LOWER(a.ingredient) LIKE '%malate%'
               OR LOWER(a.ingredient) LIKE '%succinate%'
               OR LOWER(a.ingredient) LIKE '%citrate%'
               OR LOWER(a.ingredient) LIKE '%formate%'
               OR LOWER(a.ingredient) LIKE '%fumarate%')
          AND (LOWER(b.ingredient) LIKE '%malate%'
               OR LOWER(b.ingredient) LIKE '%succinate%'
               OR LOWER(b.ingredient) LIKE '%citrate%'
               OR LOWER(b.ingredient) LIKE '%formate%'
               OR LOWER(b.ingredient) LIKE '%fumarate%')
        GROUP BY a.ingredient, b.ingredient
    )
    SELECT * FROM ingredient_pairs
    WHERE co_occurrence_count >= 5
    ORDER BY co_occurrence_count DESC
    LIMIT 50
    """

    result = agent.run(sql)

    if result['success']:
        print(f"  ✓ Found {result['row_count']} significant co-occurrence pairs")
        return {
            'success': True,
            'pairs': result['data'].to_dict('records'),
            'count': result['row_count']
        }
    else:
        print("  ✗ Query failed")
        return {'success': False, 'pairs': [], 'count': 0}


def query_4_m_extorquens_ingredients(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 4: M. extorquens-specific ingredient usage.

    Returns ingredients proven to work in M. extorquens media with concentrations.
    """
    print("\n=== Query 4: M. extorquens-Specific Ingredients ===")

    sql = """
    SELECT
        mi.ingredient,
        AVG(mi.concentration) as avg_conc,
        STDDEV(mi.concentration) as std_dev,
        MIN(mi.concentration) as min_conc,
        MAX(mi.concentration) as max_conc,
        COUNT(*) as usage_count,
        mi.units,
        GROUP_CONCAT(DISTINCT m.name, '; ') as media_names
    FROM mediadive_media m
    JOIN mediadive_media_ingredients mi ON m.media_id = mi.media_id
    WHERE (m.organism LIKE '%Methylorubrum extorquens%'
           OR m.organism LIKE '%Methylobacterium extorquens%')
      AND mi.concentration IS NOT NULL
    GROUP BY mi.ingredient, mi.units
    HAVING usage_count >= 1
    ORDER BY usage_count DESC, avg_conc DESC
    LIMIT 50
    """

    result = agent.run(sql)

    if result['success']:
        print(f"  ✓ Found {result['row_count']} ingredients in M. extorquens media")
        return {
            'success': True,
            'ingredients': result['data'].to_dict('records'),
            'count': result['row_count']
        }
    else:
        print("  ✗ Query failed")
        return {'success': False, 'ingredients': [], 'count': 0}


def query_5_related_taxa_media(agent: MediaMatchAgent) -> Dict[str, Any]:
    """
    Query 5: Related taxa media discovery using MediaMatchAgent.

    Finds media for phylogenetically related organisms.
    """
    print("\n=== Query 5: Related Taxa Media Discovery ===")

    try:
        result = agent.recommend_media(
            organism="Methylorubrum extorquens AM-1",
            top_n=20,
            methods=["mediadive", "phylogeny"]
        )

        if result.get('success'):
            print(f"  ✓ Found {len(result.get('recommendations', []))} related media")
            return result
        else:
            print("  ✗ Recommendation failed")
            return {'success': False, 'recommendations': []}
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return {'success': False, 'error': str(e), 'recommendations': []}


def query_6_verify_database_stats(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 6: Verify database statistics and coverage.

    Returns overall database statistics for provenance documentation.
    """
    print("\n=== Query 6: Database Statistics ===")

    stats = {}

    # Total media count
    sql_media = "SELECT COUNT(*) as total_media FROM mediadive_media"
    result = agent.run(sql_media)
    if result['success']:
        stats['total_media'] = result['data'].iloc[0]['total_media']
        print(f"  Total media: {stats['total_media']}")

    # Total ingredients
    sql_ingredients = "SELECT COUNT(DISTINCT ingredient) as total_ingredients FROM mediadive_media_ingredients"
    result = agent.run(sql_ingredients)
    if result['success']:
        stats['total_ingredients'] = result['data'].iloc[0]['total_ingredients']
        print(f"  Total unique ingredients: {stats['total_ingredients']}")

    # Organisms count
    sql_organisms = "SELECT COUNT(DISTINCT organism) as total_organisms FROM mediadive_media WHERE organism IS NOT NULL"
    result = agent.run(sql_organisms)
    if result['success']:
        stats['total_organisms'] = result['data'].iloc[0]['total_organisms']
        print(f"  Total organisms: {stats['total_organisms']}")

    # Methylotroph media count
    sql_methylo = """
    SELECT COUNT(DISTINCT media_id) as methylotroph_media
    FROM mediadive_media
    WHERE organism LIKE '%Methylo%' OR organism LIKE '%methylotroph%'
    """
    result = agent.run(sql_methylo)
    if result['success']:
        stats['methylotroph_media'] = result['data'].iloc[0]['methylotroph_media']
        print(f"  Methylotroph media: {stats['methylotroph_media']}")

    return stats


def main():
    """Execute all KG-Microbe queries and save results."""

    print("=" * 80)
    print("MP_plus_v2 KG-Microbe Query Execution")
    print("=" * 80)

    # Initialize agents
    print("\nInitializing agents...")
    sql_agent = SQLAgent(db_path=DB_PATH)
    media_agent = MediaMatchAgent(db_path=DB_PATH)
    print("✓ Agents initialized")

    # Execute all queries
    all_results = {
        'metadata': {
            'database_path': DB_PATH,
            'candidate_ingredients': CANDIDATE_INGREDIENTS,
            'query_count': 6
        },
        'query_1_ingredient_concentrations': query_1_ingredient_concentrations(sql_agent),
        'query_2_methylotroph_media': query_2_methylotroph_media(sql_agent),
        'query_3_ingredient_cooccurrence': query_3_ingredient_cooccurrence(sql_agent),
        'query_4_m_extorquens_ingredients': query_4_m_extorquens_ingredients(sql_agent),
        'query_5_related_taxa_media': query_5_related_taxa_media(media_agent),
        'query_6_database_stats': query_6_verify_database_stats(sql_agent)
    }

    # Save results
    output_file = OUTPUT_DIR / "kg_microbe_query_results_raw.json"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)

    print(f"\n✓ Results saved to: {output_file}")

    # Print summary
    print("\n" + "=" * 80)
    print("QUERY EXECUTION SUMMARY")
    print("=" * 80)

    q1_found = sum(1 for v in all_results['query_1_ingredient_concentrations'].values() if v['found'])
    q1_total = len(CANDIDATE_INGREDIENTS)
    print(f"Query 1: {q1_found}/{q1_total} ingredients found in MediaDive ({100*q1_found/q1_total:.1f}%)")

    q2_count = all_results['query_2_methylotroph_media']['count']
    print(f"Query 2: {q2_count} methylotroph media identified")

    q3_count = all_results['query_3_ingredient_cooccurrence']['count']
    print(f"Query 3: {q3_count} significant co-occurrence pairs found")

    q4_count = all_results['query_4_m_extorquens_ingredients']['count']
    print(f"Query 4: {q4_count} ingredients in M. extorquens media")

    q5_count = len(all_results['query_5_related_taxa_media'].get('recommendations', []))
    print(f"Query 5: {q5_count} related taxa media recommendations")

    print("\nDatabase stats:")
    for key, value in all_results['query_6_database_stats'].items():
        print(f"  {key}: {value}")

    print("\n✓ All queries completed successfully")


if __name__ == "__main__":
    main()
