"""Where the pipeline finds its files, in one place.

The repository layout (SPEC 5.3):

    <repo>/data/            the claims export as received, and data/extra/ for rows added onsite
    <repo>/prep/            this pipeline: rules.json, config.yaml, claude/, output/
    <repo>/prep/claude/     files written by Claude: the AI readings, the reading prompt, the answers
    <repo>/.env             optional API keys for the scripts that call a model (never committed)
"""

from __future__ import annotations

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent      # prep/kumulus_prep
PREP_DIR = PACKAGE_DIR.parent                      # prep
REPO_DIR = PREP_DIR.parent                         # the repository root
CLAUDE_DIR = PREP_DIR / "claude"
EXTRA_DATA_DIR = REPO_DIR / "data" / "extra"
ENV_FILE = REPO_DIR / ".env"
DEFAULT_EXPORT = REPO_DIR / "data" / "Kumulus - Claims Export 14 July 2026.xlsx"
