"""
Hierarchical Query Patterns for MediaDive.

MediaDive has a hierarchical structure where trace ingredients are often
defined in solutions rather than directly in media:

    Medium -> Solution -> Ingredient

This module provides query patterns that search hierarchically to find
all media containing an ingredient, whether direct or via solutions.

Author: MicroGrowAgents Team
Date: 2026-01-24
"""

# Hierarchical ingredient search query
# Finds media containing ingredient either directly OR via solutions
HIERARCHICAL_INGREDIENT_SEARCH = """
WITH RECURSIVE
-- Step 1: Find direct ingredients in media
direct_ingredients AS (
    SELECT DISTINCT
        mi.media_id,
        mi.ingredient_id,
        i.name as ingredient_name,
        mi.amount,
        mi.unit,
        'direct' as source_type,
        NULL as solution_name
    FROM media_ingredients mi
    JOIN ingredients i ON mi.ingredient_id = i.id
    WHERE (
        LOWER(i.name) LIKE ?
        OR i.id LIKE ?
        OR i.chebi_id LIKE ?
    )
),
-- Step 2: Find solutions in media (from MediaDive KG)
media_solutions AS (
    SELECT DISTINCT
        e.subject as media_id,
        e.object as solution_id,
        n.name as solution_name
    FROM kg_edges e
    JOIN kg_nodes n ON e.object = n.id
    WHERE e.subject LIKE 'mediadive.medium:%'
      AND e.predicate = 'biolink:has_part'
      AND e.object LIKE 'mediadive.solution:%'
),
-- Step 3: Find ingredients in those solutions
solution_ingredients AS (
    SELECT DISTINCT
        ms.media_id,
        e.object as ingredient_id,
        n.name as ingredient_name,
        ms.solution_name,
        'hierarchical' as source_type
    FROM media_solutions ms
    JOIN kg_edges e ON ms.solution_id = e.subject
    JOIN kg_nodes n ON e.object = n.id
    WHERE e.predicate = 'biolink:has_part'
      AND (
          LOWER(n.name) LIKE ?
          OR e.object LIKE ?
          OR e.object LIKE ?
      )
)
-- Combine both direct and hierarchical results
SELECT
    media_id,
    ingredient_id,
    ingredient_name,
    amount,
    unit,
    source_type,
    solution_name
FROM direct_ingredients
UNION ALL
SELECT
    media_id,
    ingredient_id,
    ingredient_name,
    NULL as amount,
    NULL as unit,
    source_type,
    solution_name
FROM solution_ingredients
ORDER BY source_type, media_id
"""

# Count media containing ingredient (hierarchical)
COUNT_MEDIA_WITH_INGREDIENT_HIERARCHICAL = """
WITH RECURSIVE
direct_count AS (
    SELECT COUNT(DISTINCT mi.media_id) as count
    FROM media_ingredients mi
    JOIN ingredients i ON mi.ingredient_id = i.id
    WHERE (
        LOWER(i.name) LIKE ?
        OR i.id LIKE ?
        OR i.chebi_id LIKE ?
    )
),
hierarchical_count AS (
    SELECT COUNT(DISTINCT ms.media_id) as count
    FROM kg_edges e_ms
    JOIN kg_nodes n_ms ON e_ms.object = n_ms.id
    JOIN kg_edges e_si ON e_ms.object = e_si.subject
    JOIN kg_nodes n_si ON e_si.object = n_si.id
    JOIN (
        SELECT id as media_id
        FROM kg_nodes
        WHERE id LIKE 'mediadive.medium:%'
    ) ms ON e_ms.subject = ms.media_id
    WHERE e_ms.predicate = 'biolink:has_part'
      AND e_ms.object LIKE 'mediadive.solution:%'
      AND e_si.predicate = 'biolink:has_part'
      AND (
          LOWER(n_si.name) LIKE ?
          OR e_si.object LIKE ?
          OR e_si.object LIKE ?
      )
)
SELECT
    (SELECT count FROM direct_count) as direct_media,
    (SELECT count FROM hierarchical_count) as hierarchical_media,
    (SELECT count FROM direct_count) + (SELECT count FROM hierarchical_count) as total_media
"""

