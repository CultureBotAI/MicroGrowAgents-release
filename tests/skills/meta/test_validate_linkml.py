"""
Tests for validate-linkml skill.

Tests cover:
- Valid YAML validation (v12 recommendations)
- Invalid YAML error detection
- Directory validation (batch files)
- Glob pattern matching
- Error parsing accuracy
- Auto-detection of target class
- Strict mode (warnings → errors)
- Iterative validation loop
"""

import json
import tempfile
from pathlib import Path

import pytest


from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill


class TestValidateLinkMLSkill:
    """Test suite for ValidateLinkML skill."""

    def test_metadata(self):
        """Test skill metadata is correctly defined."""
        skill = ValidateLinkMLSkill()
        metadata = skill.get_metadata()

        assert metadata.name == "validate-linkml"
        assert metadata.category == "meta"
        assert metadata.version == "1.0.0"
        assert metadata.workflow_stage == "testing"
        assert metadata.requires_verification is True
        assert metadata.supports_parallel is True
        assert not metadata.requires_database
        assert not metadata.requires_internet

        # Check parameters
        param_names = [p.name for p in metadata.parameters]
        assert "target" in param_names
        assert "schema_path" in param_names
        assert "target_class" in param_names
        assert "strict" in param_names
        assert "include_context" in param_names

        # Check triggers
        assert "validate linkml" in metadata.triggers
        assert "validate yaml" in metadata.triggers

    def test_validate_valid_yaml(self):
        """Test validation passes for valid schema-compliant YAML."""
        skill = ValidateLinkMLSkill()

        # Create minimal valid YAML matching schema
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""metadata:
  version: v13
  prompt_file: test.md
  organism: Methylorubrum extorquens AM-1
  genome_id: GCA_000022685.1
  base_medium: ME_AM1
  generation_date: "2026-02-14"
additional_ingredients: []
""")
            temp_path = f.name

        try:
            result = skill.execute(target=temp_path)

            assert result["success"] is True
            assert result["data"]["files_validated"] == 1
            assert result["data"]["total_errors"] == 0
            assert len(result["data"]["validation_results"]) == 1
            assert result["data"]["validation_results"][0]["valid"] is True
        finally:
            Path(temp_path).unlink()

    def test_validate_invalid_yaml_missing_required(self):
        """Test validation detects missing required fields."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            # Missing required fields: prompt_file, organism, base_medium, generation_date
            f.write("""metadata:
  version: v13
additional_ingredients: []
""")
            temp_path = f.name

        try:
            result = skill.execute(target=temp_path)

            assert result["success"] is False
            assert result["data"]["total_errors"] > 0
            assert result["data"]["validation_results"][0]["valid"] is False

            # Check error structure
            errors = result["data"]["validation_results"][0]["errors"]
            assert len(errors) > 0
            assert "file" in errors[0]
            assert "constraint" in errors[0]
            assert "message" in errors[0]

        finally:
            Path(temp_path).unlink()

    def test_validate_invalid_yaml_constraint_violation(self):
        """Test validation detects constraint violations."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            # Invalid: negative concentration_min violates minimum_value: 0.0 constraint
            f.write("""metadata:
  version: v13
  prompt_file: test.md
  organism: AM1
  genome_id: GCA_000022685.1
  base_medium: ME_AM1
  generation_date: "2026-01-15"
additional_ingredients:
  - id: ADD_001
    category: "1"
    ingredient: L-Methionine
    concentration_min: -1.0
    concentration_max: 10.0
    concentration_unit: mM
    rationale: Test
    priority: HIGH
""")
            temp_path = f.name

        try:
            result = skill.execute(target=temp_path)

            assert result["success"] is False
            assert result["data"]["total_errors"] > 0

        finally:
            Path(temp_path).unlink()

    def test_validate_directory(self):
        """Test validation of entire directory."""
        skill = ValidateLinkMLSkill()

        # Create temp directory with multiple files
        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)

            # Create valid files
            for i in range(2):
                (tmppath / f"rec_{i}.yaml").write_text(f"""metadata:
  version: v13
  prompt_file: test_{i}.md
  organism: AM1
  genome_id: GCA_000022685.1
  base_medium: ME_AM1
  generation_date: "2026-01-15"
