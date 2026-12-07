"""The caller's identity (plan.md § Agent loop, "No principal in Azure (L40)"; D-014).

With `ENV=azure` the `X-MS-CLIENT-PRINCIPAL` header that Container Apps built-in auth adds is the
only source, and a missing or unparsable one is `Unauthenticated`. With any other `ENV` the header
is not even parsed and the caller is the fixed demo principal. Neither the header value nor its
claims are ever logged.
"""

import base64
import binascii
import json
from dataclasses import dataclass

from hrbot.config import Settings

PRINCIPAL_HEADER = "X-MS-CLIENT-PRINCIPAL"
OBJECT_ID_CLAIMS = ("http://schemas.microsoft.com/identity/claims/objectidentifier", "oid")


@dataclass(frozen=True)
class Principal:
    """The authenticated caller; `id` is the Entra object id."""

    id: str


class Unauthenticated(Exception):
    """No usable principal in an Azure request."""


def _object_id(header: str) -> str:
    """The object id inside the header, or raise `Unauthenticated`."""
    try:
        document = json.loads(base64.b64decode(header, validate=True))
    except (binascii.Error, ValueError) as error:  # UnicodeDecodeError is a ValueError
        raise Unauthenticated from error
    if not isinstance(document, dict):
        raise Unauthenticated
    claims = document.get("claims")
    if not isinstance(claims, list):
        raise Unauthenticated
    for claim in claims:
        if isinstance(claim, dict) and claim.get("typ") in OBJECT_ID_CLAIMS:
            value = claim.get("val")
            if isinstance(value, str) and value:
                return value
            raise Unauthenticated
    raise Unauthenticated


def resolve_principal(header: str | None, settings: Settings) -> Principal:
    """The caller: from the header in Azure, the demo principal anywhere else."""
    if settings.env != "azure":
        return Principal(settings.demo_principal_id)
    if not header:
        raise Unauthenticated
    return Principal(_object_id(header))
