"""SQLite store (SPEC P16): the export goes into SQLite unchanged, the pipeline's results go next to it.

Two layers in one database file (``output/kumulus.db``):

  raw_*   The 7 tabs and the README exactly as delivered. Values are not changed: text stays text
          (timestamps keep the sheet's 'YYYY-MM-DD HH:MM' strings), numbers stay numbers (integral
          floats are stored as integers, which is the same value), empty cells are NULL. Every row
          keeps the import it came from (``_import`` -> import_log) and its row in that file (``_row``),
          so each record can be traced back to the exact Excel row. Primary and foreign keys are
          declared; dangling references are reported in ``import_issues``, never dropped or "repaired".

  tool_*  What the pipeline derived: policy links with points, message links, duplicate merges, work
          items, deadlines, draft checks, the handbook ledger, the AI readings. Rebuilt on every run;
          the pipeline never writes the raw layer.

New data during the onsite session:
  * a complete new export  -> ``python -m kumulus_prep --input new.xlsx`` builds a fresh database
  * extra rows (any tabs)  -> ``python -m kumulus_prep --input export.xlsx --append extra.xlsx``
                              (or ``python -m kumulus_prep.store --db output/kumulus.db --append extra.xlsx``)
                              adds new rows; a row whose key exists with different values is not
                              overwritten but logged as a conflict in ``import_issues``. CI appends every
                              .xlsx in data/extra/ in name order.

Submodules:
    export_reader.py   read an .xlsx or a folder of CSVs cell by cell, without changing values
    raw_schema.py      the raw_* tables: keys, foreign keys, import_log, import_issues
    importer.py        full import and append (never overwrites), dangling-reference report
    raw_reader.py      read the raw layer back for the pipeline; imports, late rows
    tool_schema.py     the tool_* tables and the views (SQL)
    results_writer.py  write the pipeline's results into the tool_* tables
    __main__.py        command line: ``python -m kumulus_prep.store --db ... --import|--append ...``
"""

from .export_reader import read_export, sql_value, table_key
from .importer import append_export, import_export
from .raw_reader import imports, is_database, read_raw, rows_after, source_files
from .raw_schema import FOREIGN_KEYS, PRIMARY_KEYS
from .results_writer import write_results

__all__ = ["read_export", "sql_value", "table_key", "append_export", "import_export", "imports", "is_database",
           "read_raw", "rows_after", "source_files", "FOREIGN_KEYS", "PRIMARY_KEYS", "write_results"]