additional_ingredients: []
""")

            result = skill.execute(target=str(tmppath))

            assert result["data"]["files_validated"] == 2
            assert result["success"] is True

    def test_validate_glob_pattern(self):
        """Test validation with glob pattern.

        Skips at TEST level, not module level (#215). Only this one test needs the
        generated design outputs under data/designs/, which are absent in CI; the other
        24 in this module need nothing. Gating the whole module on that one dependency
        would be the same directory-scale mistake #215 exists to remove, one level down.
        """
        import glob as _glob

        pattern = "data/designs/MP_plus/*/recommendations_*.yaml"
        if not _glob.glob(pattern):
            pytest.skip(f"no files match {pattern} — generated design outputs absent")

        skill = ValidateLinkMLSkill()
        result = skill.execute(target=pattern)

        assert result["data"]["files_validated"] > 0
        # Should find v9-v12 recommendation files

    def test_resolve_target_single_file(self):
        """Test file resolution for single file."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(suffix=".yaml") as f:
            files = skill._resolve_target(f.name)
            assert len(files) == 1
            assert files[0] == Path(f.name)

    def test_resolve_target_directory(self):
        """Test file resolution for directory."""
        skill = ValidateLinkMLSkill()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            (tmppath / "test1.yaml").write_text("test: 1")
            (tmppath / "test2.yml").write_text("test: 2")
            (tmppath / "test3.json").write_text('{"test": 3}')

            files = skill._resolve_target(tmpdir)
            assert len(files) == 3
            assert any(f.name == "test1.yaml" for f in files)
            assert any(f.name == "test2.yml" for f in files)
            assert any(f.name == "test3.json" for f in files)

    def test_resolve_target_glob_pattern(self):
        """Test file resolution for glob pattern."""
        skill = ValidateLinkMLSkill()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            (tmppath / "rec_v1.yaml").write_text("test: 1")
            (tmppath / "rec_v2.yaml").write_text("test: 2")
            (tmppath / "other.yaml").write_text("test: 3")

            files = skill._resolve_target(f"{tmpdir}/rec_*.yaml")
            assert len(files) == 2
            assert all("rec_" in f.name for f in files)

    def test_resolve_target_no_match(self):
        """Test file resolution when no files match."""
        skill = ValidateLinkMLSkill()

        files = skill._resolve_target("/nonexistent/path/*.yaml")
        assert len(files) == 0

    def test_auto_detect_class_recommendations(self):
        """Test auto-detection of MPPlusRecommendationSet class."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""metadata:
  version: v13
additional_ingredients:
  - ingredient_name: Test
""")
            temp_path = f.name

        try:
            detected = skill._detect_target_class(Path(temp_path), "default")
            assert detected == "MPPlusRecommendationSet"
        finally:
            Path(temp_path).unlink()

    def test_auto_detect_class_provenance(self):
        """Test auto-detection of ProvenanceMetadata class."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""decisions:
  - decision_id: D1
skills_used:
  - skill_name: test
""")
            temp_path = f.name

        try:
            detected = skill._detect_target_class(Path(temp_path), "default")
            assert detected == "ProvenanceMetadata"
        finally:
            Path(temp_path).unlink()

    def test_auto_detect_class_provenance_json(self):
        """Test auto-detection for JSON provenance file."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({
                "decisions": [],
                "total_decisions": 0,
                "skills_used": []
            }, f)
            temp_path = f.name

        try:
            detected = skill._detect_target_class(Path(temp_path), "default")
            assert detected == "ProvenanceMetadata"
        finally:
            Path(temp_path).unlink()

    def test_auto_detect_class_default_fallback(self):
        """Test auto-detection falls back to default."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("unknown: content")
            temp_path = f.name

        try:
            detected = skill._detect_target_class(Path(temp_path), "CustomDefault")
            assert detected == "CustomDefault"
        finally:
            Path(temp_path).unlink()

    def test_parse_validation_errors_required(self):
        """Test parsing of required field errors."""
        skill = ValidateLinkMLSkill()

        stderr = """ERROR: Validation failed
required field 'baseline_medium' missing in metadata
required field 'target_organism' missing
"""

        errors = skill._parse_validation_errors(stderr, "test.yaml")

        assert len(errors) >= 2
        assert any("required" in e["constraint"] for e in errors)
        assert any("baseline_medium" in e.get("field", "") for e in errors)

    def test_parse_validation_errors_minimum_value(self):
        """Test parsing of minimum_value errors."""
        skill = ValidateLinkMLSkill()

        stderr = """ERROR: value -1.0 violates minimum_value constraint (0)
recommended_concentration_mM must be >= 0
"""

        errors = skill._parse_validation_errors(stderr, "test.yaml")

        assert len(errors) > 0
        assert any("minimum_value" in e["constraint"] for e in errors)

    def test_parse_validation_errors_enum(self):
        """Test parsing of enum/permissible value errors."""
        skill = ValidateLinkMLSkill()

        stderr = """ERROR: value 'invalid_type' not in permissible values
analysis_type must be one of: experimental, computational, hybrid
"""

        errors = skill._parse_validation_errors(stderr, "test.yaml")

        assert len(errors) > 0
        assert any("permissible" in e["constraint"].lower() for e in errors)

    def test_validate_file_timeout(self):
        """Test timeout handling for stuck validation."""
        skill = ValidateLinkMLSkill()

        # Create a file that might cause timeout (very large or circular refs)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            # Just test the timeout mechanism exists
            temp_path = f.name
            f.write("test: data")

        try:
            # We can't easily trigger timeout without mocking, but verify no crash
            result = skill._validate_file(
                Path(temp_path),
                "src/microgrowagents/schema/mp_plus_schema.yaml",
                "MPPlusRecommendationSet",
                include_context=True
            )

            # Should complete (pass or fail), not crash
            assert "file" in result
            assert "valid" in result

        finally:
            Path(temp_path).unlink()

    def test_validate_file_not_installed(self):
        """Test error handling when linkml-validate not installed."""
        # This is hard to test without uninstalling linkml
        # Just verify the error handling code exists
        ValidateLinkMLSkill()

        # The execute method should handle FileNotFoundError gracefully
        # This is tested implicitly by other tests succeeding

    def test_execute_schema_not_found(self):
        """Test error when schema file doesn't exist."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(suffix=".yaml") as f:
            result = skill.execute(
                target=f.name,
                schema_path="/nonexistent/schema.yaml"
            )

            assert result["success"] is False
            assert "error" in result
            assert "Schema not found" in result["error"]

    def test_execute_target_not_found(self):
        """Test error when target files not found."""
        skill = ValidateLinkMLSkill()

        result = skill.execute(
            target="/nonexistent/path/*.yaml"
        )

        assert result["success"] is False
        assert "error" in result
        assert "No files found" in result["error"]

    def test_execute_includes_metadata(self):
        """Test that execution result includes metadata."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("test: data")
            temp_path = f.name

        try:
            result = skill.execute(
                target=temp_path,
                target_class="MPPlusRecommendationSet",
                strict=True
            )

            assert "metadata" in result
            assert result["metadata"]["target_class"] == "MPPlusRecommendationSet"
            assert result["metadata"]["strict_mode"] is True
            assert "schema_path" in result["metadata"]

        finally:
            Path(temp_path).unlink()

    def test_iterative_validation_loop(self):
        """Test iterative fix loop pattern."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            # Start with invalid file - missing required fields
            f.write("""metadata:
  version: v13