# Get solution composition (what ingredients are in a solution)
GET_SOLUTION_COMPOSITION = """
SELECT
    e.object as ingredient_id,
    n.name as ingredient_name,
    n.category
FROM kg_edges e
JOIN kg_nodes n ON e.object = n.id
WHERE e.subject = ?
  AND e.predicate = 'biolink:has_part'
ORDER BY n.name
"""

# Find all solutions containing an ingredient
FIND_SOLUTIONS_WITH_INGREDIENT = """
SELECT DISTINCT
    e.subject as solution_id,
    n_sol.name as solution_name,
    e.object as ingredient_id,
    n_ing.name as ingredient_name
FROM kg_edges e
JOIN kg_nodes n_sol ON e.subject = n_sol.id
JOIN kg_nodes n_ing ON e.object = n_ing.id
WHERE e.subject LIKE 'mediadive.solution:%'
  AND e.predicate = 'biolink:has_part'
  AND (
      LOWER(n_ing.name) LIKE ?
      OR e.object LIKE ?
  )
ORDER BY solution_name
"""

# Find all media using a specific solution
FIND_MEDIA_USING_SOLUTION = """
SELECT DISTINCT
    e.subject as media_id,
    n.name as media_name
FROM kg_edges e
JOIN kg_nodes n ON e.subject = n.id
WHERE e.object = ?
  AND e.predicate = 'biolink:has_part'
  AND e.subject LIKE 'mediadive.medium:%'
ORDER BY media_id
"""

# Get all trace element/vitamin solutions
GET_TRACE_VITAMIN_SOLUTIONS = """
SELECT DISTINCT
    id,
    name,
    category
FROM kg_nodes
WHERE (
    LOWER(name) LIKE '%trace%'
    OR LOWER(name) LIKE '%vitamin%'
    OR LOWER(name) LIKE '%mineral%'
)
AND (
    id LIKE 'mediadive.solution:%'
    OR id LIKE 'compound:%solution%'
)
ORDER BY name
"""


def build_ingredient_search_params(ingredient_name: str) -> tuple:
    """
    Build parameter tuple for hierarchical ingredient search.

    Args:
        ingredient_name: Name or ID of ingredient to search for

    Returns:
        Tuple of 6 parameters (for direct and hierarchical search)

    Example:
        >>> params = build_ingredient_search_params("biotin")
        >>> # Returns: ('%biotin%', '%biotin%', '%biotin%', '%biotin%', '%biotin%', '%biotin%')
    """
    pattern = f"%{ingredient_name.lower()}%"
    return (pattern, pattern, pattern, pattern, pattern, pattern)


def explain_hierarchical_structure() -> str:
    """
    Explain MediaDive's hierarchical structure.

    Returns:
        Explanation text
    """
    return """
MediaDive Hierarchical Structure
================================

Many trace ingredients are defined in SOLUTIONS, not directly in media.

Structure:
    Medium (e.g., "Medium 1004")
      └─ has_part → Solution (e.g., "Wolin's vitamin solution")
           └─ has_part → Ingredient (e.g., "Biotin", "Thiamine")

Example:
    mediadive.medium:943
      └─ mediadive.solution:1038 (Seven vitamins solution)
           ├─ CHEBI:15956 (Biotin)
           ├─ CHEBI:17015 (Riboflavin)
           ├─ CHEBI:27470 (Folic acid)
           ├─ CHEBI:30961 (Pyridoxine)
           └─ ... (other vitamins)

Why This Matters:
- Direct search: "biotin" → 2 media
- Hierarchical search: "biotin" → 20+ media (via solutions)

Trace cofactors (PQQ, biotin, vitamins) are OFTEN in solutions!
Always use hierarchical queries to avoid missing them.
"""


# Query template mapping
HIERARCHICAL_QUERY_TEMPLATES = {
    "hierarchical_ingredient_search": HIERARCHICAL_INGREDIENT_SEARCH,
    "count_hierarchical": COUNT_MEDIA_WITH_INGREDIENT_HIERARCHICAL,
    "solution_composition": GET_SOLUTION_COMPOSITION,
    "solutions_with_ingredient": FIND_SOLUTIONS_WITH_INGREDIENT,
    "media_using_solution": FIND_MEDIA_USING_SOLUTION,
    "trace_vitamin_solutions": GET_TRACE_VITAMIN_SOLUTIONS,
}
