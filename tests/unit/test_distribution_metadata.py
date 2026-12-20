"""The files that describe this server to the outside world must not drift.

server.json, manifest.json and pyproject.toml each carry a version, and server.json and
manifest.json each carry a description with counts in it. Nothing recomputes them, so
they rot silently — and the rot is only visible to USERS, in a registry listing or an
install dialog, never to us.

This is not hypothetical. When these tests were written, server.json advertised
"~500 tools, 28 providers" at version 0.22.1 while the package was 0.23.1 with 736 tools
across 60 providers. The publish workflow's only defence was a comment saying "keep the
version in server.json in lockstep with pyproject.toml".
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest

from sportsdata_mcp.spec_loader import expand_wildcard_groups, load_all_specs

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _pyproject_version() -> str:
    m = re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(), re.MULTILINE)
    assert m
    return m.group(1)


def _counts() -> tuple[int, int, int]:
    """Providers, TOOLS, keyless providers.

    Tools means `all_tools()` — endpoints plus dispatchers — because that is what the
    server actually registers and therefore what a user gets. Counting endpoints alone
    undercounted by 15 and made every public claim quietly wrong in our own favour's
    opposite direction.
    """
    specs = load_all_specs()
    free = {g.split(".")[0] for g in expand_wildcard_groups(["free"], specs)}
    return len(specs), sum(len(s.all_tools()) for s in specs), len(free)


@pytest.mark.parametrize("path,pointer", [
    ("server.json", ("version",)),
    ("server.json", ("packages", 0, "version")),
    ("manifest.json", ("version",)),
])
def test_versions_are_in_lockstep_with_pyproject(path, pointer):
    """A registry entry pointing at a version that is not on PyPI is a broken install."""
    node = json.loads((ROOT / path).read_text())
    for key in pointer:
        node = node[key]
    assert node == _pyproject_version(), f"{path}{list(pointer)} is stale"


def test_advertised_counts_are_not_wildly_wrong():
    """Exact counts would fail on every provider added, which teaches people to edit the
    test rather than the metadata. A 20% band still catches the real failure mode:
    numbers left untouched across many releases."""
    nprov, ntool, _ = _counts()
    text = (ROOT / "server.json").read_text() + (ROOT / "manifest.json").read_text()
    for claimed in (int(m) for m in re.findall(r"(\d+)\s+tools", text)):
        assert abs(claimed - ntool) <= ntool * 0.2, f"'{claimed} tools' vs {ntool} actual"
    for claimed in (int(m) for m in re.findall(r"(\d+)\s+providers", text)):
        assert abs(claimed - nprov) <= nprov * 0.2, f"'{claimed} providers' vs {nprov} actual"


def test_readme_counts_are_not_wildly_wrong():
    text = (ROOT / "README.md").read_text()
    nprov, ntool, _ = _counts()
    # The summary block only — up to the first subsection. Everything this test knows how
    # to judge is a claim about the WHOLE catalogue, and the subsections below deliberately
    # make SCOPED claims ("145 tools across eight Australian books") that are true and
    # would fail a total-vs-total comparison. Those are guarded by their own test below.
    head = text[: min(text.index("\n## "), text.index("\n### "))]
    for claimed in (int(m) for m in re.findall(r"~?(\d+) tools", head)):
        assert abs(claimed - ntool) <= ntool * 0.2, f"README says '{claimed} tools', actual {ntool}"
    for claimed in (int(m) for m in re.findall(r"~?(\d+) providers", head)):
        assert abs(claimed - nprov) <= nprov * 0.2, f"README says '{claimed} providers', actual {nprov}"


def test_readme_australian_book_claim_is_accurate():
    """The "Is this for you?" section scopes the product honestly, so its numbers have to
    hold too — an overstated AU figure is worse than no figure, because it is the one
    claim a user checks against their own experience in the first minute."""
    import re as _re

    from sportsdata_mcp.spec_loader import load_all_specs

    text = (ROOT / "README.md").read_text()
    section = text[text.index("### Is this for you?") :]
    section = section[: section.index("\n### ", 1)]

    au = [s for s in load_all_specs() if (s.provider.region or []) == ["AU"]]
    au_tools = sum(len(s.all_tools()) for s in au)
    rest_tools = sum(len(s.all_tools()) for s in load_all_specs()) - au_tools

    claimed_au = int(_re.search(r"\*\*(\d+) tools across eight\s+Australian books\*\*", section).group(1))
    assert claimed_au == au_tools, f"README claims {claimed_au} AU tools, actual {au_tools}"
    assert len(au) == 8, f"README says eight Australian books, specs declare {len(au)}"

    m_rest = _re.search(r"\*\*(\d+)\s*\n?tools across (\d+) providers\*\*", section)
    assert m_rest is not None, "README missing non-AU tools/providers claim"
    claimed_rest = int(m_rest.group(1))
    claimed_rest_provs = int(m_rest.group(2))
    assert claimed_rest == rest_tools, f"README claims {claimed_rest} non-AU tools, actual {rest_tools}"

    # "…K of those need no key" was the one number here nothing checked, which is how
    # it went up by 13 for a provider whose ten keyed tools all 401 without one. Counted
    # per TOOL, through the same `key_required` the `free` preset and Auth: line use.
    from sportsdata_mcp.spec import key_required

    rest = [s for s in load_all_specs() if (s.provider.region or []) != ["AU"]]
    assert claimed_rest_provs == len(rest), (
        f"README claims {claimed_rest_provs} non-AU providers, actual {len(rest)}"
    )
    keyless = sum(
        1 for s in rest for t in s.all_tools()
        if not key_required(s.provider, getattr(t, "auth", "default"))
    )
    claimed_keyless = int(_re.search(r"(\d+) of those\s+need no key", section).group(1))
    assert claimed_keyless == keyless, f"README says {claimed_keyless} need no key, actual {keyless}"


def test_every_manifest_key_maps_to_a_real_env_var():
    """A key prompt that writes an env var nothing reads is worse than no prompt: the
    user pastes a credential, sees no error, and gets no data."""
    from sportsdata_mcp.spec import auth_env_names

    manifest = json.loads((ROOT / "manifest.json").read_text())
    declared = {env for spec in load_all_specs() for env in auth_env_names(spec.provider)}
    for name in manifest["server"]["mcp_config"]["env"]:
        assert name in declared, f"manifest sets {name}, but no spec reads it"


def test_smithery_and_manifest_offer_the_same_keys():
    """Two install surfaces that disagree about which providers exist is a support
    burden nobody notices until someone asks why the extension has a field the web
    install doesn't."""
    manifest = json.loads((ROOT / "manifest.json").read_text())
    smithery = (ROOT / "smithery.yaml").read_text()
    for env in manifest["server"]["mcp_config"]["env"]:
        assert env in smithery, f"{env} is offered in manifest.json but not smithery.yaml"


