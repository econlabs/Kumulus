/**
 * Raw data (SPEC 16.5, G4), `#/how/data/:tab`: the export as it was imported into kumulus.db, read from its `raw_*`
 * tables in the browser, so the view shows exactly what the pipeline worked from. One tab per sheet (and the README),
 * plus the deadlines the tool found. Search, a filter per column, ids that link across, and badges where the tool
 * added something (a policy it linked, a message it attached to its claim).
 *
 * The rows are many (up to 868), so only the visible ones are drawn.
 */
import { useEffect, useMemo, useState, type UIEvent } from 'react';
import { Link, useSearchParams } from 'react-router';
import { useData } from '../../../data/context';
import { useDb } from '../../../db/context';
import styles from './pages.module.css';
import raw from './RawDataPage.module.css';

/** The tabs: the export's README and sheets, and the tool's deadlines. Table names are fixed here, never typed in. */
const TABS = [
  { id: 'readme', table: 'raw_readme', title: 'README' },
  { id: 'claims', table: 'raw_claims', title: 'Claims' },
  { id: 'policies', table: 'raw_policies', title: 'Policies' },
  { id: 'messages', table: 'raw_messages', title: 'Messages' },
  { id: 'attachments', table: 'raw_attachments', title: 'Attachments' },
  { id: 'ai_drafts', table: 'raw_ai_drafts', title: 'AI drafts' },
  { id: 'voice_calls', table: 'raw_voice_calls', title: 'Voice calls' },
  { id: 'voice_transcripts', table: 'raw_voice_transcripts', title: 'Transcripts' },
  { id: 'deadlines', table: 'tool_deadlines', title: 'Deadlines (tool)' },
] as const;

type Row = Record<string, unknown>;

/** Rows read so far, per table (the database doesn't change while the app runs). */
const cache = new Map<string, Row[]>();

const ROW_H = 32;
const VIEW_H = 560;

/** A column's width from what it holds: long texts wide, times and ids medium, the rest narrow. */
function widthOf(col: string): number {
  if (/(text|body|summary|notes|detail|quote|subject|title|why)$/.test(col)) return 360;
  if (/(_at|date|time)$/.test(col)) return 150;
  if (/(_id|^id|email|address|location|file_name|vehicle|name|from)$/.test(col)) return 170;
  if (col === '_row' || col === 'line') return 64;
  return 120;
}

/** Where an id links to: a claim or work item opens its case, other ids search their own tab. */
function linkFor(col: string, value: string, caseOfClaim: (id: string) => string | null): string | null {
  if (!value) return null;
  if (col === 'claim_id') {
    const c = caseOfClaim(value);
    return c ? `/claims/${c}` : null;
  }
  if (col === 'work_item_id') return `/claims/${value}`;
  if (col === 'policy_id' || col === 'captured_policy_id') return `/how/data/policies?q=${encodeURIComponent(value)}`;
  if (col === 'message_id' || col === 'in_reply_to') return `/how/data/messages?q=${encodeURIComponent(value)}`;
  if (col === 'call_id') return `/how/data/voice_calls?q=${encodeURIComponent(value)}`;
  if (col === 'draft_id' || col === 'pending_draft_id') return `/how/data/ai_drafts?q=${encodeURIComponent(value)}`;
  return null;
}

export function RawDataPage({ tab }: { tab: string | null }) {
  const { data } = useData();
  const current = TABS.find((t) => t.id === tab) ?? TABS[1];
  const imp = data.meta.imports?.at(-1);
  return (
    <article className={styles.page}>
      <h1 className={styles.title}>Raw data</h1>
      <p className={styles.lead}>
        The export as imported into kumulus.db, read in your browser from its <code>raw_*</code> tables: nothing here is
        computed or changed. {imp && `File ${imp.file}, SHA-256 ${imp.sha256.slice(0, 12)}…, imported ${imp.imported_at}, ${imp.issues.length ? `${imp.issues.length} issues` : 'no issues'}.`}
      </p>
      <nav className={raw.tabs} aria-label="Sheets">
        {TABS.map((t) => (
          <Link key={t.id} to={`/how/data/${t.id}`} aria-current={t.id === current.id ? 'page' : undefined} className={raw.tab}>
            {t.title}
            <span className={raw.count}>{t.table.startsWith('raw_') && t.id !== 'readme' ? (imp?.rows[t.id]?.inserted ?? '') : ''}</span>
          </Link>
        ))}
      </nav>
      {/* Keyed by the table, so a new tab starts at the top with no filters and nothing selected. */}
      <RawTable key={current.table} tab={current} />
    </article>
  );
}

