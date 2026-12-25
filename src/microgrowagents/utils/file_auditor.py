"""File-level audit capabilities.

Provides file structure comparison and checksum verification for audit system.
"""

from pathlib import Path
from typing import Dict, List

from microgrowagents.utils.audit_structures import FileAuditResult
from microgrowagents.utils.checksums import compute_sha256


class FileAuditor:
    """File-level audit capabilities.

    Examples:
        >>> auditor = FileAuditor()
        >>> expected = ["file1.tsv", "file2.csv"]
        >>> actual = ["file1.tsv", "file3.csv"]
        >>> result = auditor.compare_file_structure(expected, actual)
        >>> "file2.csv" in result.files_missing
        True
        >>> "file3.csv" in result.files_unexpected
        True
    """

    def compute_checksums(self, paths: List[Path]) -> Dict[str, str]:
        """Compute SHA256 checksums for given files.

        Args:
            paths: List of file paths to hash

        Returns:
            Dictionary mapping file path to SHA256 hash

        Examples:
            >>> from tempfile import NamedTemporaryFile
            >>> with NamedTemporaryFile(mode='w', delete=False) as f:
            ...     _ = f.write("test data")
            ...     temp_path = Path(f.name)
            >>> auditor = FileAuditor()
            >>> checksums = auditor.compute_checksums([temp_path])
            >>> len(checksums[str(temp_path)])
            64
            >>> temp_path.unlink()
        """
        checksums = {}

        for path in paths:
            if path.exists() and path.is_file():
                checksums[str(path)] = compute_sha256(path)

        return checksums

    def compare_file_structure(
        self, expected: List[str], actual: List[str]
    ) -> FileAuditResult:
        """Compare expected vs actual file lists.

        Args:
            expected: List of expected file names
            actual: List of actual file names found

        Returns:
            FileAuditResult with comparison details

        Examples:
            >>> auditor = FileAuditor()
            >>> result = auditor.compare_file_structure(
            ...     expected=["a.tsv", "b.tsv", "c.csv"],
            ...     actual=["a.tsv", "c.csv", "d.pdf"]
            ... )
            >>> result.files_missing
            ['b.tsv']
            >>> result.files_unexpected
            ['d.pdf']
            >>> result.validation_status
            'FAIL'
        """
        expected_set = set(expected)
        actual_set = set(actual)

        files_missing = sorted(expected_set - actual_set)
        files_unexpected = sorted(actual_set - expected_set)
        files_found = sorted(expected_set & actual_set)

        validation_status = "PASS" if not files_missing else "FAIL"

        return FileAuditResult(
            files_expected=sorted(expected),
            files_found=files_found,
            files_missing=files_missing,
            files_unexpected=files_unexpected,
            validation_status=validation_status,
        )

    def validate_file_schema(self, file_path: Path, schema_name: str) -> bool:
        """Validate file against LinkML schema.

        Args:
            file_path: Path to file to validate
            schema_name: Name of LinkML schema to validate against

        Returns:
            True if validation passes, False otherwise

        Note:
            This is a placeholder for future LinkML schema validation integration.
            Currently returns True if file exists.
        """
        # TODO: Integrate with ValidateLinkMLSkill when available
        return file_path.exists()
