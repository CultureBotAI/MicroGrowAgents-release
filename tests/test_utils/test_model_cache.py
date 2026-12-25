"""Test model cache utilities."""

import json
import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from microgrowagents.utils.model_cache import ModelCache


pytestmark = pytest.mark.usefixtures("isolated_working_directory")

# ==================================================================
# INITIALIZATION TESTS
# ==================================================================


def test_model_cache_init_default():
    """Test ModelCache initialization with default paths."""
    cache = ModelCache()
    assert cache.db_path == Path("data/processed/microgrow.duckdb")
    assert cache.models_dir == Path("data/processed/models")


def test_model_cache_init_custom_paths(tmp_path):
    """Test ModelCache initialization with custom paths."""
    db_path = tmp_path / "test.duckdb"
    models_dir = tmp_path / "models"
    cache = ModelCache(db_path, models_dir)
    assert cache.db_path == db_path
    assert cache.models_dir == models_dir


def test_model_cache_creates_directories(tmp_path):
    """Test that model directories are created on initialization."""
    models_dir = tmp_path / "models"
    assert not models_dir.exists()

    ModelCache(models_dir=models_dir)

    # Check that all tool directories were created
    assert (models_dir / "carveme").exists()
    assert (models_dir / "modelseed").exists()
    assert (models_dir / "gapseq").exists()
    assert (models_dir / "consensus").exists()
    assert (models_dir / "cache").exists()


# ==================================================================
# MODEL PATH TESTS
# ==================================================================


def test_get_model_path_default_version():
    """Test getting model path with default version."""
    cache = ModelCache()
    path = cache.get_model_path("SAMN31331780", "carveme")
    assert path == Path("data/processed/models/carveme/SAMN31331780_carveme_v1.xml")


def test_get_model_path_custom_version():
    """Test getting model path with custom version."""
    cache = ModelCache()
    path = cache.get_model_path("SAMN31331780", "carveme", version=3)
    assert path == Path("data/processed/models/carveme/SAMN31331780_carveme_v3.xml")


def test_get_model_path_different_tools():
    """Test getting paths for different tools."""
    cache = ModelCache()

    path_carveme = cache.get_model_path("SAMN31331780", "carveme")
    path_modelseed = cache.get_model_path("SAMN31331780", "modelseed")
    path_gapseq = cache.get_model_path("SAMN31331780", "gapseq")

    assert "carveme" in str(path_carveme)
    assert "modelseed" in str(path_modelseed)
    assert "gapseq" in str(path_gapseq)


def test_model_exists_false(tmp_path):
    """Test model_exists when file doesn't exist."""
    models_dir = tmp_path / "models"
    cache = ModelCache(models_dir=models_dir)
    assert cache.model_exists("SAMN31331780", "carveme") is False


def test_model_exists_true(tmp_path):
    """Test model_exists when file exists."""
    models_dir = tmp_path / "models"
    cache = ModelCache(models_dir=models_dir)

    # Create a model file
    model_path = cache.get_model_path("SAMN31331780", "carveme")
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text("<?xml version='1.0'?><sbml></sbml>")

    assert cache.model_exists("SAMN31331780", "carveme") is True


# ==================================================================
# SAVE MODEL METADATA TESTS
# ==================================================================


def test_save_model_metadata_no_tables_error(tmp_path):
    """Test that save fails if GEM tables don't exist."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path)

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = (0,)  # No tables
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        with pytest.raises(RuntimeError) as exc_info:
            cache.save_model_metadata(
                genome_id="SAMN31331780",
                tool="carveme",
                file_path=Path("model.xml"),
                num_reactions=1500,
                num_metabolites=1200,
                num_genes=800,
                fba_feasible=True,
                max_growth_rate=0.5
            )
        assert "GEM tables not found" in str(exc_info.value)
        assert "migrate" in str(exc_info.value).lower()


def test_save_model_metadata_success(tmp_path):
    """Test successful metadata save."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path, models_dir=tmp_path / "models")

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = (1,)  # Tables exist
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        model_id = cache.save_model_metadata(
            genome_id="SAMN31331780",
            tool="carveme",
            file_path=Path("model.xml"),
            num_reactions=1500,
            num_metabolites=1200,
            num_genes=800,
            fba_feasible=True,
            max_growth_rate=0.5,
            reconstruction_params={"universe": "bigg"}
        )

    assert model_id == "SAMN31331780_carveme_v1"

    # Check JSON cache was created
    cache_file = cache.cache_dir / f"{model_id}.json"
    assert cache_file.exists()

    # Verify JSON content
    with open(cache_file) as f:
        metadata = json.load(f)
    assert metadata["genome_id"] == "SAMN31331780"
    assert metadata["reconstruction_tool"] == "carveme"
    assert metadata["num_reactions"] == 1500
    assert metadata["fba_feasible"] is True


# ==================================================================
# GET MODEL METADATA TESTS
# ==================================================================


def test_get_model_metadata_from_json_cache(tmp_path):
    """Test getting metadata from JSON cache."""
    cache = ModelCache(models_dir=tmp_path / "models")

    # Create JSON cache
    metadata = {
        "model_id": "SAMN31331780_carveme_v1",
        "genome_id": "SAMN31331780",
        "reconstruction_tool": "carveme",
        "num_reactions": 1500,
        "fba_feasible": True
    }
    cache_file = cache.cache_dir / "SAMN31331780_carveme_v1.json"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_file, "w") as f:
        json.dump(metadata, f)

    result = cache.get_model_metadata("SAMN31331780", "carveme")
    assert result is not None
    assert result["genome_id"] == "SAMN31331780"
    assert result["num_reactions"] == 1500