/** One table: search, a filter per column, the visible rows, the selected row in full. */
function RawTable({ tab: current }: { tab: (typeof TABS)[number] }) {
  const { data } = useData();
  const { client } = useDb();
  const [params, setParams] = useSearchParams();
  const [rows, setRows] = useState<Row[] | null>(() => cache.get(current.table) ?? null);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<number | null>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const q = params.get('q') ?? '';

  // Read the table once; the database doesn't change while the app runs.
  useEffect(() => {
    if (cache.has(current.table)) return;
    let cancelled = false;
    client
      .query(`SELECT * FROM k.${current.table}`)
      .then((r) => {
        cache.set(current.table, r);
        if (!cancelled) setRows(r);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [client, current.table]);

  const columns = useMemo(() => (rows?.[0] ? Object.keys(rows[0]).filter((c) => c !== '_import') : []), [rows]);
  const shown = useMemo(() => {
    if (!rows) return [];
    const needle = q.trim().toLowerCase();
    const active = Object.entries(filters).filter(([, v]) => v.trim());
    return rows.filter((r) => {
      if (needle && !columns.some((c) => String(r[c] ?? '').toLowerCase().includes(needle))) return false;
      return active.every(([c, v]) => String(r[c] ?? '').toLowerCase().includes(v.trim().toLowerCase()));
    });
  }, [rows, columns, q, filters]);

  // Badges where the tool added something the sheet doesn't have.
  const linkedMessages = useMemo(() => new Set(data.orphan_messages.map((o) => o.message_id)), [data]);
  const badgeOf = (r: Row): string | null => {
    if (current.id === 'claims' && !r.policy_id && data.claims[String(r.claim_id)]?.policy_match.method === 'matched') return 'Policy linked by the tool';
    if (current.id === 'messages' && linkedMessages.has(String(r.message_id))) return 'Linked by the tool';
    return null;
  };
  const caseOfClaim = (id: string) => data.claims[id]?.work_item_id ?? null;

  const template = columns.map((c) => `${widthOf(c)}px`).join(' ');
  const first = Math.max(0, Math.floor(scrollTop / ROW_H) - 10);
  const last = Math.min(shown.length, Math.ceil((scrollTop + VIEW_H) / ROW_H) + 10);
  const setQ = (value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set('q', value);
    else next.delete('q');
    setParams(next, { replace: true });
  };
  const sel = selected !== null ? shown[selected] : undefined;

  return (
    <>
      <div className={styles.bar}>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search every column" aria-label={`Search ${current.title}`} />
        <span className={styles.small}>
          {rows ? `${shown.length} of ${rows.length} rows` : error ? '' : 'Reading the table …'}
          {current.id === 'deadlines' && ' · every deadline the pipeline found, with its source and the quote it rests on'}
        </span>
      </div>
      {error && <p role="alert">The table could not be read: {error}</p>}
      {rows && (
        <div
          className={raw.scroller}
          style={{ height: Math.min(VIEW_H, (shown.length + 2) * ROW_H + 8) }}
          onScroll={(e: UIEvent<HTMLDivElement>) => setScrollTop(e.currentTarget.scrollTop)}
          role="table"
          aria-label={`${current.title}, ${shown.length} rows`}
          aria-rowcount={shown.length + 1}
        >
          <div className={raw.head} style={{ gridTemplateColumns: template }} role="row">
            {columns.map((c) => (
              <div key={c} role="columnheader" className={raw.th}>
                {c === '_row' ? 'Row' : c}
              </div>
            ))}
          </div>
          <div className={raw.filters} style={{ gridTemplateColumns: template }} role="row">
            {columns.map((c) => (
              <div key={c} role="cell" className={raw.filterCell}>
                <input
                  value={filters[c] ?? ''}
                  onChange={(e) => setFilters({ ...filters, [c]: e.target.value })}
                  aria-label={`Filter ${c}`}
                  placeholder="Filter"
                />
              </div>
            ))}
          </div>
          <div style={{ position: 'relative', height: shown.length * ROW_H }}>
            {shown.slice(first, last).map((r, i) => {
              const index = first + i;
              const badge = badgeOf(r);
              return (
                <div
                  key={`${String(r._row ?? r.line ?? r.id ?? '')}-${index}`}
                  role="row"
                  aria-rowindex={index + 2}
                  aria-selected={selected === index}
                  className={raw.row}
                  style={{ top: index * ROW_H, gridTemplateColumns: template }}
                  onClick={() => setSelected(index)}
                >
                  {columns.map((c, ci) => {
                    const value = r[c] === null || r[c] === undefined ? '' : String(r[c]);
                    const to = linkFor(c, value, caseOfClaim);
                    return (
                      <div key={c} role="cell" className={raw.td} title={value}>
                        {to ? <Link to={to}>{value}</Link> : value}
                        {ci === 0 && badge && <span className={`${styles.chip} ${raw.badge}`}>{badge}</span>}
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </div>
      )}
      {sel && (
        <section className={raw.detail} aria-label="The selected row">
          <h2>Row {String(sel._row ?? sel.line ?? (selected ?? 0) + 1)}</h2>
          <dl>
            {columns.map((c) => (
              <div key={c}>
                <dt>{c}</dt>
                <dd>{sel[c] === null || sel[c] === undefined ? '–' : String(sel[c])}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </>
  );
}
