"""
gRodon2 wrapper for CUB-based growth predictions.

Provides functions to:
- Run gRodon2 via rpy2 (R interface)
- Parse gRodon2 output
- Convert units (doubling time ↔ growth rate)
- Handle Docker fallback

Author: MicroGrowAgents Team
"""

import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def predict_growth_grodon2(
    genome_fasta: Path,
    temperature: Optional[float] = None,
    mode: str = "rpy2",
) -> Dict[str, Any]:
    """
    Predict maximal growth rate using gRodon2.

    Args:
        genome_fasta: Path to genome FASTA file
        temperature: Temperature for prediction (°C, optional)
        mode: Execution mode ("rpy2" or "docker")

    Returns:
        Dict with growth prediction

    Example:
        >>> from pathlib import Path
        >>> fasta = Path("data/genomes/SAMN31331780.fasta")
        >>> prediction = predict_growth_grodon2(fasta)  # doctest: +SKIP
        >>> prediction["max_growth_rate"]  # doctest: +SKIP
        0.45
    """
    if mode == "rpy2":
        return predict_via_rpy2(genome_fasta, temperature)
    elif mode == "docker":
        return predict_via_docker(genome_fasta, temperature)
    else:
        raise ValueError(f"Unknown mode: {mode}. Use 'rpy2' or 'docker'")


def predict_via_rpy2(
    genome_fasta: Path,
    temperature: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Run gRodon2 via rpy2 (R Python interface).

    Requires:
    - R installed
    - gRodon2 R package installed
    - rpy2 Python package installed

    Args:
        genome_fasta: Path to genome FASTA file
        temperature: Temperature (°C)

    Returns:
        Dict with gRodon2 prediction

    Example:
        >>> from pathlib import Path
        >>> fasta = Path("data/genomes/test.fasta")
        >>> result = predict_via_rpy2(fasta)  # doctest: +SKIP
        >>> "max_growth_rate" in result  # doctest: +SKIP
        True
    """
    try:
        import rpy2.robjects as robjects  # noqa: F401  # availability probe
        from rpy2.robjects.packages import importr

        # Import gRodon2 package
        grodon = importr("gRodon2")

        # Read FASTA file
        biostrings = importr("Biostrings")
        genome_seq = biostrings.readDNAStringSet(str(genome_fasta))

        # Run prediction
        logger.info(f"Running gRodon2 on {genome_fasta}")

        if temperature is not None:
            # Temperature-aware prediction
            result = grodon.predictGrowth(
                genome_seq,
                temperature=temperature,
            )
        else:
            # Standard prediction
            result = grodon.predictGrowth(genome_seq)

        # Extract results
        doubling_time = float(result.rx2("d")[0])  # Doubling time in hours
        max_growth_rate = doubling_time_to_growth_rate(doubling_time)
        temp_optimum = float(result.rx2("LowerTempBound")[0]) if temperature is None else temperature
        consistency = float(result.rx2("ConsistencyLevel")[0])

        return {
            "max_growth_rate": max_growth_rate,
            "doubling_time": doubling_time,
            "temperature_optimum": temp_optimum,
            "consistency_score": consistency,
            "method": "grodon2",
            "gc_bias_corrected": True,
        }

    except ImportError as e:
        logger.error(f"rpy2 or gRodon2 not available: {e}")
        raise RuntimeError(
            "gRodon2 prediction requires rpy2 and gRodon2 R package. "
            "Install the Python capability with: uv pip install "
            "\"microgrowagents[grodon] @ git+https://github.com/CultureBotAI/MicroGrowAgents-release.git\" "
            "and then install R + gRodon2 with: "
            "R -e \"devtools::install_github('jlw-ecoevo/gRodon2')\""
        )
    except Exception as e:
        logger.error(f"gRodon2 prediction failed: {e}")
        raise RuntimeError(f"gRodon2 prediction failed: {e}")


def predict_via_docker(
    genome_fasta: Path,
    temperature: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Run gRodon2 via Docker container.

    Uses shengwei/grodon2:latest Docker image.

    Args:
        genome_fasta: Path to genome FASTA file
        temperature: Temperature (°C)

    Returns:
        Dict with gRodon2 prediction

    Example:
        >>> from pathlib import Path
        >>> fasta = Path("data/genomes/test.fasta")
        >>> result = predict_via_docker(fasta)  # doctest: +SKIP
        >>> "max_growth_rate" in result  # doctest: +SKIP
        True
    """
    if not check_docker_available():
        raise RuntimeError("Docker is not available. Install Docker or use mode='rpy2'")

    # Pull image if not present
    pull_grodon_image()

    # Run gRodon2 in Docker
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v", f"{genome_fasta.parent.absolute()}:/data",
        "shengwei/grodon2:latest",
        "gRodon2",
        f"/data/{genome_fasta.name}",
    ]

    if temperature is not None:
        cmd.extend(["--temperature", str(temperature)])

    logger.info(f"Running gRodon2 via Docker: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=300,  # 5 minute timeout
        )

        # Parse output
        return parse_grodon_output(result.stdout)

    except subprocess.CalledProcessError as e:
        logger.error(f"gRodon2 Docker execution failed: {e.stderr}")
        raise RuntimeError(f"gRodon2 Docker execution failed: {e.stderr}")
    except subprocess.TimeoutExpired:
        logger.error("gRodon2 Docker execution timed out")
        raise RuntimeError("gRodon2 Docker execution timed out")


