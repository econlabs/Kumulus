"""The reading prompt: the same instructions for Claude in a chat and for a model behind the API.

It is the text of prep/claude/reading_prompt.md followed by what rules.json defines: every parameter with
its allowed values and their meaning, the lists (deadlines, amounts), the question types and the maximum
quote length. Changing a parameter in rules.json changes the prompt and the validator together.
"""

from __future__ import annotations

from ..paths import CLAUDE_DIR

PROMPT_FILE = CLAUDE_DIR / "reading_prompt.md"


def prompt(rules: dict) -> str:
    """Build the full prompt from reading_prompt.md and the ``reading`` and ``intents`` sections of the rules."""
    R = rules["reading"]
    lines = [PROMPT_FILE.read_text(encoding="utf-8").rstrip(), "", "## Parameters", ""]
    # One line per parameter: `glass`: `broken` = ...; `intact` = ...
    for name, values in R["params"].items():
        lines.append(f"- `{name}`: " + "; ".join(f"`{v}` = {means.rstrip('.')}" for v, means in values.items()))
    lines += ["", "## Lists (each entry with a quote)", ""]
    lines += [f"- `{name}`: {text}" for name, text in R["lists"].items()]
    lines += ["", "## Question types", ""]
    lines += [f"- `{i['id']}`: {i['label']}" for i in rules["intents"]]
    lines += ["", f"Quotes: at most {R['quote_max_chars']} characters."]
    return "\n".join(lines) + "\n"
