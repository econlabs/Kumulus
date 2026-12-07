/** Recording Lena's work (SPEC 14.1): one transaction per action, undo without deleting, derived state recomputed. */
import { describe, expect, it } from 'vitest';
import { saveText, undoAction, writeActions } from '../src/db/writes';
import type { NewAction } from '../src/db/actions';
import { toWorkspaceView } from '../src/db/view';
import { newWorkspace, readRows } from './support/workspaceDb';

const base = (itemId: string, atSim: string) => ({ itemId, claimIds: [itemId], atSim, dataVersion: 'test' });
const reply = (itemId: string, atSim: string): NewAction => ({
  ...base(itemId, atSim),
  type: 'send_reply',
  message: {
    channel: 'app', toParty: 'customer', recipient: 'Kumulus app', subject: null, body: 'Hello', provenance: 'template',
    check: { verdict: 'ok', flags: [], open_slots: 0 },
  },
});

describe('writing actions', () => {
  it('records a reply with its message, a hold with its state, a link decision', async () => {
    const { db } = await newWorkspace();
    writeActions(db, [
      reply('KS-1', '2026-07-14T09:30'),
      { ...base('KS-2', '2026-07-14T09:31'), type: 'hold', until: '2026-07-15T08:00', reason: 'Customer abroad' },
      { ...base('KS-3', '2026-07-14T09:32'), claimId: 'KS-3', type: 'confirm_link', policyId: 'POL-1' },
    ], '2026-12-07T10:00:00Z');
    const ws = toWorkspaceView(readRows(db));
    expect(ws.messages.map((m) => [m.id, m.itemId, m.toParty, m.blockFlags.length])).toEqual([['APP-MSG-0001', 'KS-1', 'customer', 0]]);
    expect(ws.states.get('KS-2')).toMatchObject({ state: 'on_hold', reason: 'Customer abroad' });
    expect(ws.links.get('KS-3')).toBe('confirmed');
    expect([ws.actions, ws.log.map((a) => a.type)]).toEqual([3, ['send_reply', 'hold', 'confirm_link']]);
  });

  it('writes a batch in one transaction with a shared batch id', async () => {
    const { db } = await newWorkspace();
    const rows = writeActions(db, ['KS-1', 'KS-2', 'KS-3'].map((id) => ({ ...reply(id, '2026-07-14T09:30'), batchId: 'B1' })), 'now');
    expect(rows.map((r) => r.batchId)).toEqual(['B1', 'B1', 'B1']);
    expect(toWorkspaceView(readRows(db)).messages.map((m) => m.id)).toEqual(['APP-MSG-0001', 'APP-MSG-0002', 'APP-MSG-0003']);
  });

  it('rolls the whole batch back when one action fails', async () => {
    const { db } = await newWorkspace();
    const bad = { ...base('KS-9', '2026-07-14T09:30'), type: 'hold', until: null, reason: null } as unknown as NewAction;
    expect(() => writeActions(db, [reply('KS-1', '2026-07-14T09:30'), bad], 'now')).toThrow();
    expect(readRows(db).actions).toBe(0);
  });
});

describe('undo', () => {
  it('marks a reply undone and keeps it in the log', async () => {
    const { db } = await newWorkspace();
    const [sent] = writeActions(db, [reply('KS-1', '2026-07-14T09:30')], 'now');
    undoAction(db, sent!.id, '2026-07-14T09:31', 'now', 'test');
    const ws = toWorkspaceView(readRows(db));
    expect([ws.messages.length, ws.actions]).toEqual([0, 0]);
    expect(Number(db.selectValue('SELECT count(*) FROM app_actions'))).toBe(2);
    expect(() => undoAction(db, sent!.id, '2026-07-14T09:32', 'now', 'test')).toThrow(/already undone/);
  });

  it('restores the state before the undone action', async () => {
    const { db } = await newWorkspace();
    writeActions(db, [{ ...base('KS-1', '2026-07-14T09:30'), type: 'close', reason: 'Withdrawn' }], 'now');
    const [reopen] = writeActions(db, [{ ...base('KS-1', '2026-07-14T09:40'), type: 'reopen' }], 'now');
    expect(toWorkspaceView(readRows(db)).states.get('KS-1')?.state).toBe('open');
    undoAction(db, reopen!.id, '2026-07-14T09:41', 'now', 'test');
    expect(toWorkspaceView(readRows(db)).states.get('KS-1')).toMatchObject({ state: 'closed', reason: 'Withdrawn' });
  });

  it('forgets a link decision whose only action is undone', async () => {
    const { db } = await newWorkspace();
    const [d] = writeActions(db, [{ ...base('KS-3', '2026-07-14T09:32'), claimId: 'KS-3', type: 'reject_link', policyId: 'POL-1' }], 'now');
    undoAction(db, d!.id, '2026-07-14T09:33', 'now', 'test');
    expect(toWorkspaceView(readRows(db)).links.size).toBe(0);
  });
});

describe('texts', () => {
  it('keeps and forgets the text Lena is editing', async () => {
    const { db } = await newWorkspace();
    saveText(db, 'KS-1', 'Draft', 'now');
    expect(toWorkspaceView(readRows(db)).texts.get('KS-1')).toBe('Draft');
    saveText(db, 'KS-1', null, 'now');
    expect(toWorkspaceView(readRows(db)).texts.size).toBe(0);
  });
});
