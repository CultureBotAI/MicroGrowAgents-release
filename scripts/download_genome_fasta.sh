#!/usr/bin/env bash
#
# Download genome FASTA from NCBI for model reconstruction
#
# Usage: ./scripts/download_genome_fasta.sh <assembly_accession> <genome_id>
# Example: ./scripts/download_genome_fasta.sh GCA_026122615.1 SAMN31331780
#

set -euo pipefail

if [ $# -lt 2 ]; then
    echo "Usage: $0 <assembly_accession> <genome_id>"
    echo "Example: $0 GCA_026122615.1 SAMN31331780"
    exit 1
fi

ASSEMBLY_ACC="$1"
GENOME_ID="$2"

echo "=== Downloading Genome from NCBI ==="
echo "Assembly: $ASSEMBLY_ACC"
echo "Genome ID: $GENOME_ID"
echo ""

# Create output directory
OUTPUT_DIR="data/genomes/${GENOME_ID}"
mkdir -p "$OUTPUT_DIR"

# Parse assembly accession for FTP path
# Format: GCA_026122615.1 -> GCA/026/122/615/GCA_026122615.1_*
ACC_PREFIX="${ASSEMBLY_ACC:0:3}"  # GCA or GCF
ACC_NUMS="${ASSEMBLY_ACC:4:9}"    # 026122615
ACC_PART1="${ACC_NUMS:0:3}"       # 026
ACC_PART2="${ACC_NUMS:3:3}"       # 122
ACC_PART3="${ACC_NUMS:6:3}"       # 615

# Construct FTP URL
BASE_URL="https://ftp.ncbi.nlm.nih.gov/genomes/all"
FTP_PATH="${BASE_URL}/${ACC_PREFIX}/${ACC_PART1}/${ACC_PART2}/${ACC_PART3}"

echo "FTP base path: $FTP_PATH"
echo ""

# Find the actual assembly directory (includes version and possibly name)
echo "Finding assembly directory..."
ASSEMBLY_DIR=$(curl -s "${FTP_PATH}/" | grep -o "${ASSEMBLY_ACC}[^\"]*" | head -1)

if [ -z "$ASSEMBLY_DIR" ]; then
    echo "❌ Could not find assembly directory"
    echo "   Trying alternative method..."

    # Alternative: Try direct pattern
    ASSEMBLY_DIR="${ASSEMBLY_ACC}_ASM2612261v1"
    echo "   Trying: $ASSEMBLY_DIR"
fi

FULL_URL="${FTP_PATH}/${ASSEMBLY_DIR}"
echo "Assembly URL: $FULL_URL"
echo ""

# Download genomic FASTA
FASTA_FILE="${ASSEMBLY_DIR}_genomic.fna.gz"
FASTA_URL="${FULL_URL}/${FASTA_FILE}"

echo "Downloading genomic FASTA..."
echo "URL: $FASTA_URL"

if curl -f -o "${OUTPUT_DIR}/${FASTA_FILE}" "$FASTA_URL" 2>&1; then
    echo "✓ Download complete"

    # Decompress
    echo "Decompressing..."
    gunzip -f "${OUTPUT_DIR}/${FASTA_FILE}"

    FASTA_PATH="${OUTPUT_DIR}/${ASSEMBLY_DIR}_genomic.fna"

    if [ -f "$FASTA_PATH" ]; then
        echo "✓ Genome FASTA ready: $FASTA_PATH"

        # Show stats
        SEQ_COUNT=$(grep -c "^>" "$FASTA_PATH" || true)
        FILE_SIZE=$(ls -lh "$FASTA_PATH" | awk '{print $5}')

        echo ""
        echo "Genome stats:"
        echo "  Sequences: $SEQ_COUNT"
        echo "  File size: $FILE_SIZE"
        echo ""
        echo "✅ Ready for CarveMe reconstruction!"
    else
        echo "❌ Decompression failed"
        exit 1
    fi
else
    echo ""
    echo "❌ Download failed"
    echo ""
    echo "Alternative options:"
    echo "1. Manual download from: https://www.ncbi.nlm.nih.gov/assembly/${ASSEMBLY_ACC}"
    echo "2. Use NCBI datasets tool: datasets download genome accession ${ASSEMBLY_ACC}"
    echo "3. Direct FTP: ${FULL_URL}/${FASTA_FILE}"
    exit 1
fi

echo ""
echo "=== Next Steps ==="
echo "Run model reconstruction:"
echo "  uv run python -c \""
echo "  from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent"
echo "  agent = GEMsemblerAgent()"
echo "  result = agent.reconstruct_model(organism='${GENOME_ID}', tool='carveme')"
echo "  \""
