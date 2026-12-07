/**
 * The SQLite engine inside the database worker (SPEC 14.2): workspace.db read-write, kumulus.db read-only.
 *
 * - workspace.db lives in the browser's private file system through the `opfs-sahpool` VFS: it survives reloads and
 *   needs no COOP/COEP headers. Without OPFS, or while another tab holds it (Web Locks), it runs in memory.
 * - kumulus.db is fetched and attached as schema `k`, deserialized read-only: the app can read it, never write it.
 * - The schema is created from prep/kumulus_prep/workspace/schema.sql, the file the pipeline reads back (P18).
 */
import sqlite3InitModule from '@sqlite.org/sqlite-wasm';
import type { OpenInfo, Storage, WorkspaceRows } from './protocol';
import { WORKSPACE_SCHEMA_SQL, WORKSPACE_SCHEMA_VERSION } from './schema';
import {
  SQL_ACTION_COUNT,
  SQL_ACTIVITY,
  SQL_ANSWERS,
  SQL_HANDOVERS,
  SQL_LAST_ACTION,
  SQL_LINKS,
  SQL_LOG,
  SQL_MESSAGES,
  SQL_STATES,
  SQL_TEXTS,
  SQL_VIEW_MESSAGES_ALL,
} from './queries';
import type { ActionRow, NewAction } from './actions';
import { saveText, undoAction, writeActions, type Connection } from './writes';

type Sqlite3 = Awaited<ReturnType<typeof sqlite3InitModule>>;
type Pool = Awaited<ReturnType<Sqlite3['installOpfsSAHPoolVfs']>>;
type Db = InstanceType<Sqlite3['oo1']['DB']>;

/** The workspace file inside the pool, and the name of the lock that keeps it to one tab. */
const WORKSPACE_FILE = '/workspace.db';
const LOCK_NAME = 'kumulus-workspace';

/** Ask for the single-tab lock; resolves true if this tab got it (and keeps it until the worker ends). */
function acquireLock(): Promise<boolean> {
  if (!('locks' in navigator)) return Promise.resolve(true);
  return new Promise((resolve) => {
    void navigator.locks.request(LOCK_NAME, { ifAvailable: true }, (lock) => {
      if (!lock) {
        resolve(false);
        return undefined;
      }
      resolve(true);
      return new Promise<void>(() => {}); // held for the lifetime of the worker
    });
  });
}

export class WorkspaceEngine {
  private sqlite3!: Sqlite3;
  private pool: Pool | null = null;
  private db!: Db;
  private kumulusBytes: Uint8Array | null = null;
  private dataVersion = '';
  private storage: Storage = 'memory';
  private readOnly = false;

  /** Open both databases; returns what was found. */
  async open(kumulusUrl: string, dataVersion: string): Promise<OpenInfo> {
    this.sqlite3 = await sqlite3InitModule();
    this.dataVersion = dataVersion;
    this.readOnly = !(await acquireLock());
    if (!this.readOnly) this.pool = await this.installPool();
    this.storage = this.pool ? 'opfs' : 'memory';
    const response = await fetch(kumulusUrl);
    if (!response.ok) throw new Error(`kumulus.db was not found (HTTP ${response.status}). Run npm run data in web/.`);
    this.kumulusBytes = new Uint8Array(await response.arrayBuffer());
    return this.info(this.openWorkspace());
  }

  /** The OPFS pool, or null where the browser offers none (some private windows). */
  private async installPool(): Promise<Pool | null> {
    try {
      return await this.sqlite3.installOpfsSAHPoolVfs({ name: 'kumulus-sahpool', directory: '/kumulus' });
    } catch {
      return null;
    }
  }

  /** Open (or create) workspace.db and prepare it. Returns the data version the workspace was started on. */
  private openWorkspace(): string | null {
    this.db = this.pool ? new this.pool.OpfsSAHPoolDb(WORKSPACE_FILE) : new this.sqlite3.oo1.DB(':memory:', 'c');
    return this.prepare();
  }

  /**
   * Create the tables where missing, record the session (an existing workspace keeps its values), attach
   * kumulus.db. Returns the data version the workspace was started on, or null for a new one.
   */
  private prepare(): string | null {
    this.db.exec('PRAGMA foreign_keys = ON');
    this.db.exec(WORKSPACE_SCHEMA_SQL);
    const existing = this.db.selectValue(`SELECT value FROM app_session WHERE key = 'data_version'`) as string | undefined;
    this.db.exec({
      sql: `INSERT OR IGNORE INTO app_session (key, value) VALUES ('schema', ?), ('data_version', ?), ('created_at', ?)`,
      bind: [WORKSPACE_SCHEMA_VERSION, this.dataVersion, new Date().toISOString()],
    });
    this.attachKumulus();
    return existing ?? null;
  }

  /** Attach kumulus.db as schema `k` from the fetched bytes, read-only (the app never writes it, I3). */
  private attachKumulus(): void {
    const bytes = this.kumulusBytes;
    if (!bytes) throw new Error('kumulus.db is not loaded');
    const { capi, wasm } = this.sqlite3;
    this.db.exec(`ATTACH DATABASE ':memory:' AS k`);
    const pointer = wasm.allocFromTypedArray(bytes);
    const flags = capi.SQLITE_DESERIALIZE_FREEONCLOSE | capi.SQLITE_DESERIALIZE_READONLY;
    this.db.checkRc(capi.sqlite3_deserialize(this.db.pointer!, 'k', pointer, bytes.byteLength, bytes.byteLength, flags));
    this.db.exec(SQL_VIEW_MESSAGES_ALL);
  }

