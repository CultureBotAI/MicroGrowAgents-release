"""
Systematic debugging skill for complex scientific workflows.

Implements a 4-phase debugging process:
1. REPRODUCE: Create minimal reproducible example
2. ISOLATE: Identify exact failure point
3. DIAGNOSE: Root cause analysis with hypotheses
4. VERIFY: Confirm fix resolves issue
"""

from typing import Any, Dict, List, Optional

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


class SystematicDebuggingSkill(BaseSkill):
    """
    Four-phase debugging process for complex scientific workflows.

    Phases:
    1. REPRODUCE: Create minimal reproducible example
    2. ISOLATE: Identify exact failure point
    3. DIAGNOSE: Root cause analysis with hypotheses
    4. VERIFY: Confirm fix resolves issue

    Scientific context:
    - Handle missing data gracefully
    - Check units and conversions
    - Validate biological assumptions
    - Verify external API calls
    """

    def get_metadata(self) -> SkillMetadata:
        """Get skill metadata."""
        return SkillMetadata(
            name="systematic-debugging",
            description="Systematic 4-phase debugging process for scientific workflows",
            category="development",
            parameters=[
                SkillParameter(
                    name="error_description",
                    type="str",
                    description="Description of the error or issue",
                    required=True,
                ),
                SkillParameter(
                    name="context",
                    type="Dict",
                    description="Context information (inputs, environment, etc.)",
                    required=False,
                ),
                SkillParameter(
                    name="phase",
                    type="str",
                    description="Specific phase to run (reproduce, isolate, diagnose, verify)",
                    required=False,
                    options=["reproduce", "isolate", "diagnose", "verify", "all"],
                ),
            ],
            examples=[
                "systematic-debugging error_description='FBA prediction fails for organism X'",
                "systematic-debugging error_description='Media validation returns empty' phase='isolate'",
            ],
            requires_database=False,
            requires_internet=False,
            supports_parallel=False,
            workflow_stage="review",
            triggers=["debug", "troubleshoot", "fix error"],
        )

    def execute(  # type: ignore[override]  # intentional skill-specific signature
        self,
        error_description: str,
        context: Optional[Dict[str, Any]] = None,
        phase: str = "all",
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Execute systematic debugging process.

        Args:
            error_description: Description of the error
            context: Optional context information
            phase: Specific phase to run or 'all'
            **kwargs: Additional arguments

        Returns:
            Result dictionary with debugging analysis
        """
        if context is None:
            context = {}

        phases_to_run = ["reproduce", "isolate", "diagnose", "verify"] if phase == "all" else [phase]

        results = {}

        for current_phase in phases_to_run:
            if current_phase == "reproduce":
                results["reproduce"] = self._phase_reproduce(error_description, context)
            elif current_phase == "isolate":
                results["isolate"] = self._phase_isolate(error_description, context)
            elif current_phase == "diagnose":
                results["diagnose"] = self._phase_diagnose(error_description, context)
            elif current_phase == "verify":
                results["verify"] = self._phase_verify(error_description, context)

        return {
            "success": True,
            "data": {
                "error_description": error_description,
                "phases": results,
                "recommendations": self._generate_recommendations(results),
            },
            "metadata": {
                "phases_run": phases_to_run,
            },
        }

    def _phase_reproduce(
        self,
        error_description: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Phase 1: REPRODUCE - Create minimal reproducible example.

        Args:
            error_description: Error description
            context: Context information

        Returns:
            Reproduction analysis
        """
        checklist = [
            "Identify minimal input data required",
            "Remove unrelated dependencies",
            "Create standalone test case",
            "Document exact steps to reproduce",
            "Verify error occurs consistently",
        ]

        scientific_checks = [
            "Check data format and units",
            "Verify organism/strain identifiers",
            "Validate chemical formulas",
            "Confirm API endpoints accessible",
        ]

        return {
            "phase": "REPRODUCE",
            "description": "Create minimal reproducible example",
            "checklist": checklist,
            "scientific_checks": scientific_checks,
            "notes": [
                "Isolate the minimum data needed to trigger the error",
                "Document all inputs, parameters, and environment",
                "Create a test that fails consistently",
            ],
        }

    def _phase_isolate(
        self,
        error_description: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Phase 2: ISOLATE - Identify exact failure point.

        Args:
            error_description: Error description
            context: Context information

        Returns:
            Isolation analysis
        """
        strategies = [
            "Binary search through code path",
            "Add logging at each step",
            "Check intermediate values",
            "Verify assumptions at boundaries",
            "Test components individually",
        ]

        scientific_isolation = [
            "Verify data preprocessing steps",
            "Check unit conversions",
            "Validate concentration ranges",
            "Confirm pathway completeness thresholds",
            "Test external service responses",
        ]

        return {
            "phase": "ISOLATE",
            "description": "Identify exact failure point",
            "strategies": strategies,
            "scientific_checks": scientific_isolation,
            "notes": [
                "Narrow down to specific line or function",
                "Identify which assumption fails",
                "Determine if error is data-dependent",
            ],
        }

    def _phase_diagnose(
        self,
        error_description: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Phase 3: DIAGNOSE - Root cause analysis.

        Args:
            error_description: Error description
            context: Context information

        Returns:
            Diagnosis analysis
        """
        hypotheses = []

        # Common scientific workflow issues
        if "concentration" in error_description.lower():
            hypotheses.append("Unit conversion error (mM vs μM vs M)")
            hypotheses.append("Missing or invalid concentration values")

        if "organism" in error_description.lower() or "strain" in error_description.lower():
            hypotheses.append("Organism ID format mismatch")
            hypotheses.append("Missing organism in database")

        if "pathway" in error_description.lower() or "fba" in error_description.lower():
            hypotheses.append("Incomplete pathway data")
            hypotheses.append("Missing essential genes")
            hypotheses.append("Invalid flux bounds")

        if "api" in error_description.lower() or "service" in error_description.lower():
            hypotheses.append("External service timeout")
            hypotheses.append("API rate limiting")
            hypotheses.append("Invalid API response format")

        # Generic hypotheses
        hypotheses.extend([
            "Incorrect input data format",
            "Edge case not handled",
            "Race condition or timing issue",
            "Resource exhaustion (memory/disk)",
        ])

        diagnostic_checks = [
            "Review error messages and stack traces",
            "Check logs for warnings before error",
            "Verify data types and formats",
            "Test edge cases (empty, null, extreme values)",
            "Compare with working examples",
        ]

        return {
            "phase": "DIAGNOSE",
            "description": "Root cause analysis with hypotheses",
            "hypotheses": hypotheses,
            "diagnostic_checks": diagnostic_checks,
            "notes": [
                "Form testable hypotheses",
                "Eliminate hypotheses systematically",
                "Focus on most likely causes first",
            ],
        }

    def _phase_verify(
        self,
        error_description: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Phase 4: VERIFY - Confirm fix resolves issue.

        Args:
            error_description: Error description
            context: Context information

        Returns:
            Verification analysis
        """
        verification_steps = [
            "Run original failing test case",
            "Test edge cases that might still fail",
            "Run full test suite",
            "Verify scientific correctness of results",
            "Check for performance regressions",
        ]

        scientific_verification = [
            "Validate output units and ranges",
            "Confirm biological plausibility",
            "Cross-check with literature values",
            "Verify mass/charge balance (if applicable)",
            "Test with multiple organisms/strains",
        ]

        return {
            "phase": "VERIFY",
            "description": "Confirm fix resolves issue",
            "verification_steps": verification_steps,
            "scientific_checks": scientific_verification,
            "notes": [
                "Ensure fix doesn't break other functionality",
                "Validate scientific accuracy of solution",
                "Add regression test to prevent recurrence",
            ],
        }

    def _generate_recommendations(
        self,
        phase_results: Dict[str, Dict[str, Any]],
    ) -> List[str]:
        """
        Generate actionable recommendations based on phase results.

        Args:
            phase_results: Results from debugging phases

        Returns:
            List of recommendations
        """
        recommendations = []

        if "reproduce" in phase_results:
            recommendations.append(
                "Create a minimal test case that reproduces the error consistently"
            )

        if "isolate" in phase_results:
            recommendations.append(
                "Add logging/debugging statements to identify exact failure point"
            )

        if "diagnose" in phase_results:
            recommendations.append(
                "Test the most likely hypotheses first using systematic elimination"
            )

        if "verify" in phase_results:
            recommendations.append(
                "Add regression tests to prevent this issue from recurring"
            )

        # General recommendations
        recommendations.extend([
            "Document the error and solution for future reference",
            "Consider adding validation checks to prevent similar errors",
            "Update documentation if this reveals a usage issue",
        ])

        return recommendations
