# Extra rows (onsite session)

Put files with new rows here, e.g. `01 new messages 10-15.xlsx`. Each file has one sheet per tab it adds rows to
(`claims`, `policies`, `messages`, `attachments`, `ai_drafts`, `voice_calls`, `voice_transcripts`), with the same
column names as the export. Columns can be left out; a new column is kept.

On every push, CI imports the export and then appends these files in name order:

- a row whose key (`claim_id`, `message_id`, …) is new is added;
- a row that is already there with the same values is skipped;
- a row whose key is there with **different** values is not written; it is logged as a conflict;
- a reference to a row that doesn't exist (e.g. a message for an unknown claim) is logged; the message is
  still linked like an orphan message;
- a sheet the pipeline doesn't know (e.g. `hotline notes`) is stored as its own table (`raw_hotline_notes`) and
  logged; a new column is added and logged. Nothing in the file is dropped.

**The AI reading.** New texts in these files have no AI reading yet, so their work items go to review (never to
the batch). To add one: `cd prep && python -m kumulus_prep.read --db output/kumulus.db --todo` lists the texts;
the readings go next to the file as `<same name>.readings.json` (e.g. `01 new messages 10-15.readings.json`) and are
used automatically, also in CI.

**The clock.** The pipeline works as of the snapshot (Tue 07:45). Rows later than that are stored but not used,
and `report.md`, the CI summary and the command line say so. To use them, move the clock:
`--snapshot "2026-07-14 11:00"`.

The import table at the top of `report.md` and the CI run summary list every file with its new rows,
conflicts and issues. Locally:

```bash
cd prep
python -m kumulus_prep --input "../data/Kumulus - Claims Export 14 July 2026.xlsx" --append "../data/extra/01 new messages 10-15.xlsx" --out output
```

If the new data is a **complete new export** (rows changed, not only added), replace the export file instead;
the database is then built fresh from it.