  /** Everything the screens need from workspace.db. */
  rows(): WorkspaceRows {
    const session = Object.fromEntries(
      this.db.selectObjects('SELECT key, value FROM app_session').map((r) => [String(r.key), String(r.value)]),
    );
    return {
      session,
      actions: Number(this.db.selectValue(SQL_ACTION_COUNT)),
      lastActionAt: (this.db.selectValue(SQL_LAST_ACTION) as string | null | undefined) ?? null,
      messages: this.db.selectObjects(SQL_MESSAGES),
      handovers: this.db.selectObjects(SQL_HANDOVERS),
      states: this.db.selectObjects(SQL_STATES),
      links: this.db.selectObjects(SQL_LINKS),
      texts: this.db.selectObjects(SQL_TEXTS),
      log: this.db.selectObjects(SQL_LOG),
      answers: this.db.selectObjects(SQL_ANSWERS),
      activity: this.db.selectObjects(SQL_ACTIVITY),
    };
  }

  /** Record actions in one transaction (SPEC 14.1). */
  act(actions: NewAction[]): ActionRow[] {
    this.assertWritable();
    return writeActions(this.connection, actions, new Date().toISOString());
  }

  /** Undo an action (a new 'undo' action; nothing is deleted from the log). */
  undo(actionId: number, atSim: string, dataVersion: string): ActionRow {
    this.assertWritable();
    return undoAction(this.connection, actionId, atSim, new Date().toISOString(), dataVersion);
  }

  /** Autosave Lena's text of a case (null forgets it). */
  saveText(itemId: string, text: string | null): void {
    this.assertWritable();
    saveText(this.connection, itemId, text, new Date().toISOString());
  }

  /** The open workspace as the write functions see it. */
  private get connection(): Connection {
    return this.db as unknown as Connection;
  }

  /** A read-only query (the raw data view, How it works). Writes go through dedicated operations only. */
  query(sql: string, params: (string | number | null)[] = []): Record<string, unknown>[] {
    if (!/^\s*(SELECT|WITH|PRAGMA\s+table_info)/i.test(sql)) throw new Error('Only SELECT queries are allowed here.');
    return this.db.selectObjects(sql, params);
  }

  /** Set a session value (for example the clock's offset). */
  setSession(key: string, value: string): void {
    this.assertWritable();
    this.db.exec({ sql: 'INSERT OR REPLACE INTO app_session (key, value) VALUES (?, ?)', bind: [key, value] });
  }

  /** The workspace as a file ("Download my work"): a complete SQLite database. */
  download(): Uint8Array {
    return this.sqlite3.capi.sqlite3_js_db_export(this.db.pointer!, 'main');
  }

  /** Replace the workspace with a downloaded one ("Load my work"), after checking it is one. */
  async load(bytes: Uint8Array): Promise<OpenInfo> {
    this.assertWritable();
    this.checkWorkspaceFile(bytes);
    this.db.close();
    if (this.pool) {
      await this.pool.importDb(WORKSPACE_FILE, bytes);
      this.db = new this.pool.OpfsSAHPoolDb(WORKSPACE_FILE);
    } else {
      this.db = this.deserialized(bytes, this.sqlite3.capi.SQLITE_DESERIALIZE_RESIZEABLE);
    }
    return this.info(this.prepare());
  }

  /** Start the morning again: an empty workspace (the screen offers the download first). */
  async reset(): Promise<OpenInfo> {
    this.assertWritable();
    this.db.close();
    if (this.pool) this.pool.unlink(WORKSPACE_FILE);
    return this.info(this.openWorkspace());
  }

  /** What the screens need to know about the open databases. */
  private info(workspaceDataVersion: string | null): OpenInfo {
    return {
      storage: this.storage,
      readOnly: this.readOnly,
      workspaceDataVersion,
      sqliteVersion: this.sqlite3.version.libVersion,
      kumulusTables: Number(this.db.selectValue(`SELECT count(*) FROM k.sqlite_master WHERE type = 'table'`)),
    };
  }

  /** An in-memory database from bytes. */
  private deserialized(bytes: Uint8Array, extraFlags: number): Db {
    const { capi, wasm } = this.sqlite3;
    const db = new this.sqlite3.oo1.DB(':memory:', 'c');
    const pointer = wasm.allocFromTypedArray(bytes);
    db.checkRc(
      capi.sqlite3_deserialize(db.pointer!, 'main', pointer, bytes.byteLength, bytes.byteLength,
        capi.SQLITE_DESERIALIZE_FREEONCLOSE | extraFlags),
    );
    return db;
  }

  /** Throws unless the bytes are a workspace.db of the schema this app writes. */
  private checkWorkspaceFile(bytes: Uint8Array): void {
    let db: Db | null = null;
    try {
      db = this.deserialized(bytes, this.sqlite3.capi.SQLITE_DESERIALIZE_READONLY);
      const schema = db.selectValue(`SELECT value FROM app_session WHERE key = 'schema'`);
      if (schema !== WORKSPACE_SCHEMA_VERSION) throw new Error(`workspace schema ${String(schema)}`);
    } catch (e) {
      throw new Error(`This file is not a Kumulus workspace (${(e as Error).message}). Choose a workspace.db saved with "Download my work".`, {
        cause: e,
      });
    } finally {
      db?.close();
    }
  }

  /** In a read-only window nothing may be written. */
  private assertWritable(): void {
    if (this.readOnly) throw new Error('The workspace is open in another tab. Close it to work here.');
  }
}
