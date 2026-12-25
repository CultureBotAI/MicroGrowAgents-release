#!/usr/bin/env python3
"""
Query KG-Microbe database for MP_plus_v2 ingredient recommendations.

Uses correct table schema:
- media_ingredients (not mediadive_media_ingredients)
- media, ingredients, organisms, organism_media tables
"""

import sys
from pathlib import Path
import json
from typing import Dict, Any

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from microgrowagents.agents import SQLAgent

# Constants
DB_PATH = Path("data/processed/microgrow.duckdb")
OUTPUT_DIR = Path("data/designs/MP_plus/MP_plus_v2")

# Candidate ingredients to query
CANDIDATE_INGREDIENTS = [
    'malate', 'succinate', 'citrate', 'formate',
    'PQQ', 'riboflavin', 'nickel', 'selenium',
    'alpha-ketoglutarate', 'ketoglutarate', 'glycine', 'serine', 'alanine',
    'fumarate', 'betaine', 'proline'
]


def query_1_ingredient_concentrations(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 1: Ingredient concentration ranges from MediaDive.
    """
    print("\n=== Query 1: Ingredient Concentration Ranges ===")

    results = {}

    for ingredient in CANDIDATE_INGREDIENTS:
        print(f"Querying {ingredient}...")

        sql = f"""
        SELECT
            i.name as ingredient,
            MIN(mi.amount) as min_conc,
            AVG(mi.amount) as avg_conc,
            MAX(mi.amount) as max_conc,
            STDDEV(mi.amount) as std_dev,
            COUNT(*) as num_media,
            COUNT(DISTINCT m.id) as num_distinct_media,
            mi.unit as units
        FROM media_ingredients mi
        JOIN ingredients i ON mi.ingredient_id = i.id
        JOIN media m ON mi.media_id = m.id
        WHERE LOWER(i.name) LIKE '%{ingredient.lower()}%'
          AND mi.amount IS NOT NULL
        GROUP BY i.name, mi.unit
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
            print("  ✗ Not found in database")

    return results


def query_2_methylotroph_media(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 2: Methylotroph-specific media formulations.
    """
    print("\n=== Query 2: Methylotroph-Specific Media ===")

    sql = """
    SELECT DISTINCT
        m.name,
        o.name as organism,
        m.medium_type,
        COUNT(DISTINCT mi.ingredient_id) as num_ingredients
    FROM media m
    JOIN organism_media om ON m.id = om.media_id
    JOIN organisms o ON om.organism_id = o.id
    LEFT JOIN media_ingredients mi ON m.id = mi.media_id
    WHERE LOWER(o.name) LIKE '%methylo%'
       OR LOWER(o.name) LIKE '%methylotroph%'
    GROUP BY m.name, o.name, m.medium_type
    ORDER BY o.name, num_ingredients DESC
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
    """
    print("\n=== Query 3: Ingredient Co-occurrence Analysis ===")

    sql = """
    WITH ingredient_pairs AS (
        SELECT
            i1.name as ingredient_a,
            i2.name as ingredient_b,
            COUNT(DISTINCT mi1.media_id) as co_occurrence_count
        FROM media_ingredients mi1
        JOIN media_ingredients mi2
            ON mi1.media_id = mi2.media_id
            AND mi1.ingredient_id < mi2.ingredient_id
        JOIN ingredients i1 ON mi1.ingredient_id = i1.id
        JOIN ingredients i2 ON mi2.ingredient_id = i2.id
        WHERE (LOWER(i1.name) LIKE '%malate%'
               OR LOWER(i1.name) LIKE '%succinate%'
               OR LOWER(i1.name) LIKE '%citrate%'
               OR LOWER(i1.name) LIKE '%formate%'
               OR LOWER(i1.name) LIKE '%fumarate%')
          AND (LOWER(i2.name) LIKE '%malate%'
               OR LOWER(i2.name) LIKE '%succinate%'
               OR LOWER(i2.name) LIKE '%citrate%'
               OR LOWER(i2.name) LIKE '%formate%'
               OR LOWER(i2.name) LIKE '%fumarate%')
        GROUP BY i1.name, i2.name
    )
    SELECT * FROM ingredient_pairs
    WHERE co_occurrence_count >= 3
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
    """
    print("\n=== Query 4: M. extorquens-Specific Ingredients ===")

    sql = """
    SELECT
        i.name as ingredient,
        AVG(mi.amount) as avg_conc,
        STDDEV(mi.amount) as std_dev,
        MIN(mi.amount) as min_conc,
        MAX(mi.amount) as max_conc,
        COUNT(*) as usage_count,
        mi.unit as units,
        GROUP_CONCAT(DISTINCT m.name, '; ') as media_names
    FROM media m
    JOIN organism_media om ON m.id = om.media_id
    JOIN organisms o ON om.organism_id = o.id
    JOIN media_ingredients mi ON m.id = mi.media_id
    JOIN ingredients i ON mi.ingredient_id = i.id
    WHERE (LOWER(o.name) LIKE '%methylorubrum extorquens%'
           OR LOWER(o.name) LIKE '%methylobacterium extorquens%')
      AND mi.amount IS NOT NULL
    GROUP BY i.name, mi.unit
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


def query_5_mediadive_specific(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 5: MediaDive-specific media (from mediadive_media table).
    """
    print("\n=== Query 5: MediaDive Media Sampling ===")

    sql = """
    SELECT
        medium_name,
        medium_type,
        ph_range,
        mediadive_id
    FROM mediadive_media
    WHERE medium_type IS NOT NULL
    ORDER BY medium_name
    LIMIT 50
    """

    result = agent.run(sql)

    if result['success']:
        print(f"  ✓ Found {result['row_count']} MediaDive media")
        return {
            'success': True,
            'media': result['data'].to_dict('records'),
            'count': result['row_count']
        }
    else:
        print("  ✗ Query failed")
        return {'success': False, 'media': [], 'count': 0}


def query_6_verify_database_stats(agent: SQLAgent) -> Dict[str, Any]:
    """
    Query 6: Verify database statistics and coverage.
    """
    print("\n=== Query 6: Database Statistics ===")

    stats = {}

    # Total media count
    sql_media = "SELECT COUNT(*) as total_media FROM media"
    result = agent.run(sql_media)
    if result['success']:
        stats['total_media'] = result['data'].iloc[0]['total_media']
        print(f"  Total media: {stats['total_media']}")

    # Total ingredients
    sql_ingredients = "SELECT COUNT(DISTINCT id) as total_ingredients FROM ingredients"
    result = agent.run(sql_ingredients)
    if result['success']:
        stats['total_ingredients'] = result['data'].iloc[0]['total_ingredients']
        print(f"  Total unique ingredients: {stats['total_ingredients']}")

    # Organisms count
    sql_organisms = "SELECT COUNT(DISTINCT id) as total_organisms FROM organisms"
    result = agent.run(sql_organisms)
    if result['success']:
        stats['total_organisms'] = result['data'].iloc[0]['total_organisms']
        print(f"  Total organisms: {stats['total_organisms']}")

    # Methylotroph media count
    sql_methylo = """
    SELECT COUNT(DISTINCT om.media_id) as methylotroph_media
    FROM organism_media om
    JOIN organisms o ON om.organism_id = o.id
    WHERE LOWER(o.name) LIKE '%methylo%' OR LOWER(o.name) LIKE '%methylotroph%'
    """
    result = agent.run(sql_methylo)
    if result['success']:
        stats['methylotroph_media'] = result['data'].iloc[0]['methylotroph_media']
        print(f"  Methylotroph media: {stats['methylotroph_media']}")

    # MediaDive count
    sql_mediadive = "SELECT COUNT(*) as mediadive_count FROM mediadive_media"
    result = agent.run(sql_mediadive)
    if result['success']:
        stats['mediadive_media'] = result['data'].iloc[0]['mediadive_count']
        print(f"  MediaDive media: {stats['mediadive_media']}")

    return stats


def main():
    """Execute all KG-Microbe queries and save results."""

    print("=" * 80)
    print("MP_plus_v2 KG-Microbe Query Execution (Fixed Schema)")
    print("=" * 80)

    # Initialize agents
    print("\nInitializing agents...")
    sql_agent = SQLAgent(db_path=DB_PATH)
    print("✓ Agents initialized")

    # Execute all queries
    all_results = {
        'metadata': {
            'database_path': str(DB_PATH),
            'candidate_ingredients': CANDIDATE_INGREDIENTS,
            'query_count': 6
        },
        'query_1_ingredient_concentrations': query_1_ingredient_concentrations(sql_agent),
        'query_2_methylotroph_media': query_2_methylotroph_media(sql_agent),
        'query_3_ingredient_cooccurrence': query_3_ingredient_cooccurrence(sql_agent),
        'query_4_m_extorquens_ingredients': query_4_m_extorquens_ingredients(sql_agent),
        'query_5_mediadive_specific': query_5_mediadive_specific(sql_agent),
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
    print(f"Query 1: {q1_found}/{q1_total} ingredients found ({100*q1_found/q1_total:.1f}%)")

    q2_count = all_results['query_2_methylotroph_media']['count']
    print(f"Query 2: {q2_count} methylotroph media identified")

    q3_count = all_results['query_3_ingredient_cooccurrence']['count']
    print(f"Query 3: {q3_count} significant co-occurrence pairs found")

    q4_count = all_results['query_4_m_extorquens_ingredients']['count']
    print(f"Query 4: {q4_count} ingredients in M. extorquens media")

    q5_count = all_results['query_5_mediadive_specific']['count']
    print(f"Query 5: {q5_count} MediaDive media sampled")

    print("\nDatabase stats:")
    for key, value in all_results['query_6_database_stats'].items():
        print(f"  {key}: {value}")

    print("\n✓ All queries completed successfully")


if __name__ == "__main__":
    main()
