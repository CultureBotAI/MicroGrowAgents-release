# MicroGrowAgents analysis image (#22): the RELEASED pipeline's environment.
#
# Installs the released analysis, KG, metabolic, and document capabilities
# explicitly. R/gRodon2, Google-authoring clients, and Perl/GapMind are not part
# of this image; they remain opt-in capabilities with external runtime needs.
#
# Data is mounted, never baked (the issue's own scoping): the Drive data,
# data/processed/microgrow.duckdb and the Bakta DB total ~21 GB.
#
#   docker build -t microgrowagents .
#   docker run --rm -it -v "$PWD/data":/workspace/data \
#       -v "$PWD/outputs":/workspace/outputs microgrowagents
#
# Inside: `just test` (gates + suite), `just download-public`, `just build-db`.
# linux/amd64 PINNED: grape/ensmallen ships no linux-aarch64 wheel (the #232
# platform problem in container form — the canary build proved it). Apple-
# silicon hosts run this under Rosetta/QEMU emulation; CI (ubuntu x86_64)
# runs it natively.
FROM --platform=linux/amd64 python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# uv (locked installs) and just (the command runner every doc speaks).
COPY --from=ghcr.io/astral-sh/uv:0.9.28 /uv /uvx /bin/
RUN curl -fsSL https://just.systems/install.sh | bash -s -- --to /usr/local/bin

WORKDIR /workspace
COPY . .

# Install only the capability set this image advertises plus the test runner.
RUN uv sync --locked --no-default-groups --group test \
    --extra analysis --extra kg --extra metabolic --extra documents --extra download \
    --no-editable

CMD ["bash"]
