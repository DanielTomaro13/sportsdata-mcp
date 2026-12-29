"""Validate and encode caller-supplied URL path parameter values.

Path templates come from provider specs. The values that fill those templates
come from the tool caller, so they must stay inside a single path segment and
must not introduce a query string, fragment, or dot-segment.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote, unquote

from .errors import ToolError

# RFC 3986 pchar characters that are safe to leave unencoded in a path segment.
# Comma and colon stay literal because provider specs use them in path values
# (comma-joined ids; Serie A `::` identifiers). Space and other non-pchar bytes
# are percent-encoded. Slash, backslash, `?` and `#` are rejected rather than
# encoded: some upstreams decode `%2F` back into a path separator.
_PATH_SAFE = ",:@-._~!$&'()*+;="

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_UNSAFE_PATH_CHARS = frozenset("/\\?#")


def _decode_path_value(raw: str) -> str:
    """Undo percent-encoding so encoded separators cannot sneak past the checks."""
    current = raw
    for _ in range(5):
        decoded = unquote(current)
        if decoded == current:
            return current
        current = decoded
    raise ToolError(
        "path parameter contains nested percent-encoding",
        recoverable=True,
        code="INVALID_PATH_PARAM",
    )


def encode_path_value(name: str, value: object) -> str:
    """Return a single encoded path segment for ``value``.

    Legitimate values used by the catalogue — ids, slugs, comma-joined lists,
    names with spaces, `::` identifiers — survive. Values that would change the
    endpoint or split the segment are rejected.
    """
    if isinstance(value, (list, tuple)):
        raw = ",".join(str(v) for v in value)
    else:
        raw = str(value)
    if raw == "":
        raise ToolError(
            f"path param '{name}' must not be empty",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    decoded = _decode_path_value(raw)
    if any(unicodedata.category(ch)[0] == "C" for ch in decoded):
        raise ToolError(
            f"path param '{name}' contains control characters",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    if any(ch in decoded for ch in _UNSAFE_PATH_CHARS):
        raise ToolError(
            f"path param '{name}' contains characters that cannot appear in a URL path segment",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    if decoded in {".", ".."}:
        raise ToolError(
            f"path param '{name}' must not be a dot segment",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    return quote(decoded, safe=_PATH_SAFE, encoding="utf-8", errors="strict")


def interpolate_path_template(template: str, values: dict[str, object]) -> str:
    """Fill ``{name}`` placeholders in ``template`` with encoded path values.

    Substitution is done in one pass so a caller value cannot introduce a new
    placeholder that a later replacement would expand.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise ToolError(
                f"missing required path param '{name}'",
                recoverable=True,
                code="MISSING_PATH_PARAM",
            )
        return encode_path_value(name, values[name])

    return _PLACEHOLDER.sub(replace, template)


def assert_safe_request_path(url: str) -> None:
    """Reject a request path that could leave the intended endpoint.

    Called after interpolation as a last check before the HTTP client joins the
    path onto the provider base URL.
    """
    if not isinstance(url, str) or not url.startswith("/"):
        raise ToolError(
            "request path must be an absolute path",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    if any(ch in url for ch in "?#\\"):
        raise ToolError(
            "request path must not contain a query, fragment, or backslash",
            recoverable=True,
            code="INVALID_PATH_PARAM",
        )
    for segment in url.split("/"):
        if segment == "":
            continue
        decoded = _decode_path_value(segment)
        if decoded in {".", ".."} or any(ch in decoded for ch in _UNSAFE_PATH_CHARS):
            raise ToolError(
                "request path contains an unsafe segment",
                recoverable=True,
                code="INVALID_PATH_PARAM",
            )
        if any(unicodedata.category(ch)[0] == "C" for ch in decoded):
            raise ToolError(
                "request path contains control characters",
                recoverable=True,
                code="INVALID_PATH_PARAM",
            )
