"""
mcp_client.py
-------------
All GitHub operations are performed through the official GitHub MCP server
(https://github.com/github/github-mcp-server) over the MCP (Model Context
Protocol) stdio transport.

This module replaces every direct GitHub REST API call with a structured
MCP tool invocation, keeping authentication and API versioning concerns
inside the server rather than in application code.

The server is run as a short-lived Docker container for each operation.
Docker must be installed and the daemon must be running.
"""

from __future__ import annotations

import os
import re

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


# ---------------------------------------------------------------------------
# URL parsing  (no network required)
# ---------------------------------------------------------------------------

_PR_URL_RE = re.compile(
    r"https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<number>\d+)"
)


def parse_pr_url(url: str) -> tuple[str, str, int]:
    """
    Extract (owner, repo, pull_number) from a GitHub PR URL.

    Raises
    ------
    ValueError
        If the URL does not match a valid GitHub PR URL pattern.

    Examples
    --------
    >>> parse_pr_url("https://github.com/psf/requests/pull/6525")
    ('psf', 'requests', 6525)
    """
    match = _PR_URL_RE.search(url)
    if not match:
        raise ValueError(
            f"Could not parse a GitHub PR URL from: {url!r}\n"
            "Expected format: https://github.com/owner/repo/pull/123"
        )
    return match.group("owner"), match.group("repo"), int(match.group("number"))


# ---------------------------------------------------------------------------
# MCP server bootstrap
# ---------------------------------------------------------------------------

def _server_params(github_token: str) -> StdioServerParameters:
    """
    Build the parameters needed to launch the GitHub MCP server.

    Runs the official image (ghcr.io/github/github-mcp-server) as a
    temporary Docker container that communicates over stdin / stdout.

    The token is injected through the host environment so it does not
    appear in the Docker argument list (and therefore not in process
    listings or shell history).
    """
    return StdioServerParameters(
        command="docker",
        args=[
            "run",
            "--interactive",  # keep stdin open for the MCP protocol
            "--rm",           # remove the container automatically when done
            "--env", "GITHUB_PERSONAL_ACCESS_TOKEN",
            "ghcr.io/github/github-mcp-server",
        ],
        # Passes the token into the subprocess environment so that the
        # Docker `--env NAME` flag (without a value) can forward it.
        env={
            "GITHUB_PERSONAL_ACCESS_TOKEN": github_token,
            # Carry the host PATH so Docker can resolve its own binary.
            "PATH": os.environ.get("PATH", ""),
        },
    )


def _first_text(content: list) -> str:
    """
    Return the text from the first TextContent block in an MCP result.

    Falls back to a string representation if no TextContent is found, so
    callers always get a usable string rather than an exception.
    """
    for block in content:
        if isinstance(block, TextContent):
            return block.text
        # Some MCP SDK versions expose the attribute without the class check
        if hasattr(block, "text"):
            return block.text
    return str(content)


# ---------------------------------------------------------------------------
# Public async API
# ---------------------------------------------------------------------------

async def fetch_pr_diff(
    owner: str,
    repo: str,
    pr_number: int,
    github_token: str,
) -> str:
    """
    Fetch the unified diff for a pull request via the GitHub MCP server.

    Uses the ``pull_request_read`` MCP tool with ``method="get_diff"``, which
    returns the same raw unified diff that the GitHub REST API produces when
    called with ``Accept: application/vnd.github.v3.diff``.

    Parameters
    ----------
    owner, repo:
        Repository coordinates (e.g. ``"psf"``, ``"requests"``).
    pr_number:
        The integer pull request number.
    github_token:
        A GitHub personal access token, or the ``GITHUB_TOKEN`` secret that
        GitHub Actions makes available automatically.

    Returns
    -------
    str
        Raw unified diff text.

    Raises
    ------
    Exception
        Re-raises any MCP / Docker error with the original message intact.
    """
    params = _server_params(github_token)

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool(
                "pull_request_read",
                arguments={
                    "method": "get_diff",
                    "owner": owner,
                    "repo": repo,
                    "pullNumber": pr_number,
                },
            )

    return _first_text(result.content)


async def post_pr_review(
    owner: str,
    repo: str,
    pr_number: int,
    github_token: str,
    body: str,
) -> None:
    """
    Post a review comment on a pull request via the GitHub MCP server.

    Uses the ``pull_request_review_write`` MCP tool with ``method="create"``
    and ``event="COMMENT"`` — this leaves a top-level review without approving
    or requesting changes, which is the right behaviour for an automated
    AI reviewer.

    Parameters
    ----------
    owner, repo:
        Repository coordinates.
    pr_number:
        The integer pull request number.
    github_token:
        A GitHub personal access token, or the Actions ``GITHUB_TOKEN``.
    body:
        Markdown-formatted review text to post.
    """
    params = _server_params(github_token)

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            await session.call_tool(
                "pull_request_review_write",
                arguments={
                    "method": "create",
                    "owner": owner,
                    "repo": repo,
                    "pullNumber": pr_number,
                    "body": body,
                    "event": "COMMENT",
                },
            )
