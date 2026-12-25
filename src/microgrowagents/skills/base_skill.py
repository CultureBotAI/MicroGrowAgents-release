"""
Base class for all MicroGrowAgents skills.

Provides common functionality for database validation, output formatting,
error handling, and evidence citation formatting.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING
import time
import json

from microgrowagents.failures import DegradedOperationError
from microgrowagents.utils.json_safe import json_default as _json_default

if TYPE_CHECKING:
    from microgrowagents.skills.db_handler import DatabaseHandler


@dataclass
class SkillParameter:
    """
    Parameter definition for a skill.

    Attributes:
        name: Parameter name
        type: Parameter type (str, int, bool, etc.)
        description: Parameter description
        required: Whether parameter is required
        default: Default value if not required
        options: List of valid options (for enum-like params)

    Examples:
        >>> param = SkillParameter(
        ...     name="query",
        ...     type="str",
        ...     description="Ingredient name or formula",
        ...     required=True
        ... )
        >>> param.name
        'query'
    """
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None
    options: List[str] = field(default_factory=list)


@dataclass
class SkillMetadata:
    """
    Metadata for a skill.

    Attributes:
        name: Skill name (kebab-case for CLI)
        description: Short description
        category: Skill category (core, design, analysis, workflows, meta, development)
        parameters: List of parameter definitions
        examples: List of usage examples
        requires_database: Whether skill needs database
        requires_internet: Whether skill needs internet
        version: Skill version
        workflow_stage: Optional workflow stage (brainstorming, planning, implementation, testing, review, completion)
        requires_verification: Whether skill requires verification-before-completion
        supports_parallel: Whether skill can run in parallel with other skills
        dependencies: List of required skills/agents (e.g., ["genome/analyze-pathways", "GenomeFunctionAgent"])
        triggers: List of auto-activation patterns (e.g., ["analyze genome", "predict auxotrophy"])
        validate_outputs: Whether skill outputs should be validated by ResearchAuditor
        expected_outputs: List of expected output column names for validation
        output_schema: Optional LinkML schema name for output validation

    Examples:
        >>> metadata = SkillMetadata(
        ...     name="predict-concentration",
        ...     description="Predict concentration ranges",
        ...     category="core/chemistry",
        ...     parameters=[],
        ...     examples=["predict-concentration glucose"],
        ...     supports_parallel=True,
        ...     triggers=["predict concentration"]
        ... )
        >>> metadata.category
        'core/chemistry'
    """
    name: str
    description: str
    category: str  # core, design, analysis, workflows, meta, development (with optional subcategory)
    parameters: List[SkillParameter] = field(default_factory=list)
    examples: List[str] = field(default_factory=list)
    requires_database: bool = True
    requires_internet: bool = False
    version: str = "1.0.0"

    # Superpowers-inspired fields
    workflow_stage: Optional[str] = None  # brainstorming, planning, implementation, testing, review, completion
    requires_verification: bool = True    # Require verification-before-completion
    supports_parallel: bool = False       # Can run in parallel with other skills
    dependencies: List[str] = field(default_factory=list)  # Required skills/agents
    triggers: List[str] = field(default_factory=list)      # Auto-activation patterns

    # Audit support fields
    validate_outputs: bool = False
    expected_outputs: Optional[List[str]] = None
    output_schema: Optional[str] = None

    # Additional metadata fields
    author: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    # Manuscript-release gating. A skill is `experimental=True` when it was NOT
    # exercised to produce documented results for the v1.0.0 manuscript release
    # (e.g. it depends on an unimplemented agent method, or its integration path
    # was never run end-to-end). Such skills stay in the codebase but are excluded
    # from the manuscript's validated capability set and are discussed as future
    # work. See docs/MANUSCRIPT_RELEASE_FUNCTIONALITY_AUDIT.md. Flip to False once
    # the capability is implemented + validated (post-release).
    experimental: bool = False


class BaseSkill(ABC):
    """
    Base class for all skills.

    Provides common functionality:
    - Database validation with auto-initialization
    - Output formatting (markdown + JSON)
    - Error handling with user-friendly messages
    - Evidence citation formatting (DOI/PMID links)
    - Optional ResearchAuditor integration for output validation

    Subclasses must implement:
    - get_metadata() - Return SkillMetadata
    - execute() - Implement skill logic

    Examples:
        >>> class ExampleSkill(BaseSkill):
        ...     def get_metadata(self) -> SkillMetadata:
        ...         return SkillMetadata(
        ...             name="example",
        ...             description="Example skill",
        ...             category="simple",
        ...             parameters=[],
        ...             examples=[]
        ...         )
        ...     def execute(self, **kwargs) -> Dict[str, Any]:
        ...         return {"success": True, "data": {}}
    """

    def __init__(self, enable_audit: bool = False):
        """Initialize base skill.

        Args:
            enable_audit: Enable ResearchAuditor integration for output validation
        """
        self._db_handler: "DatabaseHandler | None" = None
        self._start_time: "float | None" = None
        self.enable_audit = enable_audit
        self._auditor = None

    @property
    def auditor(self):
        """Lazy-initialize ResearchAuditor when needed.

        Returns:
            ResearchAuditor instance or None if audit disabled
        """
        if self._auditor is None and self.enable_audit:
            from microgrowagents.agents.analysis.research_auditor import ResearchAuditor
            self._auditor = ResearchAuditor(enable_provenance=False)
        return self._auditor

    @abstractmethod
    def get_metadata(self) -> SkillMetadata:
        """
        Get skill metadata.

        Returns:
            SkillMetadata with name, description, parameters, etc.
        """
        pass

    @abstractmethod
    def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Execute skill logic.

        Must return dict with:
        - success: bool
        - data: Any (skill-specific data)
        - metadata: Optional[Dict] (execution metadata)
        - evidence: Optional[List[Dict]] (citations)
        - error: Optional[str] (if success=False)

        Args:
            **kwargs: Skill-specific parameters

        Returns:
            Result dictionary
        """
        pass

    def run(self, output_format: str = "markdown", **kwargs) -> str:
        """
        Main entry point for skill execution.

        Workflow:
        1. Validate database (if required)
        2. Execute skill logic
        3. Audit outputs (if enabled)
        4. Format output
        5. Return formatted result

        Args:
            output_format: Output format ("markdown", "json", "both")
            **kwargs: Skill-specific parameters

        Returns:
            Formatted output string
        """
        self._start_time = time.time()
        metadata = self.get_metadata()

        # Validate database if required
        if metadata.requires_database:
            db_valid = self._validate_database()
            if not db_valid:
                return self._format_error(
                    "Database not initialized. Run 'initialize-database' first."
                )

        # Execute skill logic
        try:
            result = self.execute(**kwargs)
        except DegradedOperationError:
            raise
        except Exception as e:
            return self._format_error(str(e))

        # Audit outputs if enabled
        if self.enable_audit and metadata.validate_outputs:
            audit_result = self._audit_execution(result)
            result["_audit"] = audit_result

        # Format output
        if not result.get("success", False):
            return self._format_error(result.get("error", "Unknown error"))

        return self._format_output(result, output_format)

    def verify_execution(self) -> Dict[str, bool]:
        """
        Verify skill execution meets standards.

        Returns dict with verification results:
        - tests_pass: All tests passed
        - types_valid: Type checking passed
        - linting_passed: Code style validated
        - docs_complete: Documentation adequate

        Returns:
            Dictionary with verification results
        """
        verification_results = {
            "tests_pass": False,
            "types_valid": False,
            "linting_passed": False,
            "docs_complete": False,
        }

        # Check if skill has tests
        metadata = self.get_metadata()
        verification_results["docs_complete"] = bool(metadata.description and metadata.examples)

        # Note: Actual test/type/lint execution would be done by meta-skills
        # This method provides the interface for verification
        return verification_results

    def can_run_parallel(self, other_skill: "BaseSkill") -> bool:
        """
        Check if this skill can run in parallel with another.

        Args:
            other_skill: Another skill instance

        Returns:
            True if both skills support parallel execution
        """
        return (
            self.get_metadata().supports_parallel
            and other_skill.get_metadata().supports_parallel
        )

    def get_dependencies(self) -> List[str]:
        """
        Get list of required skills/agents.

        Returns:
            List of dependency names
        """
        return self.get_metadata().dependencies

    def should_auto_trigger(self, context: str) -> bool:
        """
        Check if skill should auto-activate for given context.

        Args:
            context: Context string (e.g., user query or task description)

        Returns:
            True if any trigger pattern matches context
        """
        triggers = self.get_metadata().triggers
        context_lower = context.lower()
        return any(trigger.lower() in context_lower for trigger in triggers)

    def _audit_execution(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Audit skill execution results using ResearchAuditor.

        Args:
            result: Skill execution result dictionary

        Returns:
            Audit result dictionary with verdict and details
        """
        if not self.auditor:
            return {"verdict": "SKIP", "message": "Audit disabled"}

        metadata = self.get_metadata()

        # Build audit parameters
        audit_params: dict = {
            "query": f"Audit {metadata.name} output",
            "scope": "tool",
            "tool_name": metadata.name,
        }

        # Add output path if available (convert to string for JSON serialization)
        if "output_file" in result and result["output_file"]:
            output_file = result["output_file"]
            audit_params["output_path"] = str(output_file) if not isinstance(output_file, str) else output_file

        # Add expected columns if defined
        if metadata.expected_outputs:
            audit_params["expected_columns"] = metadata.expected_outputs

        # Add schema if defined
        if metadata.output_schema:
            audit_params["expected_schema"] = metadata.output_schema

        # Run audit
        return self.auditor.run(**audit_params)

    def _validate_database(self) -> bool:
        """
        Validate database is available.

        Returns:
            True if database valid, False otherwise
        """
        # Import here to avoid circular imports
        from microgrowagents.skills.db_handler import DatabaseHandler

        if self._db_handler is None:
            db_path = getattr(self, "db_path", None)
            self._db_handler = DatabaseHandler(str(db_path) if db_path is not None else None)

        return self._db_handler.validate()

    def _format_output(self, result: Dict[str, Any], output_format: str) -> str:
        """
        Format skill output.

        Args:
            result: Skill result dictionary
            output_format: Output format ("markdown", "json", "both")

        Returns:
            Formatted output string
        """
        if output_format == "json":
            return self._format_json(result)
        elif output_format == "both":
            markdown = self._format_markdown(result)
            json_output = self._format_json(result)
            return f"{markdown}\n\n---\n\nJSON Output:\n```json\n{json_output}\n```"
        else:  # markdown (default)
            return self._format_markdown(result)

    def _format_markdown(self, result: Dict[str, Any]) -> str:
        """
        Format result as markdown.

        Args:
            result: Skill result dictionary

        Returns:
            Markdown formatted string
        """
        # Import here to avoid circular imports
        from microgrowagents.skills.formatters.markdown import MarkdownFormatter

        formatter = MarkdownFormatter()
        output = formatter.format(result)

        # Add execution metadata
        if self._start_time:
            elapsed = time.time() - self._start_time
            output += f"\n\n*Execution time: {elapsed:.2f}s*"

        return output

    def _format_json(self, result: Dict[str, Any]) -> str:
        """
        Format result as JSON.

        Args:
            result: Skill result dictionary

        Returns:
            JSON formatted string
        """
        # Add execution metadata
        output_dict = result.copy()
        if self._start_time:
            if "metadata" not in output_dict:
                output_dict["metadata"] = {}
            output_dict["metadata"]["execution_time"] = time.time() - self._start_time

        return json.dumps(output_dict, indent=2, default=_json_default)

    def _format_error(self, error_message: str) -> str:
        """
        Format error message with helpful context.

        Args:
            error_message: Error message

        Returns:
            Formatted error message
        """
        metadata = self.get_metadata()

        error_output = f"# Error: {metadata.name}\n\n"
        error_output += f"**Error:** {error_message}\n\n"

        # Add helpful context
        if "database" in error_message.lower():
            error_output += "**Troubleshooting:**\n"
            error_output += "- Run `initialize-database` to set up the database\n"
            error_output += "- Ensure data files exist in `data/raw/`\n"
            error_output += "- Check database permissions\n"
        elif "parameter" in error_message.lower() or "argument" in error_message.lower():
            error_output += "**Usage Examples:**\n"
            for example in metadata.examples[:3]:
                error_output += f"- `{example}`\n"

        return error_output

    def _format_citations(self, evidence: List[Dict[str, Any]]) -> str:
        """
        Format evidence citations as markdown links.

        Args:
            evidence: List of evidence dictionaries with DOI/PMID/KG nodes

        Returns:
            Markdown formatted citations
        """
        if not evidence:
            return ""

        citations = "\n\n## References\n\n"

        for i, item in enumerate(evidence, 1):
            if "doi" in item and item["doi"]:
                doi = item["doi"]
                if not doi.startswith("http"):
                    doi = f"https://doi.org/{doi}"
                citations += f"{i}. [{doi}]({doi})"

                if "confidence" in item:
                    citations += f" (confidence: {item['confidence']:.2%})"

                citations += "\n"

            elif "pmid" in item and item["pmid"]:
                pmid = item["pmid"]
                url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                citations += f"{i}. [PMID:{pmid}]({url})\n"

            elif "kg_node" in item and item["kg_node"]:
                node_id = item["kg_node"]
                citations += f"{i}. KG Node: `{node_id}`\n"

        return citations
