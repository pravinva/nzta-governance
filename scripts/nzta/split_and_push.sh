#!/usr/bin/env bash
# Split the NZTA scaffold into one Git repository per Azure DevOps repo and push them.
# Repos: dp-integration, data-contracts, and one dp-<product> bundle per data product.
#
# Usage: scripts/nzta/split_and_push.sh <ado-org> <ado-project>
set -euo pipefail

ORG="${1:?org}"; PROJECT="${2:?project}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/ado-repos"
RESOURCE=499b84ac-1321-427f-aa17-267ca6975798   # Azure DevOps

PRODUCTS=(vehicle citizen asset road-safety-performance network-planning asset-maintenance daily-network-ops)
REPOS=(dp-integration data-contracts)
for p in "${PRODUCTS[@]}"; do REPOS+=("dp-$p"); done

rm -rf "$OUT" && mkdir -p "$OUT"
for repo in "${REPOS[@]}"; do
  mkdir -p "$OUT/$repo"
  rsync -a --exclude build/ --exclude '*.egg-info/' --exclude __pycache__/ --exclude .pytest_cache/ \
    --exclude .venv/ --exclude .databricks/ --exclude '.ruff_cache/' "$ROOT/$repo/" "$OUT/$repo/"
  (cd "$OUT/$repo" && git init -q -b main && git add . && git -c user.email=__OWNER_EMAIL__ \
     -c user.name="Pravin Varma" commit -q -m "Initial import from the NZTA governance scaffold")
done

# Create the empty repos (skip any that exist).
for repo in "${REPOS[@]}"; do
  az repos show --organization "https://dev.azure.com/$ORG" --project "$PROJECT" --repository "$repo" -o none 2>/dev/null \
    || az repos create --organization "https://dev.azure.com/$ORG" --project "$PROJECT" --name "$repo" -o none
  echo "repo ready: $repo"
done

T=$(az account get-access-token --resource "$RESOURCE" --query accessToken -o tsv)
for repo in "${REPOS[@]}"; do
  (cd "$OUT/$repo" && git remote remove origin 2>/dev/null || true
   git remote add origin "https://dev.azure.com/$ORG/$PROJECT/_git/$repo"
   git -c http.extraheader="Authorization: Bearer $T" push -q -u origin main && echo "pushed: $repo")
done
