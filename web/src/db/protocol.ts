/**
 * The messages between the screen (main thread) and the database worker (SPEC 14.2, A6).
 *
 * Every request carries an id; the worker answers each one exactly once, with a result or an error message.
 * Only plain data crosses the boundary (structured clone): rows as objects, files as bytes.
 */

import type { NewAction } from './actions';

/** How the workspace is stored in this browser window. */
export type Storage = 'opfs' | 'memory';

/** What opening the databases found. */
export interface OpenInfo {
  /** 'opfs': kept across reloads; 'memory': lost when the window closes (no OPFS, or another tab has it). */
  storage: Storage;
  /** True when another tab holds the workspace: this window shows the data but records nothing. */
  readOnly: boolean;
  /** The data version the workspace was started on (app_session), or null for a new workspace. */
  workspaceDataVersion: string | null;
  sqliteVersion: string;
  /** Tables in kumulus.db (raw_*, tool_*, import_log …), as a check that it loaded. */
  kumulusTables: number;
}

/** The rows the screens need from workspace.db; undone rows are left out by the queries. */
export interface WorkspaceRows {
  session: Record<string, string>;
  actions: number;
  lastActionAt: string | null;
  messages: Record<string, unknown>[];
  handovers: Record<string, unknown>[];
  states: Record<string, unknown>[];
  links: Record<string, unknown>[];
  texts: Record<string, unknown>[];
  log: Record<string, unknown>[];
  /** Approved answers per question type (app_answers). */
  answers: Record<string, unknown>[];
  /** Every action with what it produced, undone ones included (Activity). */
  activity: Record<string, unknown>[];
}

export type Request =
  | { op: 'open'; kumulusUrl: string; dataVersion: string }
  | { op: 'rows' }
  | { op: 'query'; sql: string; params?: (string | number | null)[] }
  | { op: 'setSession'; key: string; value: string }
  | { op: 'act'; actions: NewAction[] }
  | { op: 'undo'; actionId: number; atSim: string; dataVersion: string }
  | { op: 'saveText'; itemId: string; text: string | null }
  | { op: 'download' }
  | { op: 'load'; bytes: Uint8Array }
  | { op: 'reset' };

export type Envelope = { id: number; request: Request };
export type Reply = { id: number; ok: true; result: unknown } | { id: number; ok: false; error: string };
