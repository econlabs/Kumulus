"""Car brands and plates the customer names in their own texts (consistency check 10: the car named must be the
policy's car). The intake form is left out: it is filled from the policy, not in the customer's words.

The brands are those of every policy in the export, so a brand counts only as a whole word ("Ford", not
"Fordham").
"""

from __future__ import annotations

import re

from ..linking import PolicyMatch
from ..loader import Dataset
from ..signals import customer_texts
from ..util import plates_in


def text_mentions(ds: Dataset, members: list[str], matches: dict[str, PolicyMatch], brands: list[str]) -> list[dict]:
    """[{ref, brands, plates}] for each customer text (not the intake form) that names a brand or a plate, in the
    order of the texts. Brands in the order of ``brands``."""
    out = []
    for t in customer_texts(ds, members, matches):
        if t.source == "intake":
            continue
        named = [b for b in brands if re.search(rf"(?<![\w-]){re.escape(b)}(?![\w-])", t.text, re.IGNORECASE)]
        plates = plates_in(t.text)
        if named or plates:
            out.append({"ref": t.ref, "brands": named, "plates": plates})
    return out
