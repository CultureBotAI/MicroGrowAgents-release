# Validators Module

This module provides validators for preventing biochemical hallucinations in media recommendations.

## Quick Start

```python
from microgrowagents.validators import (
    CompetitiveInteractionValidator,
    ContradictionDetector,
)

# Validate competitive interactions
validator = CompetitiveInteractionValidator()
result = validator.validate_metal_competition(
    ingredients=[
        {"ingredient_name": "Calcium chloride", "concentration": 50, "unit": "µM"},
        {"ingredient_name": "Neodymium chloride", "concentration": 5, "unit": "µM"}
    ],
    experimental_goal="lanthanide depletion",
    organism="SAMN31331780"
)

if not result.passed:
    print(f"Validation failed: {result.message}")

# Check contradictions
detector = ContradictionDetector()
contradictions = detector.check_against_excluded_list(
    recommendations=[{"ingredient_name": "Calcium chloride", "concentration": 50}],
    excluded_ingredients=["CaCl2"]
)

for c in contradictions:
    print(f"{c.severity}: {c.message}")
```

## Components

### CompetitiveInteractionValidator

Prevents errors from competitive metal interactions.

**Key Methods:**
- `validate_metal_competition()` - Check all metal interactions
- `validate_pathway_exclusions()` - Enforce pathway-specific rules
- `validate_chelation_balance()` - Check chelator stoichiometry

**Use Cases:**
- Block calcium in lanthanide experiments (v7/v10 error prevention)
- Warn about Fe-Zn competition
- Detect over-chelation (high citrate with lanthanides)

### ContradictionDetector

Detects contradictions with design constraints and documentation.

**Key Methods:**
- `check_against_excluded_list()` - Match excluded ingredients
- `check_against_documentation()` - Enforce documented constraints
- `check_concentration_limits()` - Validate concentration ranges
- `check_all()` - Run all checks

**Use Cases:**
- Prevent recommending explicitly excluded ingredients
- Enforce concentration limits from documentation
- Match chemical formulas to common names (CaCl2 ↔ Calcium chloride)

## Validation Layers

1. **Generation-Time** (Preventive): Block during recommendation generation
2. **Post-Generation** (Reactive): Validate final recommendations
3. **Human Review** (Safety Net): Flag for expert review

## Testing

```bash
# Run all validator tests
uv run pytest tests/test_validators/ -v

# Run integration tests
uv run pytest tests/test_integration/test_prevent_calcium_hallucination.py -v
```

## Documentation

See `docs/validation_framework.md` for complete documentation.

## Biochemical Constraints

Constraints are defined in `src/microgrowagents/knowledge/biochemical_constraints.yaml`.

Example:
```yaml
competitive_interactions:
  calcium_lanthanide:
    threshold:
      max_calcium_with_lanthanides: 10.0  # µM
    severity: "CRITICAL"
    alternative: "Minimize calcium to <10 µM"
```

## Adding New Validators

1. Add constraint to `biochemical_constraints.yaml`
2. Implement validation method in validator class
3. Write tests in `tests/test_validators/`
4. Update documentation

See `docs/validation_framework.md` for detailed instructions.
