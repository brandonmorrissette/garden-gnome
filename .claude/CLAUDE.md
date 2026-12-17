# garden-gnome

The dev environment for garden-gnome-web (Web, `/workspaces/garden-gnome/garden-gnome-web`), garden-gnome-server (API, `/workspaces/garden-gnome/garden-gnome-server`) and garden-gnome-stack (Stack, `/workspaces/garden-gnome/garden-gnome-stack`). Claude runs in the `garden-gnome` container; `api` runs the server beside it (`/workspaces/garden-gnome/README.md`).

## Environment

- The API runs in the `api` service at `http://api:8000` and reloads on change. Its log is `/var/log/garden-gnome-api/api.log`, which starts fresh each time `api` starts. Development lines start with a UTC timestamp.
- `workspace` has no Docker CLI (`standards:dev-container`). Ask the user to run `docker compose` commands, such as `docker compose restart api` or `docker stats`, on the host.
- Memory is limited per service in `/workspaces/garden-gnome/compose.yaml`. Check the workspace's use against its limit with `cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.max`.
- If `run-garden-gnome-web` isn't in your skill list, the session didn't add the app repos (`standards:dev-container`): ask the user to restart it with `claude` in a terminal.
