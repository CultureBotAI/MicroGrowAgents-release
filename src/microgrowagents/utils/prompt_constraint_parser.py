"""
Prompt Constraint Parser.

Extracts constraints from prompt files (markdown format) to automatically
enforce validation rules. This prevents prompts from being descriptive-only
and ensures constraints are programmatically enforced.

Example usage:
    >>> parser = PromptConstraintParser()
    >>> constraints = parser.parse_file(".claude/prompts/GENERATE_v10.md")
    >>> constraints.excluded_ingredients
    ['CaCl2', 'Citrate', 'EDTA']
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class PromptConstraints:
    """
    Constraints extracted from a prompt file.

    Attributes
    ----------
    excluded_ingredients : List[str]
        Ingredients that should not be recommended
    concentration_limits : List[Dict]
        Concentration constraints for ingredients
    validation_rules : List[Dict]
        Validation checklist items
    source_file : Optional[str]
        Path to source prompt file

    Examples
    --------
    >>> constraints = PromptConstraints(
    ...     excluded_ingredients=["CaCl2", "Citrate"],
    ...     concentration_limits=[{"ingredient": "Calcium", "max": 10, "unit": "µM"}],
    ...     validation_rules=[{"description": "No calcium source"}],
    ...     source_file="test.md"
    ... )
    >>> len(constraints.excluded_ingredients)
    2
    """

    excluded_ingredients: List[str] = field(default_factory=list)
    concentration_limits: List[Dict] = field(default_factory=list)
    validation_rules: List[Dict] = field(default_factory=list)
    source_file: Optional[str] = None


class PromptConstraintParser:
    """
    Parser for extracting constraints from prompt files.

    Parses markdown-formatted prompts to extract:
    - Excluded ingredients (✗ markers)
    - Concentration limits (ranges, thresholds)
    - Validation checklist items ([ ] markers)

    Examples
    --------
    >>> parser = PromptConstraintParser()
    >>> content = '''
    ... ## Excluded Ingredients
    ... ✗ **CaCl₂** (calcium) - Removed
    ... ✗ **Citrate** - Chelates lanthanides
    ... '''
    >>> constraints = parser.parse(content)
    >>> len(constraints.excluded_ingredients)
    2
    """

    def parse(self, content: str) -> PromptConstraints:
        """
        Parse prompt content to extract constraints.

        Parameters
        ----------
        content : str
            Markdown content of prompt

        Returns
        -------
        PromptConstraints
            Extracted constraints

        Examples
        --------
        >>> parser = PromptConstraintParser()
        >>> content = "✗ **CaCl₂** (calcium) - Excluded\\n"
        >>> constraints = parser.parse(content)
        >>> "cacl2" in [e.lower() for e in constraints.excluded_ingredients]
        True
        """
        constraints = PromptConstraints()

        # Parse excluded ingredients
        constraints.excluded_ingredients = self._parse_excluded_ingredients(content)

        # Parse concentration limits
        constraints.concentration_limits = self._parse_concentration_limits(content)

        # Parse validation checklist
        constraints.validation_rules = self._parse_validation_checklist(content)

        return constraints

    def parse_file(self, file_path: str) -> PromptConstraints:
        """
        Parse prompt file to extract constraints.

        Parameters
        ----------
        file_path : str
            Path to prompt file

        Returns
        -------
        PromptConstraints
            Extracted constraints

        Examples
        --------
        >>> parser = PromptConstraintParser()
        >>> # Assuming file exists
        >>> constraints = parser.parse_file("prompts/test.md")
        >>> constraints.source_file
        'prompts/test.md'
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Prompt file not found: {file_path}")

        content = path.read_text()
        constraints = self.parse(content)
        constraints.source_file = str(file_path)

        return constraints

    def _parse_excluded_ingredients(self, content: str) -> List[str]:
        """
        Extract excluded ingredients from prompt.

        Looks for patterns like:
        - ✗ **CaCl₂** (calcium) - Reason
        - ✗ Citrate - Reason

        Parameters
        ----------
        content : str
            Prompt content

        Returns
        -------
        List[str]
            Excluded ingredient names

        Examples
        --------
        >>> parser = PromptConstraintParser()
        >>> content = "✗ **CaCl₂** (calcium) - Removed\\n✗ **Citrate** - Chelates"
        >>> excluded = parser._parse_excluded_ingredients(content)
        >>> len(excluded)
        2
        """
        excluded = []

        # Pattern: ✗ **Ingredient** (optional alt) - reason
        pattern = r'[✗×X]\s*\*\*([^*]+)\*\*(?:\s*\([^)]+\))?\s*[-–—]'

        matches = re.finditer(pattern, content)
        for match in matches:
            ingredient = match.group(1).strip()
            # Clean up unicode superscripts/subscripts
            ingredient = ingredient.replace('₂', '2').replace('³⁺', '3+').replace('²⁺', '2+')
            excluded.append(ingredient)

        # Also look for simpler format: ✗ Ingredient - reason
        simple_pattern = r'[✗×X]\s+([A-Za-z0-9₂₃⁺²³]+)(?:\s+[-–—])'

        simple_matches = re.finditer(simple_pattern, content)
        for match in simple_matches:
            ingredient = match.group(1).strip()
            ingredient = ingredient.replace('₂', '2').replace('³⁺', '3+').replace('²⁺', '2+')
            if ingredient not in excluded:
                excluded.append(ingredient)

        return excluded

    def _parse_concentration_limits(self, content: str) -> List[Dict]:
        """
        Extract concentration limits from prompt.

        Looks for patterns like:
        - **Calcium**: No Ca²⁺ source; do not increase Ca above 3 µM
        - **Neodymium**: Use 5-10 µM range

        Parameters
        ----------
        content : str
            Prompt content

        Returns
        -------
        List[Dict]
            Concentration limits with ingredient, min, max, unit

        Examples
        --------
        >>> parser = PromptConstraintParser()
        >>> content = "**Calcium**: Maximum 10 µM"
        >>> limits = parser._parse_concentration_limits(content)
        >>> len(limits) > 0
        True
        """
        limits = []

        # Pattern: **Ingredient**: ... range/limit
        # Use multiline mode to handle content across lines
        # Look for: - **Ingredient**: description
        pattern = r'-\s*\*\*([^*]+)\*\*\s*:\s*([^\n]+)'

        matches = re.finditer(pattern, content)
        for match in matches:
            ingredient = match.group(1).strip()
            description = match.group(2).strip()

            # Look for ranges: 5-10 µM, 1-5 mM
            range_pattern = r'(\d+(?:\.\d+)?)\s*[-–—]\s*(\d+(?:\.\d+)?)\s*(µM|uM|mM|M)'
            range_match = re.search(range_pattern, description)
            if range_match:
                limits.append({
                    "ingredient": ingredient,
                    "min": float(range_match.group(1)),
                    "max": float(range_match.group(2)),
                    "unit": range_match.group(3),
                })
                continue

            # Look for max limits: above/below X µM
            max_pattern = r'(?:above|exceed|maximum|max|below)\s+(\d+(?:\.\d+)?)\s*(µM|uM|mM|M)'
            max_match = re.search(max_pattern, description, re.IGNORECASE)
            if max_match:
                limits.append({
                    "ingredient": ingredient,
                    "min": 0,
                    "max": float(max_match.group(1)),
                    "unit": max_match.group(2),
                })
                continue

            # Look for min limits: at least X µM
            min_pattern = r'(?:at least|minimum|min)\s+(\d+(?:\.\d+)?)\s*(µM|uM|mM|M)'
            min_match = re.search(min_pattern, description, re.IGNORECASE)
            if min_match:
                limits.append({
                    "ingredient": ingredient,
                    "min": float(min_match.group(1)),
                    "max": float('inf'),
                    "unit": min_match.group(2),
                })

        return limits

    def _parse_validation_checklist(self, content: str) -> List[Dict]:
        """
        Extract validation checklist items from prompt.

        Looks for patterns like:
        - [ ] **Rule name:** Description

        Parameters
        ----------
        content : str
            Prompt content

        Returns
        -------
        List[Dict]
            Validation rules with name and description

        Examples
        --------
        >>> parser = PromptConstraintParser()
        >>> content = "[ ] **No calcium:** Ingredient does not contain Ca"
        >>> rules = parser._parse_validation_checklist(content)
        >>> len(rules)
        1
        """
        rules = []

        # Pattern: [ ] **Rule name:** Description
        # Note: In markdown, the bold is **text:** so colon is inside the bold
        # Match [ ] **anything** then capture the rest of line
        pattern = r'\[\s*\]\s*\*\*(.+?)\*\*\s+(.+)'

        matches = re.finditer(pattern, content)
        for match in matches:
            # The first group includes the colon, e.g. "No calcium:"
            rule_name = match.group(1).strip()
            description = match.group(2).strip()

            # Remove trailing colon from rule name if present
            if rule_name.endswith(':'):
                rule_name = rule_name[:-1].strip()

            rules.append({
                "name": rule_name,
                "description": description,
            })

        return rules
