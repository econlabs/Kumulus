/**
 * The React context of the workspace database: the worker client, what opening found, Lena's work as a view,
 * and a refresh after every write.
 */
import { createContext, useContext } from 'react';
import type { WorkspaceClient } from './client';
import type { OpenInfo } from './protocol';
import type { WorkspaceView } from '../domain/workspace';

export interface DbState {
  client: WorkspaceClient;
  info: OpenInfo;
  workspace: WorkspaceView;
  /** app_session as key -> value (schema, data_version, created_at, clock_offset_min …). */
  session: Record<string, string>;
  /** Re-read workspace.db (after an action, a load or a reset). */
  refresh(): Promise<void>;
  /** Replace the open info (after a load or reset). */
  reopened(info: OpenInfo): Promise<void>;
}

export const DbContext = createContext<DbState | null>(null);

/** The workspace database; only inside <DbProvider>. */
export function useDb(): DbState {
  const value = useContext(DbContext);
  if (!value) throw new Error('useDb() is used outside <DbProvider>');
  return value;
}
