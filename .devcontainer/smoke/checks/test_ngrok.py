"""The optional ngrok tunnel that forwards Clerk's webhooks to the API. Not part of the run on
attach: `run.sh -m ngrok` runs it."""

import pytest

from api import API
from environment import stack
from failure import SmokeFailure
from fetch import fetch

# The ngrok service's agent API, on the Compose network (compose.yaml, the tunnel profile)
# (https://ngrok.com/docs/agent/api/).
NGROK_AGENT_API = "http://ngrok:4040/api/tunnels"
START_TUNNEL = "On the host: `docker compose --profile tunnel up -d ngrok`."


pytestmark = pytest.mark.ngrok


def test_ngrok_tunnel_forwards_to_the_api() -> None:
    stack.require_secret("NGROK_AUTHTOKEN")
    not_running = SmokeFailure(
        title="The ngrok tunnel isn't running",
        seen=f"Nothing answers at {NGROK_AGENT_API}.",
        effect="Clerk's webhooks don't reach the API.",
        fix=f"{START_TUNNEL} If it stops again, `docker compose logs ngrok` shows why: a wrong "
        f"authtoken stops it. {stack.hint('NGROK_AUTHTOKEN')}",
        docs="/workspaces/garden-gnome/README.md#run-the-app",
    )
    tunnels = fetch(NGROK_AGENT_API, unreachable=not_running).field("tunnels") or []
    if not any(tunnel.get("config", {}).get("addr") == API for tunnel in tunnels):
        raise SmokeFailure(
            title="The ngrok tunnel doesn't forward to the API",
            seen=f"ngrok runs, but no tunnel forwards to {API}.",
            effect="Clerk's webhooks don't reach the API.",
            fix=f"Restart it. {START_TUNNEL}",
            docs="/workspaces/garden-gnome/README.md#run-the-app",
        )
