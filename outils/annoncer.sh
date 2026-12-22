#!/usr/bin/env bash
# Écrit un message dans une discussion (« issue ») du dépôt : GitHub prévient alors son propriétaire. Usage : annoncer.sh TITRE FICHIER
set -euo pipefail
export TITRE="$1"; R="repos/$GITHUB_REPOSITORY"
{ cat "$2"; printf '\n@%s\n' "$GITHUB_REPOSITORY_OWNER"; } > "$RUNNER_TEMP/message.md"
for essai in 1 2 3; do
  if n=$(gh api "$R/issues?state=all&creator=github-actions%5Bbot%5D&per_page=100" --jq '[.[] | select(.title == env.TITRE)][0].number // empty'); then
    if [ -n "$n" ]; then gh api "$R/issues/$n/comments" -F body=@"$RUNNER_TEMP/message.md" --silent && exit 0
    else gh api "$R/issues" -f title="$TITRE" -F body=@"$RUNNER_TEMP/message.md" --silent && exit 0; fi
  fi
  sleep 5
done
echo "Message non envoyé"; exit 1