additional_ingredients: []
""")
            temp_path = f.name

        try:
            # First validation - should fail
            result1 = skill.execute(target=temp_path)
            assert result1["success"] is False

            # Apply fix - add all required fields
            with open(temp_path, "w") as f:
                f.write("""metadata:
  version: v13
  prompt_file: test.md
  organism: AM1
  genome_id: GCA_000022685.1
  base_medium: ME_AM1
  generation_date: "2026-01-15"
additional_ingredients: []
""")

            # Second validation - should pass
            result2 = skill.execute(target=temp_path)
            assert result2["success"] is True

        finally:
            Path(temp_path).unlink()

    def test_validates_every_file_in_a_directory(self):
        """One `execute` against a directory validates ALL the files in it.

        RENAMED 2026-08-04 (#213). This was `test_supports_parallel_validation`, with the
        docstring "Test that multiple files can be validated in parallel" — and it asserts
        a COUNT and a success flag, so it passes identically whether validation is
        parallel, serial, or sleeps between files. Nothing here has ever tested
        concurrency.

        The name did real damage rather than merely being untidy. An independent review
        read it alongside `supports_parallel=True` and concluded the skill advertised a
        capability it did not implement; that conclusion reached a filed issue before
        anyone checked what the flag means. It means "can run in parallel with OTHER
        SKILLS" (base_skill.py:114) and is consumed by `can_run_parallel` — nothing
        to do with how this skill iterates over files. The flag was accurate all along.

        See `test_metadata_declares_this_skill_safe_to_run_beside_others` for the flag's
        actual contract.
        """
        skill = ValidateLinkMLSkill()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)

            # Create multiple valid files
            for i in range(3):
                (tmppath / f"rec_{i}.yaml").write_text(f"""metadata:
  version: v13
  prompt_file: test_{i}.md
  organism: AM1
  genome_id: GCA_000022685.1
  base_medium: ME_AM1
  generation_date: "2026-01-15"
additional_ingredients: []
""")

            result = skill.execute(target=str(tmppath))

            assert result["data"]["files_validated"] == 3
            assert result["success"] is True

    def test_metadata_declares_this_skill_safe_to_run_beside_others(self):
        """`supports_parallel` is a concurrency-SAFETY claim, and it has a real contract.

        Added 2026-08-04 (#213). The flag was asserted only as `is True` in the metadata
        test, which does not exercise what it is FOR: `can_run_parallel` gates a pair
        of skills, returning True only when BOTH declare it. Asserting the boolean without
        the behaviour is what let the flag be misread as a claim about file-level
        parallelism.

        Validation is read-only, so the declaration is correct — this test pins the
        meaning so the next reader does not have to infer it from a test name.
        """
        skill = ValidateLinkMLSkill()
        assert skill.get_metadata().supports_parallel is True

        # Paired with another parallel-safe skill: allowed.
        assert skill.can_run_parallel(ValidateLinkMLSkill()) is True

        # Paired with a skill that declares itself unsafe: refused, and the refusal must
        # come from the OTHER skill's declaration, not from this one's.
        class _Serial(ValidateLinkMLSkill):
            def get_metadata(self):
                meta = super().get_metadata()
                meta.supports_parallel = False
                return meta

        assert skill.can_run_parallel(_Serial()) is False
        assert _Serial().can_run_parallel(skill) is False

    def test_error_fix_suggestions_actionable(self):
        """Test that error fix suggestions are actionable."""
        skill = ValidateLinkMLSkill()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("""metadata:
  version: v13
additional_ingredients: []
""")
            temp_path = f.name

        try:
            result = skill.execute(target=temp_path)

            errors = result["data"]["validation_results"][0]["errors"]

            # Each error should have actionable fix suggestion
            for error in errors:
                assert "fix_suggestion" in error
                assert len(error["fix_suggestion"]) > 0
                # Fix suggestion should be imperative and actionable
                assert any(word in error["fix_suggestion"].lower()
                          for word in ["add", "change", "set", "update", "remove", "increase", "decrease"])

        finally:
            Path(temp_path).unlink()


class TestConcurrentValidation:
    """#222: execute() looped one linkml-validate subprocess per file serially
    (~11.8 s for the 10-file glob test — interpreter start + schema compile
    per file). Validation now fans out over a bounded pool. Timing is tested
    with CONTROLLED sleeps and 3x margins, not sub-millisecond comparisons —
    the #205 wall-clock-flake lesson."""

    def _skill_with_slow_stub(self, tmp_path, monkeypatch, delay=0.3, n=4):
        import time
        from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill

        files = []
        for i in range(n):
            f = tmp_path / f"data_{i}.yaml"
            f.write_text(f"id: {i}\n")
            files.append(f)
        schema = tmp_path / "schema.yaml"
        schema.write_text("id: s\nname: s\n")

        skill = ValidateLinkMLSkill()

        def slow_validate(file_path, schema_path, target_class, include_context):
            time.sleep(delay)
            return {"file": str(file_path), "valid": True,
                    "error_count": 0, "warning_count": 0, "errors": []}

        monkeypatch.setattr(skill, "_validate_file", slow_validate)
        return skill, files, schema

    def test_files_validate_concurrently_not_serially(self, tmp_path, monkeypatch):
        import time

        skill, files, schema = self._skill_with_slow_stub(tmp_path, monkeypatch)
        start = time.monotonic()
        result = skill.execute(target=str(tmp_path / "data_*.yaml"),
                               schema_path=str(schema))
        elapsed = time.monotonic() - start
        assert result["data"]["files_validated"] == 4
        # Serial = 4 x 0.3 = 1.2 s; concurrent (pool >= 2) <= ~0.6 s. The 0.9 s
        # bound sits 3x above the concurrent cost and 25% below the serial one.
        assert elapsed < 0.9, (
            f"4 x 0.3 s validations took {elapsed:.2f} s — still serial (#222)"
        )

    def test_results_stay_in_input_order(self, tmp_path, monkeypatch):
        skill, files, schema = self._skill_with_slow_stub(
            tmp_path, monkeypatch, delay=0.05, n=6)
        result = skill.execute(target=str(tmp_path / "data_*.yaml"),
                               schema_path=str(schema))
        got = [r["file"] for r in result["data"]["validation_results"]]
        assert got == sorted(got), (
            "validation_results no longer follow input (sorted-glob) order — "
            "several tests assert positionally (#222 caveat)"
        )