def test_get_model_metadata_from_database(tmp_path):
    """Test getting metadata from database when JSON cache doesn't exist."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path, models_dir=tmp_path / "models")

    mock_data = (
        "SAMN31331780_carveme_v1",
        "SAMN31331780",
        "carveme",
        "/path/to/model.xml",
        1500,
        1200,
        800,
        True,
        0.5,
        '{"universe": "bigg"}',
        "2024-01-15 10:30:00"
    )

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        result = cache.get_model_metadata("SAMN31331780", "carveme")
        assert result is not None
        assert result["genome_id"] == "SAMN31331780"
        assert result["num_reactions"] == 1500
        assert result["reconstruction_params"]["universe"] == "bigg"


def test_get_model_metadata_not_found(tmp_path):
    """Test getting metadata when model doesn't exist."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path, models_dir=tmp_path / "models")

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchone.return_value = None
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        result = cache.get_model_metadata("NONEXISTENT", "carveme")
        assert result is None


# ==================================================================
# LIST MODELS TESTS
# ==================================================================


def test_list_models_empty(tmp_path):
    """Test listing models when none exist."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path)

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        models = cache.list_models()
        assert models == []


def test_list_models_with_data(tmp_path):
    """Test listing models with mock data."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path)

    mock_data = [
        ("SAMN31331780_carveme_v1", "SAMN31331780", "carveme", "/path1.xml", 1500, 1200, 800, True, 0.5, "2024-01-15"),
        ("SAMN31331780_modelseed_v1", "SAMN31331780", "modelseed", "/path2.xml", 1600, 1300, 850, True, 0.6, "2024-01-16"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        models = cache.list_models()
        assert len(models) == 2
        assert models[0]["model_id"] == "SAMN31331780_carveme_v1"
        assert models[1]["model_id"] == "SAMN31331780_modelseed_v1"


def test_list_models_filtered_by_genome(tmp_path):
    """Test listing models filtered by genome ID."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path)

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        cache.list_models(genome_id="SAMN31331780")
        # Verify that SQL includes genome_id filter
        call_args = mock_conn.execute.call_args
        assert "genome_id = ?" in call_args[0][0]


def test_list_models_filtered_by_tool(tmp_path):
    """Test listing models filtered by tool."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path)

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        cache.list_models(tool="carveme")
        # Verify that SQL includes tool filter
        call_args = mock_conn.execute.call_args
        assert "reconstruction_tool = ?" in call_args[0][0]


# ==================================================================
# CLEAR CACHE TESTS
# ==================================================================


def test_clear_cache_empty(tmp_path):
    """Test clearing cache when no models exist."""
    db_path = tmp_path / "test.duckdb"
    cache = ModelCache(db_path=db_path, models_dir=tmp_path / "models")

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = []
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        count = cache.clear_cache()
        assert count == 0


def test_clear_cache_with_files(tmp_path):
    """Test clearing cache with actual files."""
    db_path = tmp_path / "test.duckdb"
    models_dir = tmp_path / "models"
    cache = ModelCache(db_path=db_path, models_dir=models_dir)

    # Create mock model files
    model_path1 = cache.get_model_path("SAMN31331780", "carveme")
    model_path1.parent.mkdir(parents=True, exist_ok=True)
    model_path1.write_text("model1")

    model_path2 = cache.get_model_path("SAMN31331780", "modelseed")
    model_path2.parent.mkdir(parents=True, exist_ok=True)
    model_path2.write_text("model2")

    # Create JSON cache files
    cache_file1 = cache.cache_dir / "SAMN31331780_carveme_v1.json"
    cache_file1.write_text("{}")
    cache_file2 = cache.cache_dir / "SAMN31331780_modelseed_v1.json"
    cache_file2.write_text("{}")

    # Mock database
    mock_data = [
        {"model_id": "SAMN31331780_carveme_v1", "file_path": str(model_path1)},
        {"model_id": "SAMN31331780_modelseed_v1", "file_path": str(model_path2)},
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = [
        (m["model_id"], "SAMN31331780", "carveme", m["file_path"], 1500, 1200, 800, True, 0.5, "2024-01-15")
        for m in mock_data
    ]
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        count = cache.clear_cache()
        assert count == 2

    # Verify files were deleted
    assert not model_path1.exists()
    assert not model_path2.exists()
    assert not cache_file1.exists()
    assert not cache_file2.exists()


def test_clear_cache_filtered_by_tool(tmp_path):
    """Test clearing cache filtered by tool."""
    db_path = tmp_path / "test.duckdb"
    models_dir = tmp_path / "models"
    cache = ModelCache(db_path=db_path, models_dir=models_dir)

    # Create mock model file
    model_path = cache.get_model_path("SAMN31331780", "carveme")
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text("model")

    mock_data = [
        ("SAMN31331780_carveme_v1", "SAMN31331780", "carveme", str(model_path), 1500, 1200, 800, True, 0.5, "2024-01-15"),
    ]

    mock_conn = Mock()
    mock_conn.execute.return_value.fetchall.return_value = mock_data
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=False)

    with patch("duckdb.connect", return_value=mock_conn):
        count = cache.clear_cache(tool="carveme")
        assert count == 1
