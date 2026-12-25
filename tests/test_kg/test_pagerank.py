"""Tests for the pure PageRank used by the centrality query (#232).

ensmallen 0.8.100 ships no PageRank, so ``calculate_centrality(algorithm=
"pagerank")`` computes it via :func:`pagerank_from_edges`. The helper is pure
numpy precisely so these tests run on machines where GRAPE cannot import
(e.g. arm64 mac, where the ensmallen wheel ships only x86 dylibs) — the GRAPE
end of the wiring is covered by test_agents/test_kg_reasoning_agent.py in CI.
"""

import numpy as np

from microgrowagents.kg.algorithms import pagerank_from_edges


def test_cycle_scores_uniformly():
    """A directed cycle is perfectly symmetric, so every node scores 1/n."""
    scores = pagerank_from_edges(3, np.array([[0, 1], [1, 2], [2, 0]]))
    assert np.allclose(scores, 1 / 3)


def test_scores_sum_to_one():
    edges = np.array([[0, 1], [0, 2], [1, 2], [3, 2]])
    scores = pagerank_from_edges(4, edges)
    assert np.isclose(scores.sum(), 1.0)


def test_sink_of_a_star_outranks_its_pointers():
    """Everyone points at node 0 — the defining PageRank ordering."""
    edges = np.array([[1, 0], [2, 0], [3, 0]])
    scores = pagerank_from_edges(4, edges)
    assert scores[0] > scores[1]
    assert np.allclose(scores[1:], scores[1])


def test_dangling_nodes_do_not_leak_mass():
    """Node 1 has no out-edges; its mass must redistribute, not vanish."""
    edges = np.array([[0, 1]])
    scores = pagerank_from_edges(3, edges)
    assert np.isclose(scores.sum(), 1.0)
    assert scores[1] > scores[2]  # 1 receives an edge, 2 receives nothing


def test_no_edges_is_uniform():
    scores = pagerank_from_edges(5, np.empty((0, 2), dtype=int))
    assert np.allclose(scores, 1 / 5)


def test_empty_graph_returns_empty_not_zerodivision():
    """calculate_centrality can reach here with an empty filtered graph;
    betweenness returns {} on the same input, so pagerank must not crash."""
    scores = pagerank_from_edges(0, np.empty((0, 2), dtype=int))
    assert scores.shape == (0,)


def test_duplicate_edges_weight_by_multiplicity():
    """The KG is a predicate-typed multigraph: two 0->1 edges must push twice
    the mass of one 0->2 edge, matching networkx MultiDiGraph PageRank. A
    future edge-list 'dedup cleanup' would silently change scores — this is
    the test that stops it."""
    multi = pagerank_from_edges(3, np.array([[0, 1], [0, 1], [0, 2]]))
    deduped = pagerank_from_edges(3, np.array([[0, 1], [0, 2]]))
    assert multi[1] > multi[2]
    assert np.allclose(deduped[1], deduped[2])
    assert not np.allclose(multi, deduped)


def test_matches_networkx_reference_values():
    """Pin against PageRank's canonical behaviour on an asymmetric graph.

    Reference computed independently (networkx.pagerank, damping 0.85) for
    the graph 0->1, 0->2, 1->2, 2->0. Loose tolerance: implementations differ
    in stopping rules, not in the fixpoint.
    """
    edges = np.array([[0, 1], [0, 2], [1, 2], [2, 0]])
    scores = pagerank_from_edges(3, edges)
    reference = np.array([0.3878, 0.2148, 0.3974])
    assert np.allclose(scores, reference, atol=1e-3)
