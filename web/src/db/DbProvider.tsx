/**
 * Starts the database worker, opens kumulus.db (read-only) and workspace.db (OPFS), and keeps Lena's work
 * available to every screen (SPEC 5.4, 14.2). Shows what went wrong if the databases can't be opened.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { createWorkspaceClient, type WorkspaceClient } from './client';
import { DbContext, type DbState } from './context';
import type { OpenInfo, WorkspaceRows } from './protocol';
import { toWorkspaceView } from './view';
import { caseResolver } from '../domain/activity';
import { dataUrl } from '../data/load';
import { useData } from '../data/context';
import { LoadScreen } from '../components/LoadScreen';

type Phase =
  | { status: 'opening' }
  | { status: 'ready'; client: WorkspaceClient; info: OpenInfo; rows: WorkspaceRows }
  | { status: 'error'; message: string };

export function DbProvider({ children }: { children: ReactNode }) {
  const { data, itemById } = useData();
  const [phase, setPhase] = useState<Phase>({ status: 'opening' });
  const dataVersion = data.meta.data_version ?? 'unknown';
  // Lena's rows find their case by its claims, also after new data (I18).
  const resolve = useMemo(() => caseResolver(data, itemById), [data, itemById]);

  useEffect(() => {
    const client = createWorkspaceClient();
    let cancelled = false;
    (async () => {
      const info = await client.open(dataUrl('kumulus.db'), dataVersion);
      const rows = await client.rows();
      if (!cancelled) setPhase({ status: 'ready', client, info, rows });
    })().catch((e: Error) => !cancelled && setPhase({ status: 'error', message: e.message }));
    return () => {
      cancelled = true;
      client.terminate();
    };
  }, [dataVersion]);

  const refresh = useCallback(async () => {
    if (phase.status !== 'ready') return;
    const rows = await phase.client.rows();
    setPhase({ ...phase, rows });
  }, [phase]);

  const reopened = useCallback(
    async (info: OpenInfo) => {
      if (phase.status !== 'ready') return;
      const rows = await phase.client.rows();
      setPhase({ ...phase, info, rows });
    },
    [phase],
  );

  // The view of Lena's work is derived from the rows, so it follows the data the rows are attached to.
  const value = useMemo<DbState | null>(
    () =>
      phase.status === 'ready'
        ? {
            client: phase.client,
            info: phase.info,
            workspace: toWorkspaceView(phase.rows, resolve),
            session: phase.rows.session,
            refresh,
            reopened,
          }
        : null,
    [phase, resolve, refresh, reopened],
  );

  if (phase.status === 'opening') return <LoadScreen title="Opening your workspace" />;
  if (phase.status === 'error')
    return (
      <LoadScreen
        title="The databases could not be opened"
        detail={phase.message}
        fix="Reload the page. If it keeps happening, run npm run data in web/ and try another browser."
      />
    );
  return <DbContext.Provider value={value}>{children}</DbContext.Provider>;
}
