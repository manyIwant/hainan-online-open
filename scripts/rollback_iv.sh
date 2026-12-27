#!/usr/bin/env bash
# Restore the exact pre-IV tree on top of the merged PR without resetting a branch.
set -euo pipefail
branch=collaboration/8815-convergence
before=0dce35486fccaacbc5aba9740f7c1905713efe11
git fetch origin "refs/heads/$branch:refs/remotes/origin/$branch" "refs/tags/release-convergence-1-0dce3548:refs/tags/release-convergence-1-0dce3548"
current=$(git rev-parse "origin/$branch")
test "$(git rev-parse release-convergence-1-0dce3548)" = "$before"
test "$(git rev-parse "$current^1")" = ca8ac2c0c67c9fcc61e00ca079af1a4f08d43837 || { echo 'Deployment advanced, review intervening changes first.'; exit 1; }
git cat-file -e "$current:scripts/iv_release.py"
restore=$(git commit-tree "$before^{tree}" -p "$current" -m 'Rollback IV to the verified convergence.1 tree')
git push origin "$restore:refs/heads/$branch"
