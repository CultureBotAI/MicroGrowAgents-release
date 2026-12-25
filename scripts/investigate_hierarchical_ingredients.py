#!/usr/bin/env python3
"""
Investigate hierarchical ingredient structure in KG-Microbe.

MediaDive has a hierarchical structure:
- Medium contains Solutions (via has_part)
- Solutions contain Ingredients (via has_part)

This script confirms the structure and creates queries to search hierarchically.
"""

import duckdb
from pathlib import Path


def load_mediadive_edges():
    """Load MediaDive edges into DuckDB for querying."""
    edges_file = Path("data/raw/mediadive/mediadive/edges.tsv")
    nodes_file = Path("data/raw/mediadive/mediadive/nodes.tsv")

    if not edges_file.exists():
        print(f"❌ Edges file not found: {edges_file}")
        return None

    conn = duckdb.connect(':memory:')

    # Load edges
    conn.execute(f"""
        CREATE TABLE edges AS
        SELECT * FROM read_csv_auto('{edges_file}', delim='\t', header=true)
    """)

    # Load nodes
    conn.execute(f"""
        CREATE TABLE nodes AS
        SELECT * FROM read_csv_auto('{nodes_file}', delim='\t', header=true)
    """)

    print("✅ Loaded MediaDive data into memory")
    return conn


def find_hierarchical_ingredients(conn, ingredient_name):
    """
    Find media containing an ingredient, including hierarchical search.

    Searches:
    1. Direct: medium -> ingredient
    2. Hierarchical: medium -> solution -> ingredient
    """
    print(f"\n{'='*80}")
    print(f"Searching for: {ingredient_name}")
    print(f"{'='*80}")

    # Search 1: Direct ingredient in media
    print("\n--- TIER 1: Direct ingredients (medium -> ingredient) ---")
    direct_result = conn.execute("""
        SELECT
            e.subject as medium_id,
            e.object as ingredient_id,
            n.name as ingredient_name
        FROM edges e
        JOIN nodes n ON e.object = n.id
        WHERE e.subject LIKE 'mediadive.medium:%'
          AND e.predicate = 'biolink:has_part'
          AND (LOWER(n.name) LIKE ? OR e.object LIKE ?)
        LIMIT 10
    """, [f'%{ingredient_name.lower()}%', f'%{ingredient_name}%']).fetchdf()

    if len(direct_result) > 0:
        print(f"✅ Found {len(direct_result)} media with direct ingredient")
        print(direct_result.to_string())
    else:
        print("❌ No direct ingredients found")

    # Search 2: Hierarchical (medium -> solution -> ingredient)
    print("\n--- TIER 2: Hierarchical (medium -> solution -> ingredient) ---")
    hierarchical_result = conn.execute("""
        WITH media_solutions AS (
            -- Find all solutions in media
            SELECT
                e1.subject as medium_id,
                e1.object as solution_id,
                n1.name as solution_name
            FROM edges e1
            JOIN nodes n1 ON e1.object = n1.id
            WHERE e1.subject LIKE 'mediadive.medium:%'
              AND e1.predicate = 'biolink:has_part'
              AND e1.object LIKE 'mediadive.solution:%'
        ),
        solution_ingredients AS (
            -- Find all ingredients in solutions
            SELECT
                e2.subject as solution_id,
                e2.object as ingredient_id,
                n2.name as ingredient_name
            FROM edges e2
            JOIN nodes n2 ON e2.object = n2.id
            WHERE e2.subject LIKE 'mediadive.solution:%'
              AND e2.predicate = 'biolink:has_part'
              AND (LOWER(n2.name) LIKE ? OR e2.object LIKE ?)
        )
        SELECT
            ms.medium_id,
            ms.solution_id,
            ms.solution_name,
            si.ingredient_id,
            si.ingredient_name
        FROM media_solutions ms
        JOIN solution_ingredients si ON ms.solution_id = si.solution_id
        LIMIT 20
    """, [f'%{ingredient_name.lower()}%', f'%{ingredient_name}%']).fetchdf()

    if len(hierarchical_result) > 0:
        print(f"✅ Found {len(hierarchical_result)} media with ingredient via solutions")
        print(hierarchical_result.to_string())
    else:
        print("❌ No hierarchical ingredients found")

    return {
        "direct": direct_result,
        "hierarchical": hierarchical_result
    }


