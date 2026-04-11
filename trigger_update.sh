#!/usr/bin/env bash
# Trigger the RaiderRanked threshold update workflow on GitHub Actions
# if it hasn't successfully run today. Intended as a daily cron backup.

set -euo pipefail

export PATH="/usr/bin:/usr/local/bin:$PATH"

REPO="caaatto/RaiderRanked"
WORKFLOW="update-thresholds.yml"
TODAY=$(date -u +%Y-%m-%d)

# Check if there was a successful run today
latest=$(gh api "repos/$REPO/actions/workflows/$WORKFLOW/runs?per_page=5" \
  --jq "[.workflow_runs[] | select(.conclusion == \"success\")] | .[0].created_at // empty" 2>/dev/null)

if [[ -n "$latest" && "$latest" == "$TODAY"* ]]; then
  echo "[$TODAY] Workflow already succeeded today ($latest), skipping."
  exit 0
fi

echo "[$TODAY] No successful run today, triggering workflow..."
gh workflow run "$WORKFLOW" -R "$REPO"
echo "[$TODAY] Triggered."
