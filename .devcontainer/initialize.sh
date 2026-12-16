#!/usr/bin/env bash
# Clones the repos compose.yaml builds from and mounts by relative path. It runs on the host before
# the build (devcontainer.json's initializeCommand), so it clones with the host's git credentials.
# A repo already cloned is left alone, so a rebuild never moves a developer off their branch.
set -euo pipefail

project_root="$(cd "$(dirname "$0")/.." && pwd)"

clone() {
    local repo=$1 path=$2
    # Checks .git itself: inside this repo, `git -C <folder>` would find garden-gnome's own .git.
    if [[ -e "$path/.git" ]]; then
        echo "Already cloned: $path"
    else
        git clone "https://github.com/brandonmorrissette/$repo.git" "$path"
    fi
}

clone dev-platform "$project_root/../dev-platform"
clone garden-gnome-web "$project_root/garden-gnome-web"
clone garden-gnome-server "$project_root/garden-gnome-server"
clone garden-gnome-stack "$project_root/garden-gnome-stack"
