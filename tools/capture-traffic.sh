#!/usr/bin/env bash
set -euo pipefail

TODAY=$(date -u +%Y-%m-%d)
echo "Capturing traffic snapshot for $TODAY..."

# All public repos in the org
REPOS=$(gh repo list project-minigraf \
  --visibility public --no-archived --json name --limit 100 \
  --jq '.[].name')

# Build today's snapshot object
SNAPSHOT=$(jq -n --arg date "$TODAY" '{captured_at: $date, repos: {}}')

# Fetch one traffic endpoint. The traffic endpoints require push
# access, so a failure must not abort the whole run. On failure,
# print a warning with the API error and return the fallback value.
# NOTE: || must be outside $() so the fallback overwrites rather than
# appending to the captured stdout (which would produce invalid JSON).
fetch_traffic() {
  local repo=$1 endpoint=$2 fallback=$3 out err
  err=$(mktemp)
  out=$(gh api "repos/project-minigraf/$repo/traffic/$endpoint" 2>"$err") \
    || { echo "::warning::$repo traffic/$endpoint failed, using fallback $fallback: $(tr '\n' ' ' < "$err")" >&2
         out=$fallback; }
  rm -f "$err"
  echo "$out"
}

for REPO in $REPOS; do
  echo "  → $REPO"

  REFERRERS=$(fetch_traffic "$REPO" popular/referrers '[]')
  VIEWS=$(fetch_traffic "$REPO" views '{"count":0,"uniques":0,"views":[]}')
  CLONES=$(fetch_traffic "$REPO" clones '{"count":0,"uniques":0,"clones":[]}')
  PATHS=$(fetch_traffic "$REPO" popular/paths '[]')
  echo "    referrers=$(echo "$REFERRERS" | jq length) views=$(echo "$VIEWS" | jq .count) clones=$(echo "$CLONES" | jq .count) paths=$(echo "$PATHS" | jq length)"

  SNAPSHOT=$(echo "$SNAPSHOT" | jq \
    --arg repo "$REPO" \
    --argjson referrers "$REFERRERS" \
    --argjson views "$VIEWS" \
    --argjson clones "$CLONES" \
    --argjson paths "$PATHS" \
    '.repos[$repo] = {
      referrers: $referrers,
      views: $views,
      clones: $clones,
      paths: $paths
    }')
done

# Git reads the complete archive (not the truncated Gist API content).
# A normal non-force push refuses to overwrite a concurrent edit.
printf '%s\n' "$SNAPSHOT" | python3 tools/update-traffic-gist.py
