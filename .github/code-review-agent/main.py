"""
main.py
-------
Entry point for the AI Code Review Agent.

The agent can be triggered in three ways:

1. GitHub Actions (automatic) ─ a workflow passes the PR URL as a positional
   argument whenever a pull request is opened, updated, or reopened.  The
   GITHUB_TOKEN secret is injected automatically by Actions; only
   MINIMAX_API_KEY needs to be configured in repository settings.

2. Local dry-run ─ fetch a real PR diff via MCP and print the review without
   posting it to GitHub.

3. Demo mode ─ analyse the bundled fixture diff locally.  No GitHub token or
   Docker installation required.

Usage
-----
    # GitHub Actions / real PR (posts the review as a PR comment):
    python main.py https://github.com/owner/repo/pull/42

    # Real PR, print only — do not post to GitHub:
    python main.py https://github.com/owner/repo/pull/42 --dry-run

    # Demo with bundled sample diff (no credentials needed):
    python main.py --demo
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from mcp_client import fetch_pr_diff, parse_pr_url, post_pr_review
from review_agent import analyze_diff, format_review_as_markdown

# Path to the bundled fixture diff used in --demo mode
FIXTURE_DIFF = Path(__file__).parent / "tests" / "fixtures" / "sample.diff"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="code-review-agent",
        description=(
            "AI-powered code review agent — fetches a GitHub PR diff via the "
            "GitHub MCP server, analyses it with MiniMax-M2.5, and posts "
            "structured feedback back to the PR."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python main.py https://github.com/owner/repo/pull/42\n"
            "  python main.py https://github.com/owner/repo/pull/42 --dry-run\n"
            "  python main.py --demo"
        ),
    )

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "pr_url",
        nargs="?",
        metavar="PR_URL",
        help="Full GitHub pull-request URL.",
    )
    source.add_argument(
        "--demo",
        action="store_true",
        help=(
            "Analyse the bundled fixture diff and print the review to stdout. "
            "No GitHub token or Docker required."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Fetch a real PR diff and print the review, but do NOT post it to "
            "GitHub. Useful for previewing output before enabling the workflow."
        ),
    )

    return parser


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------

async def run(args: argparse.Namespace) -> None:

    # ── 1. Load .env (silently ignored if the file does not exist) ─────────
    load_dotenv()

    # TODO: restore to MINIMAX_API_KEY after testing
    minimax_api_key = os.getenv("OPENROUTER_API_KEY")
    if not minimax_api_key:
        sys.exit(
            "Error: OPENROUTER_API_KEY is not set.\n"
            "  • Add it to your .env file for local runs.\n"
            "  • Add it as a repository secret for GitHub Actions."
        )

    # ── 2. Obtain the diff ─────────────────────────────────────────────────
    if args.demo:
        if not FIXTURE_DIFF.exists():
            sys.exit(f"Fixture file not found: {FIXTURE_DIFF}")
        print(f"[demo] Loading sample diff from {FIXTURE_DIFF} …\n")
        diff_text = FIXTURE_DIFF.read_text(encoding="utf-8")
        owner = repo = None
        pr_number = None

    else:
        github_token = os.getenv("GITHUB_TOKEN")
        if not github_token:
            sys.exit(
                "Error: GITHUB_TOKEN is not set.\n"
                "  • In GitHub Actions this is provided automatically via\n"
                "    secrets.GITHUB_TOKEN — check your workflow permissions.\n"
                "  • For local runs, export GITHUB_TOKEN=<your-pat> in your shell."
            )

        try:
            owner, repo, pr_number = parse_pr_url(args.pr_url)
        except ValueError as exc:
            sys.exit(f"Error: {exc}")

        print(f"Fetching diff for {owner}/{repo} PR #{pr_number} via GitHub MCP server …")
        try:
            diff_text = await fetch_pr_diff(owner, repo, pr_number, github_token)
        except Exception as exc:
            sys.exit(
                f"Error fetching diff via MCP: {exc}\n\n"
                "Troubleshooting tips:\n"
                "  • Is Docker installed and the daemon running?\n"
                "  • Is GITHUB_TOKEN valid and does it have 'repo' scope?\n"
                "  • Try: docker pull ghcr.io/github/github-mcp-server"
            )

        if not diff_text.strip():
            sys.exit("The pull request diff is empty (PR may already be merged or have no changes).")

        print(f"Received {len(diff_text):,} characters of diff.\n")

    # ── 3. AI analysis ─────────────────────────────────────────────────────
    print("Analysing diff with MiniMax-M2.5 …\n")
    try:
        review = await analyze_diff(diff_text, minimax_api_key)
    except Exception as exc:
        sys.exit(f"Error calling MiniMax API: {exc}")

    # ── 4. Format as Markdown ──────────────────────────────────────────────
    markdown_report = format_review_as_markdown(review)

    # ── 5. Print to stdout ─────────────────────────────────────────────────
    separator = "=" * 70
    print(separator)
    # Encode with 'replace' so emoji render gracefully on Windows cp1252 terminals
    safe_report = markdown_report.encode(
        sys.stdout.encoding or "utf-8", errors="replace"
    ).decode(sys.stdout.encoding or "utf-8")
    print(safe_report)
    print(separator + "\n")

    # ── 6. Post or skip ────────────────────────────────────────────────────
    if args.demo or args.dry_run:
        mode = "demo" if args.demo else "dry-run"
        print(f"[{mode}] Review printed above. Remove --{mode.replace('_', '-')} to post to GitHub.")
        return

    github_token = os.getenv("GITHUB_TOKEN")
    print(f"Posting review to {owner}/{repo} PR #{pr_number} via GitHub MCP server …")
    try:
        await post_pr_review(owner, repo, pr_number, github_token, markdown_report)
    except Exception as exc:
        sys.exit(f"Error posting review via MCP: {exc}")

    print("Review posted successfully.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
