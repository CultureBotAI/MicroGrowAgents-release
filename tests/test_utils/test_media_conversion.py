"""Test media conversion utilities."""

from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.utils.media_conversion import MediaConverter, mp_medium_to_cobra_constraints


# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_media_converter_init_default():
    """Test MediaConverter initialization with default path."""
    converter = MediaConverter()
    assert converter.db_path == Path("data/processed/microgrow.duckdb")


def test_media_converter_init_custom_path(tmp_path):
    """Test MediaConverter initialization with custom path."""
    db_path = tmp_path / "test.duckdb"
    converter = MediaConverter(db_path)
    assert converter.db_path == db_path


# ==================================================================
# COMPOUND MAPPING TESTS
# ==================================================================


def test_media_converter_has_compound_mapping():
    """Test that MediaConverter has compound mapping."""
    converter = MediaConverter()
    assert hasattr(converter, "COMPOUND_MAPPING")
    assert isinstance(converter.COMPOUND_MAPPING, dict)
    assert len(converter.COMPOUND_MAPPING) > 0


def test_media_converter_glucose_mapping():
    """Test glucose mapping."""
    converter = MediaConverter()
    assert "CHEBI:17234" in converter.COMPOUND_MAPPING
    assert converter.COMPOUND_MAPPING["CHEBI:17234"] == "EX_glc__D_e"


def test_media_converter_oxygen_mapping():
    """Test oxygen mapping."""
    converter = MediaConverter()
    assert "CHEBI:15379" in converter.COMPOUND_MAPPING
    assert converter.COMPOUND_MAPPING["CHEBI:15379"] == "EX_o2_e"


def test_map_to_exchange_reaction_direct():
    """Test direct mapping from ingredient ID."""
    converter = MediaConverter()
    rxn = converter.map_to_exchange_reaction("CHEBI:17234", "glucose")
    assert rxn == "EX_glc__D_e"


def test_map_to_exchange_reaction_unmapped():
    """Test unmapped compound returns None."""
    converter = MediaConverter()
    rxn = converter.map_to_exchange_reaction("CHEBI:99999", "unknown")
    assert rxn is None


def test_expand_compound_mapping():
    """Test adding new compound mapping."""
    converter = MediaConverter()
    converter.expand_compound_mapping("CHEBI:12345", "EX_custom_e")
    assert "CHEBI:12345" in converter.COMPOUND_MAPPING
    assert converter.COMPOUND_MAPPING["CHEBI:12345"] == "EX_custom_e"


# ==================================================================
# FLUX BOUND CONVERSION TESTS
# ==================================================================


def test_mmol_to_flux_bound_positive_conc():
    """Test conversion of positive concentration to flux bound."""
    converter = MediaConverter()
    bound = converter.mmol_to_flux_bound(10.0)
    assert bound == -10.0  # Negative for uptake


def test_mmol_to_flux_bound_zero_conc():
    """Test conversion of zero concentration."""
    converter = MediaConverter()
    bound = converter.mmol_to_flux_bound(0.0)
    assert bound == -1000.0  # Default to unlimited


def test_mmol_to_flux_bound_large_conc():
    """Test that very large concentrations are capped."""
    converter = MediaConverter()
    bound = converter.mmol_to_flux_bound(5000.0)
    assert bound == -1000.0  # Capped at maximum


def test_mmol_to_flux_bound_secretion():
    """Test conversion for secretion (not uptake)."""
    converter = MediaConverter()
    bound = converter.mmol_to_flux_bound(10.0, uptake=False)
    assert bound == 10.0  # Positive for secretion


# ==================================================================
# DATABASE QUERY TESTS (Mocked)
# ==================================================================


def test_get_medium_ingredients_empty_result():
    """Test getting ingredients when medium doesn't exist."""
    converter = MediaConverter()

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        ingredients = converter.get_medium_ingredients("NonexistentMedium")
        assert ingredients == []


def test_get_medium_ingredients_with_data():
    """Test getting ingredients with mock data."""
    converter = MediaConverter()

    mock_data = [
        ("CHEBI:17234", 10.0, "D-glucose"),
        ("CHEBI:15379", 20.0, "oxygen"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        ingredients = converter.get_medium_ingredients("MP")
        assert len(ingredients) == 2
        assert ingredients[0][0] == "CHEBI:17234"
        assert ingredients[0][1] == 10.0
        assert ingredients[0][2] == "D-glucose"


# ==================================================================
# EXCHANGE CONSTRAINTS TESTS (Mocked)
# ==================================================================


def test_get_exchange_constraints_adds_default_oxygen():
    """Test that default oxygen is added if not in medium."""
    converter = MediaConverter()

    # Mock ingredients without oxygen
    mock_data = [
        ("CHEBI:17234", 10.0, "D-glucose"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        with patch("builtins.print"):  # Suppress unmapped warnings
            constraints = converter.get_exchange_constraints("MP")
            # Should have glucose + default oxygen
            assert "EX_o2_e" in constraints
            assert constraints["EX_o2_e"] == -1000.0


def test_get_exchange_constraints_mapped_compounds():
    """Test conversion of mapped compounds."""
    converter = MediaConverter()

    mock_data = [
        ("CHEBI:17234", 10.0, "D-glucose"),
        ("CHEBI:15379", 20.0, "oxygen"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        with patch("builtins.print"):
            constraints = converter.get_exchange_constraints("MP")
            assert "EX_glc__D_e" in constraints
            assert "EX_o2_e" in constraints
            assert constraints["EX_glc__D_e"] == -10.0
            assert constraints["EX_o2_e"] == -20.0


def test_get_exchange_constraints_unmapped_warning(capsys):
    """Test that unmapped compounds generate warnings."""
    converter = MediaConverter()

    mock_data = [
        ("CHEBI:99999", 5.0, "unknown_compound"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        converter.get_exchange_constraints("MP")
        captured = capsys.readouterr()
        assert "Unmapped compound" in captured.out
        assert "CHEBI:99999" in captured.out


# ==================================================================
# CONVENIENCE FUNCTION TEST
# ==================================================================


def test_mp_medium_to_cobra_constraints_function():
    """Test convenience function."""
    mock_data = [
        ("CHEBI:17234", 10.0, "D-glucose"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        with patch("builtins.print"):
            constraints = mp_medium_to_cobra_constraints("MP")
            assert isinstance(constraints, dict)
            assert "EX_glc__D_e" in constraints or "EX_o2_e" in constraints


# ==================================================================
# ERROR HANDLING TESTS
# ==================================================================


def test_get_exchange_constraints_custom_default_bound():
    """Test custom default bound parameter."""
    converter = MediaConverter()

    mock_data = []
    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        constraints = converter.get_exchange_constraints("MP", default_bound=500.0)
        # Should have oxygen with custom default
        assert "EX_o2_e" in constraints
        assert constraints["EX_o2_e"] == -500.0
