/**
 * The main thread's handle on the database worker: one promise per request (protocol.ts).
 */
import type { Envelope, OpenInfo, Reply, Request, WorkspaceRows } from './protocol';
import type { ActionRow, NewAction } from './actions';

export interface WorkspaceClient {
  open(kumulusUrl: string, dataVersion: string): Promise<OpenInfo>;
  rows(): Promise<WorkspaceRows>;
  query<T = Record<string, unknown>>(sql: string, params?: (string | number | null)[]): Promise<T[]>;
  setSession(key: string, value: string): Promise<void>;
  /** Record actions in one transaction. */
  act(actions: NewAction[]): Promise<ActionRow[]>;
  /** Undo an action at the clock's time. */
  undo(actionId: number, atSim: string, dataVersion: string): Promise<ActionRow>;
  /** Autosave Lena's text of a case (null forgets it). */
  saveText(itemId: string, text: string | null): Promise<void>;
  /** workspace.db as a file ("Download my work"). */
  download(): Promise<Blob>;
  /** Replace the workspace with a saved file ("Load my work…"). */
  load(file: File): Promise<OpenInfo>;
  /** An empty workspace ("Start the morning again"). */
  reset(): Promise<OpenInfo>;
  terminate(): void;
}

/** Start the worker and wrap its messages in promises. */
export function createWorkspaceClient(): WorkspaceClient {
  const worker = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module', name: 'kumulus-db' });
  const pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>();
  let nextId = 1;

  worker.onmessage = (event: MessageEvent<Reply>) => {
    const reply = event.data;
    const waiting = pending.get(reply.id);
    if (!waiting) return;
    pending.delete(reply.id);
    if (reply.ok) waiting.resolve(reply.result);
    else waiting.reject(new Error(reply.error));
  };
  worker.onerror = (event) => {
    const error = new Error(event.message || 'The database worker stopped.');
    for (const w of pending.values()) w.reject(error);
    pending.clear();
  };

  /** Send one request and wait for its reply. */
  function call<T>(request: Request, transfer: Transferable[] = []): Promise<T> {
    const id = nextId++;
    return new Promise<T>((resolve, reject) => {
      pending.set(id, { resolve: resolve as (v: unknown) => void, reject });
      worker.postMessage({ id, request } satisfies Envelope, transfer);
    });
  }

  return {
    open: (kumulusUrl, dataVersion) => call({ op: 'open', kumulusUrl, dataVersion }),
    rows: () => call({ op: 'rows' }),
    query: (sql, params) => call({ op: 'query', sql, params }),
    setSession: (key, value) => call({ op: 'setSession', key, value }),
    act: (actions) => call({ op: 'act', actions }),
    undo: (actionId, atSim, dataVersion) => call({ op: 'undo', actionId, atSim, dataVersion }),
    saveText: (itemId, text) => call({ op: 'saveText', itemId, text }),
    download: async () => {
      const bytes = await call<Uint8Array>({ op: 'download' });
      return new Blob([bytes as BlobPart], { type: 'application/vnd.sqlite3' });
    },
    load: async (file) => {
      const bytes = new Uint8Array(await file.arrayBuffer());
      return call({ op: 'load', bytes }, [bytes.buffer]);
    },
    reset: () => call({ op: 'reset' }),
    terminate: () => worker.terminate(),
  };
}
