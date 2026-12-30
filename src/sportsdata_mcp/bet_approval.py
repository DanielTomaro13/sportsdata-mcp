"""Server-side gate for real-money bet placement.

MCP annotations (`destructiveHint`, `readOnlyHint`) tell a well-behaved client to
ask the user. They do not stop a client that auto-approves tools. This module is
the server-side control: by default a placement tool does not call the bookmaker
until the user has approved that exact call.

Two approval paths, either of which is enough:

* MCP elicitation, when the connected client supports it — the user sees a prompt
  and the model never receives a reusable secret.
* A two-step confirmation token, when elicitation is unavailable. The first call
  returns `approval_required` and a single-use token bound to the tool name and
  arguments. A second call with that token places the bet. The token is not a
  substitute for asking the user; clients and agents must show the user the
  summary before sending it back.

The gate is ON unless the operator explicitly opts out with
`SPORTSDATA_REQUIRE_BET_APPROVAL=false` (or `require_bet_approval: false` in the
config file). Yahoo fantasy writes are not bets and are not gated here.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any, cast

from .errors import ToolError

log = logging.getLogger("sportsdata_mcp.bet_approval")

ENV_NAME = "SPORTSDATA_REQUIRE_BET_APPROVAL"
TOKEN_TTL_SECONDS = 300
CONFIRM_PARAM = "confirmation_token"

# Real-money writes. Fantasy roster writes stay on the existing `.write` opt-in
# and are not gated here.
_BET_WRITE_SUFFIXES = (
    "_place_bet",
    "_place_orders",
    "_place_sgm",
    "_cancel_orders",
    "_cancel_unmatched",
    "_cash_out",
    "_cashout",
)


def is_bet_write_tool(name: str, group: str) -> bool:
    """True for tools that place, cancel, or otherwise modify a real-money bet."""
    if not group.endswith(".write"):
        return False
    return name.endswith(_BET_WRITE_SUFFIXES)


def parse_require_flag(raw: str | None) -> bool | None:
    """Parse an explicit on/off value. None means the value was absent or unrecognised."""
    if raw is None:
        return None
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    return None


def require_bet_approval(*, config_value: bool | None = None) -> bool:
    """Whether placement needs approval. Default ON.

    Precedence: `SPORTSDATA_REQUIRE_BET_APPROVAL` when set, else the config file
    value, else True. Only an explicit false opts out. An unrecognised or empty
    value fails closed and keeps approval ON, matching sportsdata-agents.
    """
    raw = os.environ.get(ENV_NAME)
    if raw is not None and raw.strip() != "":
        parsed = parse_require_flag(raw)
        # Fail closed: a typo is not an opt-out.
        return True if parsed is None else parsed
    if config_value is not None:
        return bool(config_value)
    return True


def _canonical_args(kwargs: dict[str, Any]) -> str:
    cleaned = {k: v for k, v in kwargs.items() if k != CONFIRM_PARAM and v is not None}
    return json.dumps(cleaned, sort_keys=True, default=str, separators=(",", ":"))


def args_fingerprint(tool_name: str, kwargs: dict[str, Any]) -> str:
    payload = f"{tool_name}\n{_canonical_args(kwargs)}".encode()
    return hashlib.sha256(payload).hexdigest()


@dataclass
class _Pending:
    fingerprint: str
    expires_at: float


class BetApprovalGate:
    """In-memory, single-use confirmation tokens for one server process."""

    def __init__(self, *, required: bool = True, ttl_seconds: float = TOKEN_TTL_SECONDS) -> None:
        self.required = required
        self.ttl_seconds = ttl_seconds
        self._secret = secrets.token_bytes(32)
        self._pending: dict[str, _Pending] = {}

    def issue(self, tool_name: str, kwargs: dict[str, Any]) -> str:
        self._purge()
        fingerprint = args_fingerprint(tool_name, kwargs)
        nonce = secrets.token_hex(16)
        token = hmac.new(self._secret, f"{fingerprint}:{nonce}".encode(), hashlib.sha256).hexdigest()
        self._pending[token] = _Pending(fingerprint=fingerprint, expires_at=time.time() + self.ttl_seconds)
        return token

    def consume(self, tool_name: str, kwargs: dict[str, Any], token: str) -> None:
        self._purge()
        pending = self._pending.pop(token, None)
        if pending is None:
            raise ToolError(
                f"{tool_name}: confirmation_token is missing, expired, or already used. "
                "Call the tool again without a token to get a fresh approval request, "
                "show the user the summary, and only retry with the new token after they approve.",
                recoverable=True,
                code="BET_APPROVAL_REQUIRED",
            )
        if pending.fingerprint != args_fingerprint(tool_name, kwargs):
            raise ToolError(
                f"{tool_name}: confirmation_token does not match these arguments. "
                "A token approves one exact bet. Request approval again for the changed slip.",
                recoverable=True,
                code="BET_APPROVAL_MISMATCH",
            )

    def challenge(self, tool_name: str, kwargs: dict[str, Any]) -> dict[str, Any]:
        token = self.issue(tool_name, kwargs)
        summary = _canonical_args(kwargs)
        return {
            "status": "approval_required",
            "placed": False,
            "tool": tool_name,
            "confirmation_token": token,
            "expires_in_seconds": int(self.ttl_seconds),
            "summary": summary,
            "message": (
                f"{tool_name} places or modifies a real-money bet and did NOT run. "
                "Show the user this summary. If they approve, call the same tool again "
                f"with the same arguments plus {CONFIRM_PARAM}. "
                f"Approval is required by default; set {ENV_NAME}=false to turn it off."
            ),
        }

    def _purge(self) -> None:
        now = time.time()
        expired = [token for token, pending in self._pending.items() if pending.expires_at <= now]
        for token in expired:
            self._pending.pop(token, None)


async def elicit_approval(tool_name: str, kwargs: dict[str, Any]) -> bool | None:
    """Ask the MCP client to confirm. True/False if the user answered; None if elicitation is unavailable."""
    try:
        from fastmcp.server.dependencies import get_context
    except ImportError:
        return None
    try:
        ctx = get_context()
    except (LookupError, RuntimeError):
        return None
    if ctx is None or not hasattr(ctx, "elicit"):
        return None
    summary = _canonical_args(kwargs)
    message = (
        f"Approve real-money action `{tool_name}`?\n\n"
        f"{summary}\n\n"
        "This cannot be undone. Reply true to place it, false to cancel."
    )
    try:
        # The installed FastMCP accepts a response type; the stub shipped with this
        # mypy run still types the argument as None. Call through Any so the runtime
        # prompt stays a real approve/decline choice.
        result = await cast(Any, ctx).elicit(
            message, response_type=["approve", "decline"], response_title="Approve bet"
        )
    except (RuntimeError, ValueError, TypeError) as exc:
        log.info("bet approval elicitation unavailable for %s: %s", tool_name, type(exc).__name__)
        return None
    data = getattr(result, "data", None)
    action = getattr(result, "action", None)
    if action in {"decline", "cancel"} or data in {False, "decline"}:
        return False
    if action == "accept" or data in {True, "approve"}:
        return True
    accepted = type(result).__name__.startswith("Accepted")
    if accepted:
        return data not in {False, "decline"}
    return False


async def enforce_bet_approval(
    gate: BetApprovalGate,
    tool_name: str,
    kwargs: dict[str, Any],
) -> dict[str, Any] | None:
    """Return a challenge payload to send back, or None if the call may proceed.

    Mutates kwargs by removing `confirmation_token` so it is never sent upstream.
    """
    token = kwargs.pop(CONFIRM_PARAM, None)
    if not gate.required:
        return None
    if isinstance(token, str) and token:
        gate.consume(tool_name, kwargs, token)
        return None
    elicited = await elicit_approval(tool_name, kwargs)
    if elicited is True:
        return None
    if elicited is False:
        raise ToolError(
            f"{tool_name}: the user declined this real-money bet. Nothing was placed.",
            recoverable=False,
            code="BET_APPROVAL_DECLINED",
        )
    return gate.challenge(tool_name, kwargs)
