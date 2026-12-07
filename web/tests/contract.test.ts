/**
 * The workspace contract end to end (P18): a workspace.db written by the app's own write functions is read back by
 * the pipeline (`python -m kumulus_prep --workspace`). Runs where Python and the pipeline's requirements are
 * installed (locally, the pipeline job); skipped elsewhere.
 */
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { writeActions } from '../src/db/writes';
import { loadData } from './support/data';
import { newWorkspace } from './support/workspaceDb';

const prep = fileURLToPath(new URL('../../prep', import.meta.url));
const python = ['python3', 'python'].find((p) => {
  try {
    execFileSync(p, ['-c', 'import openpyxl, yaml'], { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
});

describe.skipIf(!python)('workspace.db written by the app, read by the pipeline', () => {
  it('counts a batch reply and a hold the way the app recorded them, and ignores an approved answer', async () => {
    const data = loadData();
    const [replied, held] = data.work_items.filter((it) => it.lane === 'batch');
    const { db, sqlite3 } = await newWorkspace(data.meta.data_version);
    const base = (it: typeof replied, atSim: string) => ({ itemId: it!.id, claimIds: it!.claim_ids, atSim, dataVersion: 'test' });
    writeActions(db, [
      {
        ...base(replied, '2026-07-14T09:30'), type: 'send_reply',
        message: {
          channel: 'app', toParty: 'customer', recipient: 'Kumulus app', subject: null, body: 'Hello', provenance: 'template',
          check: { verdict: 'ok', flags: [], open_slots: 0 },
        },
      },
      { ...base(held, '2026-07-14T09:31'), type: 'hold', until: '2026-07-15T08:00', reason: 'Customer abroad' },
      // An answer approved once belongs to no case: the pipeline must neither count it nor report it as not found.
      { type: 'approve_answer', itemId: null, claimIds: [], intent: 'premium', text: 'No.', atSim: '2026-07-14T09:32', dataVersion: 'test' },
    ], '2026-12-07T10:00:00Z');
    const dir = mkdtempSync(join(tmpdir(), 'kumulus-contract-'));
    const file = join(dir, 'workspace.db');
    writeFileSync(file, sqlite3.capi.sqlite3_js_db_export(db.pointer as number));
    execFileSync(python!, ['-m', 'kumulus_prep', '--input', '../data/Kumulus - Claims Export 14 July 2026.xlsx',
      '--workspace', file, '--snapshot', '2026-07-14 10:00', '--out', join(dir, 'out')], { cwd: prep, stdio: 'ignore' });
    const out = JSON.parse(readFileSync(join(dir, 'out', 'kumulus_data.json'), 'utf8')) as typeof data;
    const byId = new Map(out.work_items.map((it) => [it.id, it]));
    expect(out.meta.workspace).toMatchObject({ replies_counted: 1, on_hold: 1, later: [], not_found: [], not_applied: [] });
    expect(byId.get(replied!.id)?.lane).toBe('no_action');
    expect(byId.get(held!.id)?.on_hold?.lane_after).toBe('batch');
  }, 120_000);
});
