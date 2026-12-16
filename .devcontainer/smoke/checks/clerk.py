"""What a Clerk key says about the instance it belongs to."""

import base64
import binascii


def publishable_key_host(key: str) -> str | None:
    """The Frontend API host a publishable key encodes: `pk_test_` or `pk_live_`, then the host
    and a `$`, base64-encoded, possibly unpadded
    (https://clerk.com/docs/guides/how-clerk-works/overview). None for anything else."""
    for prefix in ("pk_test_", "pk_live_"):
        if key.startswith(prefix):
            encoded = key.removeprefix(prefix)
            break
    else:
        return None
    try:
        decoded = base64.b64decode(
            encoded + "=" * (-len(encoded) % 4), validate=True
        ).decode()
    except (binascii.Error, UnicodeDecodeError):
        return None
    return decoded.removesuffix("$") if decoded.endswith("$") else None
