---
branch: change/roadmap-format from main
---

# roadmap-format

## Summary

Moves `ROADMAP.md` to the `standards:roadmap` layout that dev-platform ADR-0006 adopted: one `# | Item | Depends on` table under each of Now, Next and Later, and finished items in a collapsed Done section. The Risks and Notes columns move here. Each open item links this record until its own change record exists, and then its row is repointed to that record (dev-platform ADR-0020). Item 2's notes described what onboarding shipped, which the README's Getting Started and smoke check now document; the full text stays in git history (`ROADMAP.md` before this change).

## Example map

### Rules

None: garden-gnome keeps no feature files, and the roadmap's rules are dev-platform's (`dev-platform/features/roadmap/roadmap.feature`).

### Questions

- Where do items 3 to 10 keep their scope and risks, with no change records in this repo? → this record's `## Future work` and `## Risks` (dev-platform ADR-0020).
- What do Done items 1 and 2 link, with no change records of their own? → their shipped work: dev-platform's `ROADMAP.md`, and garden-gnome#3.

### From

- The user: "This roadmap format looks out dated and has me unclear at a glance."
- The user: "update garden-gnome to reflect that roadmap pattern".

## API contract changes

None

## Design

None: a documentation change to `ROADMAP.md` and `README.md`.

## Decisions

None

## Risks

- Item 3 (CI): API contract drift between the repos → a CI check that fails when `openapi.json` changes without a regenerated client.
- Item 5 (Storage): JSON files on local disk can't run on disposable containers → build the planned S3 store, not EFS.
- Item 5 (Storage): the calendar worker starts once per process → check it doesn't drain the outbox twice.
- Item 7 (AWS infrastructure): App Runner closed to new customers on 2026-04-30 → use ECS Express Mode.
- Item 9 (Prebuilt platform image): a private org image needs `docker login ghcr.io` on each host → a manual onboarding step; weigh it against today's build time.
- Item 9 (Prebuilt platform image): until then, `compose.yaml` builds untagged `firewall` and `platform` images from whatever branch `../dev-platform` has checked out, so a second stack would overwrite them → item 9's versioned images fix both.
- Item 10 (API readiness): a readiness check that calls vendors fails whenever a vendor does → check only what the API itself needs to serve.

## Future work

- Item 3 (CI): GitHub Actions running each repo's existing test, lint and type-check commands; Dependabot, including the image pins (`node`, `uv`, `claude-code`); required checks. Only dev-platform has CI today.
- Item 4 (Versioning): SemVer and Conventional Commits through release-please; the server and front end are versioned separately, and the stack has no releases.
- Item 5 (Storage): the longest chain to deploy starts here, because it blocks items 6 and 7.
- Item 6 (Containers and config): a production API Dockerfile, because today's image is for development. `VITE_*` values are baked in at build time, so each environment needs its own front-end build.
- Item 7 (AWS infrastructure): infrastructure as code; S3 and CloudFront for the front end; Secrets Manager; GitHub OIDC instead of stored AWS keys.
- Item 8 (CD): release → ECR → deploy; staging first, then production behind a GitHub Environment approval.
- Item 9 (Prebuilt platform image): publish dev-platform's `platform` stage to GHCR on each release and have stacks build FROM its tag, so a first open is a pull, not a build, and only dev-platform contributors check it out ([containers.dev: prebuilds](https://containers.dev/guide/prebuild)).
- Item 9 (Prebuilt platform image): then unmount dev-platform from `workspace`, with the setup that serves the mount (its pre-commit in `postCreateCommand`, pytest for its tests in `.devcontainer/Dockerfile`), because its plugins install from the GitHub marketplace in `managed-settings.json`, not from the mount.
- Item 9 (Prebuilt platform image): then move the dev container's per-stack settings into the `platform` image's `devcontainer.metadata` label: the `claude-config`, `gh-config` and `bash-history` volume mounts, `CLAUDE_CONFIG_DIR`, the `NET_ADMIN` and `NET_RAW` capabilities, and `sudo /usr/local/bin/init-firewall.sh` as the `postStartCommand` VS Code waits for.
- Item 9 (Prebuilt platform image): those settings stay in the stack until then, because the Dev Containers CLI reads a locally built base image's label before building it, so each build got the previous build's label and a first build none, starting without its firewall (tested 2026-12-14; dev-platform README, Getting Started).
- Item 10 (API readiness): `/readyz` is a stub (`external_dependencies: not_configured`), so the smoke check's readiness half proves nothing. Readiness reports whether this instance can serve traffic now, such as its storage being reachable and writable, and answers 503 when it can't ([Kubernetes: liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)).
- Item 10 (API readiness): a response format is still only a draft ([IETF: Health Check Response Format for HTTP APIs](https://datatracker.ietf.org/doc/html/draft-inadarei-api-health-check)), and item 5 decides what "reachable" means.
