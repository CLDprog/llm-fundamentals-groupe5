"""Reads the prompts from prompts/*.md, so the model receives exactly the versioned text
in the repository (a prompt is code). No API call here: only src/llm.py calls the API."""
import re
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def _block(md, heading):
    """The text inside the ```text fence that follows the heading '## <heading>'."""
    m = re.search(rf"## {heading}\s*```text\r?\n(.*?)\r?\n```", md, re.DOTALL)
    if not m:
        raise ValueError(f"no ```text block under '## {heading}'")
    return m.group(1)


def load(path):
    """(system prompt, user-message template) of one prompt file, e.g. prompts/route_zero_shot.md"""
    md = Path(path).read_text(encoding="utf-8")
    return _block(md, "System prompt"), _block(md, "User message")


def user_message(template, ticket):
    """The ticket put in its place in the template, inside the <ticket> tags.
    str.replace and not str.format: a ticket may contain braces { }."""
    return template.replace("{ticket}", ticket.strip())