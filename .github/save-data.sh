#!/usr/bin/env bash
# Publish ./data as the `data` branch. The branch always holds one single commit, so the repo never grows with old copies.
set -euo pipefail
cd data
rm -rf .git
git init -q -b data
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A
git commit -qm "Snapshot $(date -u +%F)"
git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $(printf 'x-access-token:%s' "$TOKEN" | base64 -w0)" \
  push -qf "https://github.com/$GITHUB_REPOSITORY" data
rm -rf .git
