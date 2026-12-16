# garden-gnome

The dev environment for garden-gnome-web (Web, `/workspaces/garden-gnome/garden-gnome-web`), garden-gnome-server (API, `/workspaces/garden-gnome/garden-gnome-server`) and garden-gnome-stack (Stack, `/workspaces/garden-gnome/garden-gnome-stack`). Claude runs in the `garden-gnome` container; `api` runs the server beside it (`/workspaces/garden-gnome/README.md`).

## Environment

- The API runs in the `api` service at `http://api:8000` and reloads on change. Its log is `/var/log/garden-gnome-api/api.log`, which starts fresh each time `api` starts. Development lines start with a UTC timestamp.
- `workspace` has no Docker CLI, because access to the Docker socket is control of the host ([Docker: daemon attack surface](https://docs.docker.com/engine/security/#docker-daemon-attack-surface)). Ask the user to run `docker compose` commands, such as `docker compose restart api` or `docker stats`, on the host.
- Memory is limited per service in `/workspaces/garden-gnome/compose.yaml`. Check the workspace's use against its limit with `cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.max`.
- `add-domain-to-firewall <host> <host>…`, on one line, allows egress hosts until the container is recreated. After changing `/workspaces/garden-gnome/.devcontainer/firewall/egress/allowed-domains.txt`, the user reloads the firewall with `sudo /usr/local/bin/init-firewall.sh`. When a WebFetch fails, the `request-domain-access` hook tells Claude to ask for the command.
- The app repos' CLAUDE.md files and skills load only when the session adds both repos with `--add-dir`, which dev-platform's `claude` command does for each folder in `CLAUDE_ADDITIONAL_DIRECTORIES` (`compose.yaml`). If `run-garden-gnome-web` isn't in your skill list, the session was started another way: ask the user to restart it with `claude` in a terminal.
