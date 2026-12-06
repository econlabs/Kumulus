# Case data

The four files that came with the case, unchanged. Only the upload prefixes were removed from the file names.
All people, plates and numbers in them are made up (README tab of the export).

| File | What it is | SHA-256 (first 12) |
|---|---|---|
| `Kumulus - Claims Export 14 July 2026.xlsx` | Lena's queue on Tue 14 July 2026 at 07:45: a README tab and 7 data tabs | `f79e4a443c42` |
| `raw-upload.xlsx` | The same 8 tabs and rows as the export, without formatting | `556e12f51670` |
| `raw-upload1.xlsx` | Byte-identical copy of `raw-upload.xlsx` (same SHA-256), so it adds no information | `556e12f51670` |
| `Kumulus - Claims Handbook.docx` | The rules claims handlers follow (covers, R1–R7, mobility) and the German terms; plain text in [`../docs/handbook.md`](../docs/handbook.md) | `a0b9874d96c7` |

The pipeline in [`../prep`](../prep) reads the export, the raw upload or one CSV per tab. All three give the same output; a test checks this.
It first imports the file unchanged into a SQLite database (`prep/output/kumulus.db`, tables `raw_*`), then works
from there. Rows that arrive during the onsite session go into [`extra/`](extra/README.md); they are added,
never overwriting what is there.

## Tabs

| Tab | Rows | One row per | Links |
|---|---:|---|---|
| `claims` | 270 | claim in Lena's queue | `policy_id` → `policies` (empty in 69 claims) |
| `policies` | 249 | policy behind a claim | |
| `messages` | 583 | message, incoming and outgoing, any channel | `claim_id` → `claims` (empty in 11 messages) |
| `attachments` | 741 | file attached to a message | `message_id` → `messages` |
| `ai_drafts` | 304 | reply the AI drafted, and what Lena did with it | `claim_id` → `claims`; `in_reply_to` → `messages` (pre-storm drafts only) |
| `voice_calls` | 40 | call the voice agent answered overnight | `claim_id` → `claims` |
| `voice_transcripts` | 868 | spoken turn in a call | `call_id` → `voice_calls` |

Timestamps are local time (Europe/Berlin), `YYYY-MM-DD HH:MM`. Customer messages are English translations of German originals.
