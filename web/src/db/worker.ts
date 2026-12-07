/**
 * The database worker: runs SQLite off the main thread, so no query ever blocks the screen (SPEC 14.2).
 * It answers each request of the protocol (protocol.ts) with a result or an error message.
 */
import { WorkspaceEngine } from './engine';
import type { Envelope, Reply, Request } from './protocol';

const engine = new WorkspaceEngine();

/** Run one request on the engine. */
async function handle(request: Request): Promise<unknown> {
  switch (request.op) {
    case 'open':
      return engine.open(request.kumulusUrl, request.dataVersion);
    case 'rows':
      return engine.rows();
    case 'query':
      return engine.query(request.sql, request.params);
    case 'setSession':
      return engine.setSession(request.key, request.value);
    case 'act':
      return engine.act(request.actions);
    case 'undo':
      return engine.undo(request.actionId, request.atSim, request.dataVersion);
    case 'saveText':
      return engine.saveText(request.itemId, request.text);
    case 'download':
      return engine.download();
    case 'load':
      return engine.load(request.bytes);
    case 'reset':
      return engine.reset();
  }
}

self.onmessage = async (event: MessageEvent<Envelope>) => {
  const { id, request } = event.data;
  let reply: Reply;
  try {
    reply = { id, ok: true, result: await handle(request) };
  } catch (e) {
    reply = { id, ok: false, error: e instanceof Error ? e.message : String(e) };
  }
  self.postMessage(reply);
};
