claude:
  [ -f CLAUDE.md ] || ln -s AGENTS.md CLAUDE.md

goosehints:
  [ -f .goosehints ] || ln -s AGENTS.md .goosehints

copilot-instructions:
  # A public clean tree has no .github/ (#1607); there is nothing to link then.
  if [ -d .github ] && [ ! -e .github/copilot-instructions.md ]; then cd .github && ln -s ../AGENTS.md copilot-instructions.md; fi

setup-ai: setup-ai-instructions setup-gh

setup-ai-instructions: claude goosehints copilot-instructions

setup-gh: gh-add-topics gh-add-secrets

gh-add-topics:
  gh repo edit --add-topic "monarchinitiative,ai4curation"

gh-add-secrets:
  #!/usr/bin/env bash
  set -euo pipefail
  
  # Function to set secret if env var exists
  set_secret_if_exists() {
    local secret_name="$1"
    local gh_var="GH_$secret_name"
    local plain_var="$secret_name"
    
    if [ -n "${!gh_var:-}" ]; then
      echo "Setting $secret_name from $gh_var"
      gh secret set "$secret_name" --body "${!gh_var}"
    elif [ -n "${!plain_var:-}" ]; then
      echo "Setting $secret_name from $plain_var"
      gh secret set "$secret_name" --body "${!plain_var}"
    else
      echo "Skipping $secret_name (neither $gh_var nor $plain_var is set)"
    fi
  }
  
  # Set each secret if the corresponding env var exists
  # PAT_FOR_PR removed 2026-07-30: its only consumer was the Dragon-AI mention workflow
  # (issue #85), which never ran successfully here — 100 runs, 0 successes.
  set_secret_if_exists "ANTHROPIC_API_KEY"
  set_secret_if_exists "OPENAI_API_KEY"
  set_secret_if_exists "CBORG_API_KEY"
  set_secret_if_exists "CLAUDE_CODE_OAUTH_TOKEN"