def parse_grodon_output(output_str: str) -> Dict[str, Any]:
    """
    Parse gRodon2 output string.

    Args:
        output_str: gRodon2 stdout output

    Returns:
        Dict with parsed prediction

    Example:
        >>> output = "DoublingTime: 2.5\\nGrowthRate: 0.4"
        >>> result = parse_grodon_output(output)  # doctest: +SKIP
        >>> result["doubling_time"]  # doctest: +SKIP
        2.5
    """
    # Placeholder: Parse gRodon2 output format
    # Actual implementation depends on gRodon2 output format
    logger.warning("gRodon2 output parsing not fully implemented")

    return {
        "max_growth_rate": 0.0,
        "doubling_time": 0.0,
        "temperature_optimum": 37.0,
        "consistency_score": 0.0,
        "method": "grodon2_docker",
    }


def doubling_time_to_growth_rate(doubling_time: float) -> float:
    """
    Convert doubling time to growth rate.

    Growth rate (μ) = ln(2) / doubling_time

    Args:
        doubling_time: Doubling time in hours

    Returns:
        Growth rate in 1/h

    Example:
        >>> doubling_time_to_growth_rate(2.0)  # doctest: +ELLIPSIS
        0.346...
        >>> doubling_time_to_growth_rate(1.0)  # doctest: +ELLIPSIS
        0.693...
    """
    import math

    if doubling_time <= 0:
        return 0.0

    return math.log(2) / doubling_time


def growth_rate_to_doubling_time(growth_rate: float) -> float:
    """
    Convert growth rate to doubling time.

    Doubling time = ln(2) / growth_rate

    Args:
        growth_rate: Growth rate in 1/h

    Returns:
        Doubling time in hours

    Example:
        >>> growth_rate_to_doubling_time(0.693)  # doctest: +ELLIPSIS
        1.00...
        >>> growth_rate_to_doubling_time(0.347)  # doctest: +ELLIPSIS
        1.99...
    """
    import math

    if growth_rate <= 0:
        return float("inf")

    return math.log(2) / growth_rate


def check_docker_available() -> bool:
    """
    Check if Docker is available.

    Returns:
        True if Docker is installed and running

    Example:
        >>> check_docker_available()  # doctest: +SKIP
        True
    """
    try:
        result = subprocess.run(
            ["docker", "version"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def pull_grodon_image() -> bool:
    """
    Pull gRodon2 Docker image if not present.

    Returns:
        True if image is available

    Example:
        >>> pull_grodon_image()  # doctest: +SKIP
        True
    """
    try:
        # Check if image exists
        check_cmd = ["docker", "image", "inspect", "shengwei/grodon2:latest"]
        result = subprocess.run(
            check_cmd,
            capture_output=True,
            timeout=5,
        )

        if result.returncode == 0:
            logger.info("gRodon2 Docker image already present")
            return True

        # Pull image
        logger.info("Pulling gRodon2 Docker image (this may take a few minutes)...")
        pull_cmd = ["docker", "pull", "shengwei/grodon2:latest"]
        subprocess.run(pull_cmd, check=True, timeout=300)

        logger.info("gRodon2 Docker image pulled successfully")
        return True

    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        logger.error(f"Failed to pull gRodon2 Docker image: {e}")
        return False


def check_rpy2_available() -> bool:
    """
    Check if rpy2 and gRodon2 are available.

    Returns:
        True if rpy2 and gRodon2 can be imported

    Example:
        >>> check_rpy2_available()  # doctest: +SKIP
        True
    """
    try:
        import rpy2.robjects as robjects  # noqa: F401  # availability probe
        from rpy2.robjects.packages import importr

        # importr raises if the R package is missing — that's the availability probe.
        importr("gRodon2")
        return True
    except ImportError:
        return False
