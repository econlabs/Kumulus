"""The texts that can be read: every inbound message with a body and every call transcript.

A unit is keyed ``(source, id)``: ``("message", "MSG-10721")`` or ``("call", "CALL-0007")``. The raw text
comes from the raw_* tables unchanged; a call becomes its transcript, one line per turn ("Caller: ...").
Its SHA-256 lets the validator notice when a text changed after it was read.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path


def norm(text: str) -> str:
    """Collapse all whitespace to single spaces, so a quote matches across line breaks."""
    return " ".join((text or "").split())


def sha256(text: str) -> str:
    """SHA-256 of a text in UTF-8, as stored in a reading (``text_sha256``)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def text_units(db_path: str | Path) -> dict[tuple[str, str], dict]:
    """Every text that can be read, keyed (source, id), in import order.

    Each unit: {source, id, claim_id, at, channel, author, raw_text, text_sha256}.
    """
    con = sqlite3.connect(db_path)
    try:
        units = {}
        # Inbound messages with text; outbound messages are ours and need no reading.
        for mid, cid, at, channel, author, body in con.execute(
                "SELECT message_id, claim_id, sent_at, channel, author, body FROM raw_messages "
                "WHERE direction = 'inbound' AND body IS NOT NULL AND TRIM(body) <> '' ORDER BY _import, _row"):
            units[("message", mid)] = {"source": "message", "id": mid, "claim_id": cid, "at": at,
                                       "channel": channel, "author": author, "raw_text": body,
                                       "text_sha256": sha256(body)}
        # Calls: the turns in spoken order. t_seconds is text in the sheet, so it is sorted as a number.
        for call_id, cid, at in con.execute(
                "SELECT call_id, claim_id, started_at FROM raw_voice_calls ORDER BY _import, _row"):
            turns = con.execute("SELECT speaker, text FROM raw_voice_transcripts WHERE call_id = ? "
                                "ORDER BY CAST(t_seconds AS REAL), _import, _row", (call_id,)).fetchall()
            if not turns:
                continue
            text = "\n".join(f"{speaker}: {t}" for speaker, t in turns)
            units[("call", call_id)] = {"source": "call", "id": call_id, "claim_id": cid, "at": at,
                                        "channel": "voice", "author": None, "raw_text": text,
                                        "text_sha256": sha256(text)}
        return units
    finally:
        con.close()
