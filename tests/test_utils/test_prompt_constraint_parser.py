"""
Tests for PromptConstraintParser.

Validates extraction of constraints from prompt files.
"""

import pytest
from microgrowagents.utils.prompt_constraint_parser import (
    PromptConstraintParser,
    PromptConstraints,
)


class TestPromptConstraintParser:
    """Test suite for prompt constraint parsing."""

    @pytest.fixture
    def parser(self):
        """Create parser instance."""
        return PromptConstraintParser()

    @pytest.fixture
    def sample_prompt_content(self):
        """Sample prompt content with constraints."""
        return """
# Media Optimization Prompt

## Excluded Ingredients

The following ingredients should NOT be included:

✗ **CaCl₂** (calcium) - Removed per experimental requirements
✗ **Citrate** - Chelates lanthanides, reducing bioavailability
✗ **EDTA** - Strong chelator, avoid with metal ions

## Concentration Limits

- **Calcium**: No Ca²⁺ source; do not increase Ca above 3 µM
- **Neodymium**: Use 5-10 µM range for XoxF activation
- **Citrate**: If used, keep below 5 mM to avoid Ln³⁺ chelation

## Validation Checklist

Use this checklist to validate recommendations:

[ ] **No Ca²⁺ source:** Ingredient does not contain Ca
[ ] **Lanthanide present:** Includes Nd, La, Ce, or Pr
[ ] **Concentration range valid:** Within specified limits
[ ] **No over-chelation:** Citrate < 5 mM if lanthanides present

## Additional Notes

Ensure formulation supports lanthanide-dependent growth.
"""

    def test_parse_excluded_ingredients(self, parser, sample_prompt_content):
        """
        Test extraction of excluded ingredients from prompt.
        """
        constraints = parser.parse(sample_prompt_content)

        assert len(constraints.excluded_ingredients) >= 3

        # Normalize for comparison (remove subscripts, make uppercase)
        normalized = [e.replace('₂', '2').replace('²', '2').upper() for e in constraints.excluded_ingredients]

        assert "CACL2" in normalized
        assert "CITRATE" in normalized
        assert "EDTA" in normalized

    def test_parse_concentration_limits(self, parser, sample_prompt_content):
        """
        Test extraction of concentration limits from prompt.
        """
        constraints = parser.parse(sample_prompt_content)

        assert len(constraints.concentration_limits) > 0

        # Check calcium limit
        ca_limits = [
            lim for lim in constraints.concentration_limits
            if "calcium" in lim["ingredient"].lower() or "ca" in lim["ingredient"].lower()
        ]
        assert len(ca_limits) > 0
        ca_limit = ca_limits[0]
        assert ca_limit["max"] <= 3 or ca_limit["max"] <= 10  # Either 3 µM or 10 µM

    def test_parse_validation_checklist(self, parser, sample_prompt_content):
        """
        Test extraction of validation checklist items.
        """
        constraints = parser.parse(sample_prompt_content)

        assert len(constraints.validation_rules) >= 4

        # Check for specific rules
        rule_texts = [rule["description"].lower() for rule in constraints.validation_rules]

        # Should have rule about no calcium
        assert any("ca" in text and "no" in text for text in rule_texts)

        # Should have rule about lanthanides
        assert any("lanthanide" in text for text in rule_texts)

    def test_parse_from_file(self, parser, tmp_path, sample_prompt_content):
        """
        Test parsing from actual file.
        """
        # Create temporary prompt file
        prompt_file = tmp_path / "test_prompt.md"
        prompt_file.write_text(sample_prompt_content)

        constraints = parser.parse_file(str(prompt_file))

        assert isinstance(constraints, PromptConstraints)
        assert len(constraints.excluded_ingredients) > 0

    def test_empty_prompt_handling(self, parser):
        """
        Test that empty prompts are handled gracefully.
        """
        empty_content = "# Empty Prompt\n\nNo constraints here."

        constraints = parser.parse(empty_content)

        assert isinstance(constraints, PromptConstraints)
        assert len(constraints.excluded_ingredients) == 0
        assert len(constraints.concentration_limits) == 0
        assert len(constraints.validation_rules) == 0

    def test_prompt_constraints_structure(self, parser, sample_prompt_content):
        """
        Test that PromptConstraints has expected structure.
        """
        constraints = parser.parse(sample_prompt_content)

        # Check structure
        assert hasattr(constraints, "excluded_ingredients")
        assert hasattr(constraints, "concentration_limits")
        assert hasattr(constraints, "validation_rules")
        assert hasattr(constraints, "source_file")

        # Check types
        assert isinstance(constraints.excluded_ingredients, list)
        assert isinstance(constraints.concentration_limits, list)
        assert isinstance(constraints.validation_rules, list)

    def test_concentration_limit_structure(self, parser, sample_prompt_content):
        """
        Test that concentration limits have expected structure.
        """
        constraints = parser.parse(sample_prompt_content)

        if constraints.concentration_limits:
            limit = constraints.concentration_limits[0]

            # Should have required fields
            assert "ingredient" in limit
            assert "min" in limit or "max" in limit
            assert "unit" in limit


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
