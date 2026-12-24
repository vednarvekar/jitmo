#!/bin/sh
# Fetch all stargazers of the repo with account age and counts through the GitHub GraphQL API (read-only, public data).
# Needs `gh` logged in. Output: one JSON document per page in $1 (kept OUTSIDE the repo: it holds third-party login names).
OUT="$1"
gh api graphql --paginate -f query='
query($endCursor: String) {
  repository(owner: "walidboulanouar", name: "freefall") {
    stargazers(first: 100, after: $endCursor, orderBy: {field: STARRED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      edges { starredAt node { login createdAt followers { totalCount } repositories { totalCount } } }
    }
  }
}' > "$OUT"
