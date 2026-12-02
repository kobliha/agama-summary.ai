#!/usr/bin/env bash
# Collect one month of GitHub activity for a repository as JSON.
# Usage: collect_activity.sh <owner/repo> <YYYY-MM>
set -euo pipefail

if [[ $# -ne 2 || ! $2 =~ ^[0-9]{4}-[0-9]{2}$ ]]; then
  echo "Usage: $0 <owner/repo> <YYYY-MM>" >&2
  exit 1
fi

repo=$1
month=$2
script_dir=$(dirname "$(readlink -f "$0")")
start="${month}-01"
end=$(date -d "${start} +1 month -1 day" +%F)
range="${start}..${end}"

# Data goes through temp files: PR bodies can exceed the command-line argument limit.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

limit=500

# gh silently truncates at --limit, which would make the statistics wrong.
check_limit() {
  local file=$1 what=$2
  if [[ $(jq length "$file") -ge $limit ]]; then
    echo "Error: $what hit the --limit of $limit; results may be incomplete." >&2
    exit 1
  fi
}

gh pr list --repo "$repo" --state merged --search "merged:${range}" --limit "$limit" \
  --json number,title,url,author,labels,mergedAt,body,baseRefName,headRefName \
  > "$tmp/prs-raw.json"
check_limit "$tmp/prs-raw.json" "merged pull requests"
# Tag each PR with its release stream (see references/branches.md).
jq -f "$script_dir/classify_prs.jq" "$tmp/prs-raw.json" > "$tmp/prs.json"

gh issue list --repo "$repo" --state all --search "created:${range}" --limit "$limit" \
  --json number,title,url,author,labels,state,createdAt > "$tmp/issues.json"
check_limit "$tmp/issues.json" "issues"

gh release list --repo "$repo" --limit 100 --json tagName,name,publishedAt \
  | jq --arg s "$start" --arg e "$end" \
    '[.[] | select(.publishedAt[0:10] >= $s and .publishedAt[0:10] <= $e)]' \
  > "$tmp/releases.json"

jq -n --arg repo "$repo" --arg month "$month" \
  --slurpfile prs "$tmp/prs.json" \
  --slurpfile issues "$tmp/issues.json" \
  --slurpfile releases "$tmp/releases.json" \
  '{repo: $repo, month: $month,
    merged_prs: $prs[0], issues: $issues[0], releases: $releases[0]}'
