#!/bin/sh
# Read-only GitHub API fetches about the Freefall repo's popularity. Output goes to $1 (outside the repo: login names of third parties).
# 1) recent events (WatchEvent = a star), 2) all forks (owner, created, pushed), 3) account profile of a sample of the users in 1 and 2.
OUT="$1"; mkdir -p "$OUT"
REPO=walidboulanouar/freefall
# recent events: the API serves at most 300 (10 pages of 30)
gh api --paginate "repos/$REPO/events?per_page=100" --jq '.[] | [.type, .created_at, .actor.login] | @tsv' > "$OUT/events.tsv"
# all forks (4,300+ rows): login, fork created_at, pushed_at, fork stars, fork size
gh api --paginate "repos/$REPO/forks?per_page=100&sort=oldest" --jq '.[] | [.owner.login, .created_at, .pushed_at, .stargazers_count, .size, .owner.type] | @tsv' > "$OUT/forks.tsv"
wc -l "$OUT/events.tsv" "$OUT/forks.tsv"
