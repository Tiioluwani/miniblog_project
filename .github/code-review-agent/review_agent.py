"""
review_agent.py
---------------
Sets up the PydanticAI agent backed by MiniMax-M2.5 and defines the
structured output schema for the code review.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings


# ---------------------------------------------------------------------------
# Output schema
# ---------------------------------------------------------------------------

class ReviewIssue(BaseModel):
    """A single problem found during the review."""

    severity: str = Field(
        description="How serious the issue is: 'high', 'medium', or 'low'."
    )
    description: str = Field(
        description="A clear explanation of the issue."
    )
    suggestion: str = Field(
        description="A concrete suggestion for fixing it."
    )
    file_path: Optional[str] = Field(
        default=None,
        description="The file where the issue was found, if identifiable.",
    )
    line_reference: Optional[str] = Field(
        default=None,
        description="The relevant line number(s) or range (e.g. '42' or '10-15').",
    )


class CodeReview(BaseModel):
    """Fully structured result returned by the AI reviewer."""

    bugs: List[ReviewIssue] = Field(
        default_factory=list,
        description="Logic errors, incorrect behaviour, or crash-prone code.",
    )
    security_issues: List[ReviewIssue] = Field(
        default_factory=list,
        description="Vulnerabilities such as SQL injection, XSS, hardcoded secrets, etc.",
    )
    style_problems: List[ReviewIssue] = Field(
        default_factory=list,
        description="Naming, formatting, dead code, or readability concerns.",
    )
    summary: str = Field(
        description="A short overall assessment of the pull request (2-4 sentences)."
    )


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """
You are an expert software engineer performing a thorough code review.
You will receive a unified diff of a pull request.

Your job is to identify problems in **only the added lines** (lines starting
with '+', ignoring the leading '+' character). Do not flag unchanged context
lines (starting with ' ') or removed lines (starting with '-').

Categorise every problem you find into one of three buckets:
  • bugs            – logic errors, wrong behaviour, potential crashes
  • security_issues – injection flaws, auth bypasses, exposed secrets, weak crypto
  • style_problems  – naming violations, dead code, poor readability, missing docs

For each issue provide:
  - severity      : "high" | "medium" | "low"
  - description   : what is wrong and why it matters
  - suggestion    : a specific, actionable fix
  - file_path     : the file name from the diff header (e.g. "src/app.py")
  - line_reference: the approximate line number(s) in the diff

Be concise but precise.  If no issues exist in a category, return an empty list.
End with a short overall summary of the PR quality.
""".strip()


# ---------------------------------------------------------------------------
# Agent factory
# ---------------------------------------------------------------------------

def build_agent(api_key: str) -> Agent[None, CodeReview]:
    """
    Construct and return a PydanticAI Agent that uses MiniMax-M2.5.

    Temporarily routed through OpenRouter for testing.
    Switch base_url and model back to the official MiniMax endpoint once confirmed.
    """
    provider = OpenAIProvider(
        # TODO: restore to "https://api.minimaxi.chat/v1" after testing
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )

    # TODO: restore to "MiniMax-M2.5" after testing
    model = OpenAIChatModel("minimax/minimax-m2.5", provider=provider)

    agent: Agent[None, CodeReview] = Agent(
        model=model,
        output_type=CodeReview,
        system_prompt=SYSTEM_PROMPT,
        model_settings=ModelSettings(max_tokens=4096),
    )

    return agent


# ---------------------------------------------------------------------------
# Public helper
# ---------------------------------------------------------------------------

async def analyze_diff(diff: str, minimax_api_key: str) -> CodeReview:
    """
    Send *diff* to MiniMax-M2.5 and return a structured CodeReview.

    Parameters
    ----------
    diff:
        The raw unified diff text fetched from GitHub (or a local fixture).
    minimax_api_key:
        Your MiniMax API key.

    Returns
    -------
    CodeReview
        A Pydantic model with bugs, security_issues, style_problems, and summary.
    """
    agent = build_agent(minimax_api_key)

    user_message = (
        "Please review the following pull-request diff and return a structured "
        "code review:\n\n```diff\n" + diff + "\n```"
    )

    result = await agent.run(user_message)
    return result.output


# ---------------------------------------------------------------------------
# Formatting helper
# ---------------------------------------------------------------------------

def format_review_as_markdown(review: CodeReview) -> str:
    """
    Convert a CodeReview object into a human-readable Markdown string
    suitable for posting as a GitHub PR comment.
    """
    lines: List[str] = ["# 🤖 AI Code Review\n"]

    def _render_section(title: str, emoji: str, issues: List[ReviewIssue]) -> None:
        lines.append(f"## {emoji} {title}\n")
        if not issues:
            lines.append("_No issues found._\n")
            return
        for i, issue in enumerate(issues, start=1):
            loc = ""
            if issue.file_path:
                loc += f"`{issue.file_path}`"
            if issue.line_reference:
                loc += f" line {issue.line_reference}"
            loc_str = f" — {loc}" if loc else ""
            lines.append(
                f"**{i}. [{issue.severity.upper()}]{loc_str}**\n\n"
                f"- **Problem:** {issue.description}\n"
                f"- **Fix:** {issue.suggestion}\n"
            )

    _render_section("Bugs", "🐛", review.bugs)
    _render_section("Security Issues", "🔒", review.security_issues)
    _render_section("Style Problems", "🎨", review.style_problems)

    lines.append("## 📝 Summary\n")
    lines.append(review.summary + "\n")
    lines.append(
        "\n---\n_Review generated by MiniMax-M2.5 via the AI Code Review Agent._"
    )

    return "\n".join(lines)
