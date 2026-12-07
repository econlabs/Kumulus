/**
 * A workspace.db in memory for tests (SQLite WASM runs in Node for in-memory databases): the same schema file the
 * app and the pipeline use, and the same queries the worker runs.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import sqlite3InitModule from '@sqlite.org/sqlite-wasm';
import type { Connection } from '../../src/db/writes';
import type { WorkspaceRows } from '../../src/db/protocol';
import {
  SQL_ACTION_COUNT, SQL_ACTIVITY, SQL_ANSWERS, SQL_HANDOVERS, SQL_LAST_ACTION, SQL_LINKS, SQL_LOG, SQL_MESSAGES, SQL_STATES,
  SQL_TEXTS,
} from '../../src/db/queries';

const SCHEMA = readFileSync(fileURLToPath(new URL('../../../prep/kumulus_prep/workspace/schema.sql', import.meta.url)), 'utf8');

export type TestDb = Connection & { close(): void; pointer?: unknown };

/** A fresh workspace with its tables and session. */
export async function newWorkspace(dataVersion = 'test'): Promise<{ db: TestDb; sqlite3: Awaited<ReturnType<typeof sqlite3InitModule>> }> {
  const sqlite3 = await sqlite3InitModule();
  const db = new sqlite3.oo1.DB(':memory:', 'c') as unknown as TestDb;
  db.exec(SCHEMA);
  db.exec({ sql: `INSERT INTO app_session VALUES ('schema', '1'), ('data_version', ?)`, bind: [dataVersion] });
  return { db, sqlite3 };
}

/** The rows the worker would return. */
export function readRows(db: TestDb): WorkspaceRows {
  return {
    session: Object.fromEntries(db.selectObjects('SELECT key, value FROM app_session').map((r) => [String(r.key), String(r.value)])),
    actions: Number(db.selectValue(SQL_ACTION_COUNT)),
    lastActionAt: (db.selectValue(SQL_LAST_ACTION) as string | null) ?? null,
    messages: db.selectObjects(SQL_MESSAGES),
    handovers: db.selectObjects(SQL_HANDOVERS),
    states: db.selectObjects(SQL_STATES),
    links: db.selectObjects(SQL_LINKS),
    texts: db.selectObjects(SQL_TEXTS),
    log: db.selectObjects(SQL_LOG),
    answers: db.selectObjects(SQL_ANSWERS),
    activity: db.selectObjects(SQL_ACTIVITY),
  };
}
