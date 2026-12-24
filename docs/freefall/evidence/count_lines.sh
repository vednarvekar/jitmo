#!/bin/sh
# Lines per language and per component, from git-tracked files only. Run inside the container (see ff.sh).
echo "== lines by extension (tracked files)"
git ls-files | grep -vE '\.(png|gif|icns|jpg|svg|ico|json|lock)$' | while read f; do
  e="${f##*.}"; case "$f" in *.*) ;; *) e="(none)";; esac
  printf '%s %s\n' "$e" "$(wc -l < "$f")"
done | awk '{a[$1]+=$2; n[$1]++} END {for (k in a) printf "%8d lines %4d files  .%s\n", a[k], n[k], k}' | sort -rn | head -15
cnt() { # label, pathspec...
  l="$1"; shift
  t=$(git ls-files -- "$@" | while read f; do wc -l < "$f"; done | awk '{s+=$1} END {print s+0}')
  n=$(git ls-files -- "$@" | wc -l)
  printf '%8d lines %4d files  %s\n' "$t" "$n" "$l"
}
echo "== components"
cnt "Python brain src/freefall (all)" 'src/*.py'
for d in brain safety decide providers live server act capture audio point tasks mcp; do cnt "  src/freefall/$d" "src/freefall/$d/*.py"; done
cnt "  src/freefall top-level modules" 'src/freefall/*.py'
cnt "Python tests (tests/)" 'tests/*.py'
cnt "Swift app Sources (macOS)" 'app/Sources/*.swift'
cnt "Swift app Tests" 'app/Tests/*.swift'
cnt "Rust clients/core" 'clients/core/*.rs'
cnt "Rust clients/protocol" 'clients/protocol/*.rs'
cnt "Rust clients/windows" 'clients/windows/*.rs'
cnt "Rust clients/linux" 'clients/linux/*.rs'
cnt "Rust clients/brain (gate, lines, pycompat)" 'clients/brain/*.rs'
cnt "Windows packaging (ps1, wxs, cmd)" 'clients/windows/packaging/*'
cnt "scripts/" 'scripts/*'
cnt "CI workflows" '.github/workflows/*'
cnt "Docs (html/md)" 'docs/*.html' 'docs/*/*.html' 'docs/*.md' 'docs/*/*.md' 'README.md' 'BENCHMARKS.md'
