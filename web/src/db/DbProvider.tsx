/**
 * Starts the database worker, opens kumulus.db (read-only) and workspace.db (OPFS), and keeps Lena's work
 * available to every screen (SPEC 5.4, 14.2). Shows what went wrong if the databases can't be opened.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { createWorkspaceClient, type WorkspaceClient } from './client';
import { DbContext, type DbState } from './context';
import type { OpenInfo } from './protocol';
import { toWorkspaceView } from './view';
import { dataUrl } from '../data/load';
import { useData } from '../data/context';
import { LoadScreen } from '../components/LoadScreen';
import type { WorkspaceView } from '../domain/workspace';

type Phase =
  | { status: 'opening' }
  | { status: 'ready'; client: WorkspaceClient; info: OpenInfo; workspace: WorkspaceView; session: Record<string, string> }
  | { status: 'error'; message: string };

export function DbProvider({ children }: { children: ReactNode }) {
  const { data } = useData();
  const [phase, setPhase] = useState<Phase>({ status: 'opening' });
  const dataVersion = data.meta.data_version ?? 'unknown';

  useEffect(() => {
    const client = createWorkspaceClient();
    let cancelled = false;
    (async () => {
      const info = await client.open(dataUrl('kumulus.db'), dataVersion);
      const rows = await client.rows();
      if (!cancelled) setPhase({ status: 'ready', client, info, workspace: toWorkspaceView(rows), session: rows.session });
    })().catch((e: Error) => !cancelled && setPhase({ status: 'error', message: e.message }));
    return () => {
      cancelled = true;
      client.terminate();
    };
  }, [dataVersion]);

  const refresh = useCallback(async () => {
    if (phase.status !== 'ready') return;
    const rows = await phase.client.rows();
    setPhase({ ...phase, workspace: toWorkspaceView(rows), session: rows.session });
  }, [phase]);

  const reopened = useCallback(
    async (info: OpenInfo) => {
      if (phase.status !== 'ready') return;
      const rows = await phase.client.rows();
      setPhase({ ...phase, info, workspace: toWorkspaceView(rows), session: rows.session });
    },
    [phase],
  );

  const value = useMemo<DbState | null>(
    () =>
      phase.status === 'ready'
        ? { client: phase.client, info: phase.info, workspace: phase.workspace, session: phase.session, refresh, reopened }
        : null,
    [phase, refresh, reopened],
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