def test_free_is_the_advertised_default_everywhere():
    """`free` needing no setup is the headline promise; a default of `all` would greet a
    new user with tools that cannot work."""
    manifest = json.loads((ROOT / "manifest.json").read_text())
    assert manifest["user_config"]["groups"]["default"] == "free"
    assert 'default: "free"' in (ROOT / "smithery.yaml").read_text()


def test_server_json_description_fits_the_registry_limit():
    """The MCP registry rejects a description over 100 characters with a 422, and it does
    so at publish time — after PyPI has already gone out, which is the worst moment to
    discover it. v0.24.1's first registry publish failed exactly this way at 143 chars.
    """
    description = json.loads((ROOT / "server.json").read_text())["description"]
    assert len(description) <= 100, f"{len(description)} chars: {description}"


def test_server_json_matches_the_registry_schema_shape():
    """Cheap structural check on the fields the registry validates, so a malformed entry
    fails here rather than after a release is already public."""
    d = json.loads((ROOT / "server.json").read_text())
    assert d["name"].startswith("io.github."), d["name"]
    assert d["repository"]["url"].startswith("https://github.com/")
    assert d["packages"], "no package declared — the registry entry would be uninstallable"
    for pkg in d["packages"]:
        assert pkg["registryType"] == "pypi"
        assert pkg["identifier"] == "sportsdata-mcp"
        assert pkg["transport"]["type"] in {"stdio", "http", "sse", "streamable-http"}
