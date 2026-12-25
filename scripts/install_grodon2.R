#!/usr/bin/env Rscript
# Install gRodon2 R package for CUB-based growth predictions
#
# Usage:
#   Rscript scripts/install_grodon2.R
#
# Or from R console:
#   source("scripts/install_grodon2.R")

cat("Installing gRodon2 R package...\n\n")

# Check for required packages
required_packages <- c("devtools", "Biostrings", "coRdon")

# Install CRAN packages
for (pkg in c("devtools", "coRdon")) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    cat(sprintf("Installing %s...\n", pkg))
    install.packages(pkg, repos = "https://cloud.r-project.org/")
  } else {
    cat(sprintf("✓ %s already installed\n", pkg))
  }
}

# Install Biostrings from Bioconductor
if (!requireNamespace("Biostrings", quietly = TRUE)) {
  cat("Installing Biostrings from Bioconductor...\n")
  if (!requireNamespace("BiocManager", quietly = TRUE)) {
    install.packages("BiocManager", repos = "https://cloud.r-project.org/")
  }
  BiocManager::install("Biostrings", update = FALSE, ask = FALSE)
} else {
  cat("✓ Biostrings already installed\n")
}

# Install gRodon2 from GitHub
cat("\nInstalling gRodon2 from GitHub...\n")
tryCatch({
  devtools::install_github("jlw-ecoevo/gRodon2", upgrade = "never", quiet = FALSE)
  cat("\n✅ gRodon2 installed successfully!\n")

  # Test installation
  library(gRodon2)
  cat(sprintf("✓ gRodon2 version %s loaded\n", packageVersion("gRodon2")))

  cat("\nUsage example:\n")
  cat("  library(gRodon2)\n")
  cat("  result <- predictGrowth('path/to/genome.fasta')\n")

}, error = function(e) {
  cat("\n❌ Installation failed:\n")
  cat(sprintf("   %s\n", e$message))
  cat("\nTroubleshooting:\n")
  cat("1. Ensure you have internet connection\n")
  cat("2. Check that R version >= 3.6\n")
  cat("3. Install dependencies manually if needed\n")
  quit(status = 1)
})
