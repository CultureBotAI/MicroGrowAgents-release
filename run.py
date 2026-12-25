"""Compatibility wrapper for the packaged MicroGrowAgents CLI.

Prefer ``microgrowagents`` (or ``MicroGrowAgents``) after installation. This file remains
only so existing checkout-based invocations continue to dispatch to the same command tree.
"""

from microgrowagents.cli import main


if __name__ == "__main__":
    main()
