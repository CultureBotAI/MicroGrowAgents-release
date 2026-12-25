#!/usr/bin/env python
"""Quick test of Docker CarveMe wrapper."""

from pathlib import Path
from microgrowagents.utils.docker_carveme import DockerCarveMe

# Test Docker CarveMe directly
fasta_path = Path('data/cache/gem_reconstructions/fasta/SAMN31331780.fna')
output_path = Path('data/processed/models/carveme/test_model.xml')

wrapper = DockerCarveMe()
print(f'Docker image: {wrapper.docker_image}')
print(f'FASTA exists: {fasta_path.exists()}')
print(f'FASTA absolute: {fasta_path.resolve()}')
print(f'Output parent exists: {output_path.parent.exists()}')
print(f'Output absolute: {output_path.resolve()}')

print('\nTrying reconstruction...')
result = wrapper.reconstruct(
    fasta_path=fasta_path,
    output_path=output_path,
    gapfill=True
)

print('\nResult:')
print(f'  Success: {result.get("success")}')
print(f'  Error: {result.get("error")}')
if result.get("model_path"):
    print(f'  Model path: {result.get("model_path")}')