def analyze_trace_minerals(conn):
    """Analyze trace mineral and vitamin solutions."""
    print(f"\n{'='*80}")
    print("Analyzing Trace Mineral and Vitamin Solutions")
    print(f"{'='*80}")

    # Find all trace/vitamin solutions
    solutions = conn.execute("""
        SELECT id, name, category
        FROM nodes
        WHERE (LOWER(name) LIKE '%trace%' OR LOWER(name) LIKE '%vitamin%')
          AND (id LIKE 'mediadive.solution:%' OR id LIKE 'compound:%')
        LIMIT 20
    """).fetchdf()

    print(f"\n--- Found {len(solutions)} trace/vitamin solutions ---")
    print(solutions.to_string())

    # For a few solutions, show their ingredients
    print("\n--- Example: Ingredients in trace element solutions ---")
    for idx, row in solutions.head(3).iterrows():
        solution_id = row['id']
        if solution_id.startswith('mediadive.solution:'):
            ingredients = conn.execute("""
                SELECT
                    e.object as ingredient_id,
                    n.name as ingredient_name
                FROM edges e
                JOIN nodes n ON e.object = n.id
                WHERE e.subject = ?
                  AND e.predicate = 'biolink:has_part'
            """, [solution_id]).fetchdf()

            print(f"\n{row['name']} ({solution_id}):")
            if len(ingredients) > 0:
                print(f"  Contains {len(ingredients)} ingredients:")
                for _, ing in ingredients.iterrows():
                    print(f"    - {ing['ingredient_name']} ({ing['ingredient_id']})")
            else:
                print("  No ingredients found (may reference another medium)")


def count_media_using_solutions(conn):
    """Count how many media use solutions vs direct ingredients."""
    print(f"\n{'='*80}")
    print("Media Composition Statistics")
    print(f"{'='*80}")

    stats = conn.execute("""
        WITH media_parts AS (
            SELECT
                subject as medium_id,
                object as part_id,
                CASE
                    WHEN object LIKE 'mediadive.solution:%' THEN 'solution'
                    ELSE 'direct_ingredient'
                END as part_type
            FROM edges
            WHERE subject LIKE 'mediadive.medium:%'
              AND predicate = 'biolink:has_part'
        )
        SELECT
            part_type,
            COUNT(DISTINCT medium_id) as media_count,
            COUNT(*) as total_parts
        FROM media_parts
        GROUP BY part_type
    """).fetchdf()

    print(stats.to_string())

    # Get some examples
    print("\n--- Example: Medium with solutions ---")
    example = conn.execute("""
        SELECT
            e.subject as medium_id,
            e.object as solution_id,
            n.name as solution_name
        FROM edges e
        JOIN nodes n ON e.object = n.id
        WHERE e.subject = 'mediadive.medium:1004'
          AND e.predicate = 'biolink:has_part'
          AND e.object LIKE 'mediadive.solution:%'
    """).fetchdf()

    print(f"\nmediadive.medium:1004 contains {len(example)} solutions:")
    print(example.to_string())


def main():
    """Run investigation."""
    print("\n" + "="*80)
    print("HIERARCHICAL INGREDIENT INVESTIGATION")
    print("="*80)

    conn = load_mediadive_edges()
    if not conn:
        return

    # Analyze structure
    count_media_using_solutions(conn)
    analyze_trace_minerals(conn)

    # Test hierarchical search for some trace elements
    test_ingredients = [
        "biotin",
        "thiamine",
        "tungsten",
        "selenium",
        "molybdenum",
        "nickel",
        "cobalt"
    ]

    for ingredient in test_ingredients:
        find_hierarchical_ingredients(conn, ingredient)

    print("\n" + "="*80)
    print("KEY FINDINGS")
    print("="*80)
    print("""
1. ✅ MediaDive has hierarchical structure:
   - Medium has_part Solution
   - Solution has_part Ingredient

2. ✅ Trace minerals/vitamins are often in solutions, not directly in media

3. ✅ Current queries only search direct ingredients, missing hierarchical ones

4. 🔧 NEED TO FIX:
   - Update SQL queries to search hierarchically
   - Add solution expansion to ingredient search
   - Update validation logic to account for solutions
    """)

    conn.close()


if __name__ == "__main__":
    main()
