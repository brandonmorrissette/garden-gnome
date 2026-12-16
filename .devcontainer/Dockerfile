ARG NODE_VERSION=24

# The workspace copies Node from here onto its Python base image.
FROM node:${NODE_VERSION}-bookworm-slim AS node

# One pinned uv for the api and the workspace, so both sync uv.lock the same way
# (https://docs.astral.sh/uv/guides/integration/docker/#installing-uv).
FROM ghcr.io/astral-sh/uv:0.13.6 AS uv

# firewall and platform are stages of dev-platform's Dockerfile, which compose.yaml passes in as
# additional contexts. The api isn't a dev environment, so it takes only the egress firewall.
FROM firewall AS api
COPY --from=uv /uv /uvx /bin/
# The api runs as USERNAME and tees its output here, into the api-logs volume (compose.yaml).
ARG USERNAME
RUN install -d -o "${USERNAME}" /var/log/garden-gnome-api

# The one dev container: Python and Node, for garden-gnome-server and garden-gnome-web, on platform's
# firewall, managed files and Claude Code CLI.
FROM platform AS workspace
COPY --from=uv /uv /uvx /bin/
COPY --from=node /usr/local/bin/node /usr/local/bin/
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
# Docker copies a mount point's owner into an empty named volume, so the workspace's volumes
# (compose.yaml) start out owned by USERNAME
# (https://docs.docker.com/engine/storage/volumes/#populate-a-volume-using-a-container). Each parent
# is created first, so ~/.cache belongs to USERNAME rather than root.
ARG USERNAME
RUN install -d -o "${USERNAME}" "/home/${USERNAME}/.cache" "/home/${USERNAME}/.cache/uv" \
        "/home/${USERNAME}/.cache/ms-playwright" "/home/${USERNAME}/.npm"
# pdftoppm renders PDF pages for Claude Code's Read tool, which reads the source PDFs kept in
# garden-gnome-server's data/raw (its docs/decisions/reference/ADR-0026-raw-originals-in-data-raw.md).
# python3-pytest runs dev-platform's tests, which have no project environment of their own and
# need only pytest beside the standard library.
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils python3-pytest \
    && rm -rf /var/lib/apt/lists/*
ARG PLAYWRIGHT_VERSION
RUN npx -y "playwright@${PLAYWRIGHT_VERSION}" install-deps
# garden-gnome-web's typescript-lsp plugin only configures this server; the binary must be on PATH.
# It runs the workspace's node_modules TypeScript, so no global typescript is installed
# (https://github.com/typescript-language-server/typescript-language-server/blob/master/docs/configuration.md).
ARG TYPESCRIPT_LANGUAGE_SERVER_VERSION
RUN npm install -g "typescript-language-server@${TYPESCRIPT_LANGUAGE_SERVER_VERSION}"
