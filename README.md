# garden-gnome

The dev environment for Garden Gnome: one dev container for the front end and API, with the API running beside it.

Garden Gnome is a garden planner. Gardeners lay out gardens, plans, beds and plants on a canvas, and chat with "the gnome", an AI agent that can read and change their garden. It is two app repos, [garden-gnome-web](https://github.com/brandonmorrissette/garden-gnome-web) (the React front end) and [garden-gnome-server](https://github.com/brandonmorrissette/garden-gnome-server) (the FastAPI back end). This repo is the workspace you open in VS Code to work on both. It holds them beside [garden-gnome-stack](https://github.com/brandonmorrissette/garden-gnome-stack), which defines the stack. It builds on [dev-platform](https://github.com/brandonmorrissette/dev-platform), which supplies the egress firewall, Claude Code and its org-wide guidance and plugins.

## Table of Contents

- [Background](#background)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Contributing](#contributing)
- [License](#license)

## Background

### Services

| #   | Service     | Role                                                                                                           | Port | Memory limit | CPUs         |
| --- | ----------- | -------------------------------------------------------------------------------------------------------------- | ---- | ------------ | ------------ |
| 1   | `workspace` | The dev container for all four repos, with Python, Node, Playwright and Claude Code. It sleeps; you work in it | 5173 | 5g           | 0–3 (4 of 6) |
| 2   | `api`       | Runs garden-gnome-server with `serve.py`, reloading on change                                                  | 8000 | 1g           | any          |
| 3   | `ngrok`     | Optional tunnel to `api`, for Clerk webhooks (profile `tunnel`)                                                | 4040 | –            | any          |

One dev container with its services beside it is the usual Compose setup; several dev containers would need a VS Code window and a Claude session each ([VS Code: connect to multiple containers](https://code.visualstudio.com/remote/advancedcontainers/connect-multiple-containers)).

- `workspace` mounts all four repos. `api` mounts garden-gnome-server. Both mount [`firewall/`](firewall/) read-only at `/etc/firewall`, where the firewall reads this stack's egress hosts from `egress/allowed-domains.txt`.
- The Vite dev server proxies `/api` to `http://api:8000` (`API_PROXY_TARGET`), so the same app URL works from the host browser and from a browser inside `workspace`. `workspace` reads the OpenAPI schema at `http://api:8000/openapi.json` (`OPENAPI_URL`).

### Image

[`.devcontainer/Dockerfile`](.devcontainer/Dockerfile) builds both services on dev-platform's stages: `api` on `firewall`, and `workspace` on `platform`, which adds Claude Code's managed files and CLI. Both share one pinned uv. `workspace` also gets Node (`NODE_VERSION`), Playwright's system dependencies (keep `PLAYWRIGHT_VERSION` in [`compose.yaml`](compose.yaml) in step with `@playwright/test` in garden-gnome-web's `package.json`), `typescript-language-server` and the GitHub CLI (`gh`).

`workspace` runs an init process as PID 1 and shares the host's IPC namespace, so Chromium's leftover processes are reaped and it has enough shared memory ([Playwright: Docker](https://playwright.dev/docs/docker)). The memory limits make a runaway test run fail inside its container instead of stalling the WSL VM ([Docker: resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)). VS Code Server runs inside `workspace` and shares its limits ([VS Code: Dev Containers](https://code.visualstudio.com/docs/devcontainers/containers)), so `workspace` is pinned to 4 of the VM's 6 CPUs. That leaves CPU for dockerd and the editor during a test run, and Vitest starts 3 workers instead of 5 ([Vitest: maxWorkers](https://vitest.dev/config/maxworkers)).

### Network egress firewall

Both containers follow the [Claude Code dev container reference](https://code.claude.com/docs/en/devcontainer#restrict-network-egress): outbound traffic is limited to GitHub, the Docker network and the hosts in three egress allowlists.

| #   | Allowlist                                                                                                                                                                      | Holds                                                                                          | A change takes effect                     |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- | ----------------------------------------- |
| 1   | dev-platform's [`firewall/egress/allowed-domains.txt`](https://github.com/brandonmorrissette/dev-platform/blob/main/firewall/egress/allowed-domains.txt), built into the image | Hosts every stack needs: Claude, package registries, VS Code, and the docs dev-platform cites  | After an image rebuild                    |
| 2   | [`firewall/egress/allowed-domains.txt`](firewall/egress/allowed-domains.txt)                                                                                                   | This stack's hosts: the app's vendors (OpenAI, Clerk, Google), reference data and library docs | After `sudo /usr/local/bin/init-firewall.sh` |
| 3   | `/var/lib/firewall/egress/allowed-domains.txt`, written by `add-domain-to-firewall <host>`                                                                                     | Hosts you allow without committing them                                                        | At once, until the container is recreated |

- `postStartCommand` runs `init-firewall.sh` on every start, and VS Code waits for it. `api` runs it before the server starts.
- The container user can `sudo` only `init-firewall.sh`, so nothing in the container can lift the firewall. dev-platform's `block-firewall-changes` hook stops Claude from running it, so you do.
- Each listed domain, and its subdomains, is allowed by name: every lookup goes through dnsmasq, which allows the addresses it answers with, so a host whose addresses rotate stays reachable without a reload.
- The firewall limits where data can go, not what Claude can read inside the container, including `~/.claude` credentials.

## Getting Started

1. Install Docker Desktop and VS Code with the [Dev Containers](https://code.visualstudio.com/docs/devcontainers/containers) extension. On Windows, keep the repos in WSL, because the bootstrap in step 4 is a bash script that runs on the host.
2. Optionally, supply your dotfiles repo ([`dotfiles.repository`](#dotfilesrepository)) before the first container create.
3. Clone this repo into the folder that will hold all four repos:

    ```sh
    git clone https://github.com/brandonmorrissette/garden-gnome.git ~/workspaces/garden-gnome
    ```

4. Open this repo in VS Code and choose **Reopen in Container**. The rest is bootstrapped:
    - Before the build, [`.devcontainer/initialize.sh`](.devcontainer/initialize.sh) clones dev-platform beside this repo, and garden-gnome-web, garden-gnome-server and garden-gnome-stack into it, because `compose.yaml` builds from and mounts them by relative path. Repos that already exist are left alone.
    - Compose creates the named volumes on first start. They keep your Claude Code and GitHub CLI logins, your shell history, and the uv, npm and Playwright caches across rebuilds, so `gh auth login` is needed once per machine and a rebuild reinstalls from disk.
    - `postCreateCommand` installs both apps' dependencies, Playwright's browsers, the pre-commit hooks and the repos' Claude Code plugins.
    - `postAttachCommand` runs the [smoke check](#check-the-stack) each time VS Code attaches.
5. Fill in the Clerk, Google and OpenAI values in each app repo's `.env` (see each repo's README), then restart the API on the host with `docker compose restart api` and rerun the [smoke check](#check-the-stack).

### Environment Variables

[`.env.example`](.env.example) lists the variables Compose reads for this stack. Copy it to `.env`, which is gitignored and never committed:

```sh
cp .env.example .env
```

| #   | Variable          | Used for                                                        | Where to get it                                                                           |
| --- | ----------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| 1   | `NGROK_AUTHTOKEN` | The optional ngrok tunnel that forwards Clerk webhooks to `api` | [ngrok dashboard: your authtoken](https://dashboard.ngrok.com/get-started/your-authtoken) |

None is required (`*`): the stack runs without a `.env`. The apps' own variables are in each app repo's README (step 5).

## Usage

### Run the app

Open [`garden-gnome.code-workspace`](garden-gnome.code-workspace) (**File > Open Workspace from File**) to see all four repos in one window.

The API always runs in `api`, at `http://localhost:8000` (Swagger UI at `/docs`). Start the front end in a `workspace` terminal:

```sh
cd /workspaces/garden-gnome/garden-gnome-web && npm run dev
```

Then open `http://localhost:5173`. On the host, check the API with `docker compose ps` (health) and `docker compose logs api`. Inside `workspace`, read its log at `/var/log/garden-gnome-api/api.log`, which starts fresh each time `api` starts.

To receive Clerk webhooks locally, set the ngrok values in `.env` ([Environment Variables](#environment-variables)) and start the tunnel on the host:

```sh
docker compose --profile tunnel up -d ngrok
```

The forwarding URL is at `http://localhost:4040`. Check the tunnel with `.devcontainer/smoke/run.sh -m ngrok` ([Check the stack](#check-the-stack)).

### Check the stack

The smoke check confirms the stack is ready for work, so development can continue. It runs each time VS Code attaches, and on demand:

```sh
/workspaces/garden-gnome/.devcontainer/smoke/run.sh        # every check that runs on attach
/workspaces/garden-gnome/.devcontainer/smoke/run.sh -m <label> # one domain's checks, such as google or ngrok
```

| # | Check | Label | Proves | Runs |
|---|---|---|---|---|
| 1 | Clerk issuer | `clerk` | `CLERK_ISSUER` serves its signing keys | On attach |
| 2 | Clerk instance | `clerk` | `VITE_CLERK_PUBLISHABLE_KEY` is from the same instance as `CLERK_ISSUER` | On attach |
| 3 | Clerk authorized parties | `clerk` | `CLERK_AUTHORIZED_PARTIES` includes the front end's origin, `http://localhost:5173` | On attach |
| 4 | Clerk secret key's instance | `clerk` | Clerk accepts `CLERK_SECRET_KEY`, and it's from the same instance as `CLERK_ISSUER` | On attach |
| 5 | End-to-end Clerk user | `clerk` | The user in `E2E_CLERK_USER_USERNAME` exists (needs 4's key) | On attach |
| 6 | Google OAuth client | `google` | Google accepts `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` | On attach |
| 7 | Google redirect registered | `google` | `GOOGLE_REDIRECT_URI` is registered on that client (needs 6) | On attach |
| 8 | Google redirect reaches the API | `google` | `GOOGLE_REDIRECT_URI` leads, through the dev server, to the API's callback (needs 6, 10 and 11) | On attach |
| 9 | Calendar connect return page | `google` | `CALENDAR_CONNECT_RETURN_URL` is on the front end's origin and the dev server serves it (needs 11). The app answers every path, so a mistyped path still passes | On attach |
| 10 | API alive and ready | `api` | `/healthz` and `/readyz` answer ok; if the API won't start, names each invalid setting, such as the calendar encryption key. `/readyz` is a stub until ROADMAP row 10 | On attach |
| 11 | Dev server | `dev_server` | `npm run dev` starts, serves the app, compiles the modules its page loads and reaches the API, then is stopped and its port freed | On attach |
| 12 | ngrok tunnel | `ngrok` | The tunnel is up and forwards to the API | On demand |

Each failure says what was seen, what it breaks and how to fix it, between NOT READY banners. A check that needs another lists the one that failed as its cause. Under the banner, the report names each check the run left out, such as the ngrok tunnel on attach, with its label's description from `.devcontainer/smoke/pyproject.toml` as the reason. The checks follow dev-platform's `standards:smoke-tests`.

The smoke suite's own tests (`.devcontainer/smoke/tests/`) run with `/workspaces/garden-gnome/.devcontainer/smoke/test.sh`, never on attach.

### Developing with an Agent

Run `claude` in any `workspace` terminal. It starts in this repo with both app repos added, so their skills and `CLAUDE.md` load: `compose.yaml` lists them in `CLAUDE_ADDITIONAL_DIRECTORIES`, and dev-platform's `claude` command, first on `PATH`, adds them to every session, whatever starts it ([dev-platform: Additional directories](https://github.com/brandonmorrissette/dev-platform#additional-directories)). Features, changes and fixes run through dev-platform's `workflow` plugin (`/workflow:feature`, `/workflow:change`, `/workflow:fix`). Your login and session history live in the `claude-config` volume, so they survive rebuilds; reopen a session with `claude --resume`.

#### `dotfiles.repository`

A dotfiles repo adds your personal Claude Code preferences. They have the lowest precedence: a personal setting applies only where the org, the stack and each repo set nothing, and a personal `CLAUDE.md` loads beside theirs ([settings precedence](https://code.claude.com/docs/en/settings#settings-precedence)). VS Code clones it and runs its `install.sh` each time the container is created ([VS Code: dotfiles](https://code.visualstudio.com/docs/devcontainers/containers#_personalizing-with-dotfile-repositories)).

1. In VS Code's user settings (not the workspace's), set:

    ```json
    "dotfiles.repository": "<github-user>/dotfiles"
    ```

2. In that repo, keep the files you author in `~/.claude` (`CLAUDE.md`, `settings.json`, skills…) in a `.claude/` folder, beside an executable `install.sh` that symlinks them into `~/.claude/` ([dev-platform: Supplying your own dotfiles](https://github.com/brandonmorrissette/dev-platform#supplying-your-own-dotfiles) has the script).

### Allow an egress host

To allow a host in this container only, run on one line:

```sh
add-domain-to-firewall <host> <host>…
```

To allow it for every container of this stack, add it to [`firewall/egress/allowed-domains.txt`](firewall/egress/allowed-domains.txt), commit, and reload the firewall with `sudo /usr/local/bin/init-firewall.sh`. A host every stack needs goes in dev-platform's list instead.

### Rebuild

A change to `compose.yaml`, `.devcontainer/`, or dev-platform's image (managed files, hooks, firewall, CLI) reaches `workspace` after **Dev Containers: Rebuild Container**. A rebuild clears the hosts allowed with `add-domain-to-firewall <host>`.

## Contributing

- Set up with [Getting Started](#getting-started).
- [`ROADMAP.md`](ROADMAP.md) holds the plan from MVP to deployed product: its items under Now, Next and Later, in dependency order, each linking the record that holds its scope and risks. `/workflow:orchestrate` keeps it.
- Start work with dev-platform's `workflow` plugin: `/workflow:feature`, `/workflow:change` or `/workflow:fix`.
- Each piece of work gets its own branch from `main`, named `<flow>/<name>`, which the flow's first stage creates ([GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow)).
- [`.claude/CLAUDE.md`](.claude/CLAUDE.md) holds the environment facts Claude relies on. Keep it in step with this README.
- [`.claude/settings.json`](.claude/settings.json) holds the permissions and plugins for sessions started here, the primary working directory, because Claude Code reads only its settings, not those of the app repos the `claude` alias adds ([settings](https://code.claude.com/docs/en/settings.md)). Keep its `permissions.allow` and `enabledPlugins` in step with each app repo's own `.claude/settings.json`.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) with the `stack` scope.
- `/workflow:finalize` opens the pull request against `main`. A maintainer reviews and squash-merges it.

## License

All rights reserved. No license is granted to use, copy, modify or distribute this code.
