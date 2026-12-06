"""Schema and data version of the JSON (SPEC P1).

``schema_version`` is the version of the data contract (docs/spec-drafts/src/types.ts); the app refuses a
document with a schema it doesn't know. ``data_version`` identifies the data the app shows: the first 12 hex
characters of a SHA-256 over every imported file (as recorded in import_log), the rules (rules.json merged
with config.yaml), every readings file and the Claude answers. Lena's saved work is keyed by it, so new data
onsite is recognised, and a change of a rule, a number, a reading or an answer gives a new version.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCHEMA_VERSION = 1


def data_version(imports: list[dict], rules: dict, files: list[Path]) -> str:
    """The 12-character data version (see the module docstring).

    Args:
        imports: meta.imports (each with the SHA-256 of its file).
        rules: the merged rules; its content (not the file bytes) counts, so a comment in config.yaml doesn't.
        files: readings and answers files; a missing file counts as absent.
    """
    h = hashlib.sha256()
    for imp in imports:
        h.update(imp["sha256"].encode())
    h.update(json.dumps(rules, sort_keys=True, ensure_ascii=False, default=str).encode())
    for f in files:
        f = Path(f)
        h.update(f.name.encode())
        h.update(f.read_bytes() if f.exists() else b"<absent>")
    return h.hexdigest()[:12]
