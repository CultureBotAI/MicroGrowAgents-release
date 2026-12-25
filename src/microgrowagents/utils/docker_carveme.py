"""
Docker wrapper for CarveMe metabolic model reconstruction.

Provides CarveMe functionality through Docker containers, avoiding
the need for local SCIP/CPLEX solver installation.

Author: MicroGrowAgents Team
"""

import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class DockerCarveMe:
    """Docker wrapper for CarveMe model reconstruction."""

    # Prioritized list of CarveMe Docker images
    # Verified working as of 2026-01-19
    DOCKER_IMAGES = [
        "wangxiugong/carveme:latest",  # Verified working (amd64, emulated on arm64)
        "quay.io/biocontainers/carveme:latest",
        "quay.io/biocontainers/carveme:1.6.0",
    ]

    def __init__(self, docker_image: Optional[str] = None):
        """
        Initialize Docker CarveMe wrapper.

        Args:
            docker_image: Specific Docker image to use (default: auto-detect)

        Raises:
            RuntimeError: If Docker is not available
        """
        self.docker_image = docker_image or self._find_available_image()
        self._validate_docker()

    def _validate_docker(self) -> None:
        """Check Docker is installed and running."""
        try:
            result = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode != 0:
                raise RuntimeError(
                    "Docker daemon not running. Please start Docker Desktop."
                )
        except FileNotFoundError:
            raise RuntimeError(
                "Docker not found. Please install Docker Desktop:\n"
                "  https://www.docker.com/products/docker-desktop"
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Docker command timed out.")

    def _find_available_image(self) -> str:
        """
        Find first available CarveMe Docker image.

        Returns:
            str: Docker image name

        Raises:
            RuntimeError: If no images are available
        """
        for image in self.DOCKER_IMAGES:
            try:
                # Try to pull image if not present
                logger.info(f"Checking Docker image: {image}")
                result = subprocess.run(
                    ["docker", "pull", image],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode == 0:
                    logger.info(f"Using Docker image: {image}")
                    return image
            except (subprocess.TimeoutExpired, Exception) as e:
                logger.warning(f"Failed to pull {image}: {e}")
                continue

        raise RuntimeError(
            "No CarveMe Docker images available. Options:\n"
            "  1. Build custom image with Dockerfile\n"
            "  2. Use conda: conda install -c bioconda carveme\n"
            "  3. Install alternative tools (ModelSEED, gapseq)"
        )

    def reconstruct(
        self,
        fasta_path: Path,
        output_path: Path,
        universe: Optional[str] = None,
        gapfill: bool = True,
        media: Optional[str] = None,
        init_model: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        Reconstruct metabolic model using CarveMe in Docker.

        Args:
            fasta_path: Path to genome FASTA file
            output_path: Path for output SBML model
            universe: Metabolic universe (default: BiGG)
            gapfill: Enable gap-filling (default: True)
            media: Media for gap-filling (default: complete)
            init_model: Initial model for refinement

        Returns:
            Dict with:
                success: bool - Whether reconstruction succeeded
                error: str - Error message if failed
                model_path: Path - Path to generated model

        Example:
            >>> wrapper = DockerCarveMe()  # doctest: +SKIP
            >>> result = wrapper.reconstruct(  # doctest: +SKIP
            ...     fasta_path=Path("genome.fasta"),
            ...     output_path=Path("model.xml")
            ... )
            >>> result["success"]  # doctest: +SKIP
            True
        """
        try:
            # Ensure paths are absolute
            fasta_path = fasta_path.resolve()
            output_path = output_path.resolve()

            # Create output directory if needed
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Build Docker command
            # Mount parent directories as /input and /output volumes
            # Note: Input needs to be writable for Diamond temporary files
            docker_cmd = [
                "docker", "run", "--rm",
                "-v", f"{fasta_path.parent}:/input",  # Writable (Diamond needs tmp files)
                "-v", f"{output_path.parent}:/output",  # Writable output
                self.docker_image,
                "carve",
                f"/input/{fasta_path.name}",
                "-o", f"/output/{output_path.name}"
            ]

            # Add optional parameters
            if universe:
                docker_cmd.extend(["--universe", universe])

            if gapfill:
                # CarveMe --gapfill requires a medium argument
                gapfill_medium = media if media else ("M9" if isinstance(gapfill, bool) else gapfill)
                docker_cmd.extend(["--gapfill", gapfill_medium])

            if init_model:
                init_model = init_model.resolve()
                docker_cmd.extend([
                    "-v", f"{init_model.parent}:/init:ro",
                    "--init", f"/init/{init_model.name}"
                ])

            # Run Docker container
            logger.info(f"Running CarveMe via Docker: {' '.join(docker_cmd)}")
            result = subprocess.run(
                docker_cmd,
                capture_output=True,
                text=True,
                timeout=1800  # 30 minutes
            )

            if result.returncode != 0:
                return {
                    "success": False,
                    "error": f"CarveMe Docker failed (exit {result.returncode}):\nSTDERR: {result.stderr}\nSTDOUT: {result.stdout}"
                }

            if not output_path.exists():
                return {
                    "success": False,
                    "error": f"Model file not generated: {output_path}\nDocker STDOUT: {result.stdout[:500]}\nDocker STDERR: {result.stderr[:500]}"
                }

            return {
                "success": True,
                "model_path": output_path
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "CarveMe reconstruction timed out (30 minutes)"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}"
            }

    def get_version(self) -> str:
        """
        Get CarveMe version from Docker image.

        Returns:
            str: CarveMe version or "unknown"
        """
        try:
            result = subprocess.run(
                ["docker", "run", "--rm", self.docker_image, "carve", "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.stdout.strip() or "unknown"
        except Exception:
            return "unknown"
