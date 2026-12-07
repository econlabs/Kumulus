/**
 * Part 4, what the tool does (SPEC 5.1): the pipeline's steps in their order, each with what it produced in this run.
 * The steps are a sequence, so they are numbered.
 */
import { useData } from '../../../data/context';
import styles from './parts.module.css';

export function Pipeline() {
  const { data } = useData();
  const s = data.summary;
  const imp = data.meta.imports?.at(-1);
  const rows = imp ? Object.values(imp.rows).reduce((n, r) => n + r.inserted, 0) : null;
  const deadlines = data.work_items.reduce((n, it) => n + it.deadlines.length, 0);
  const hard = data.work_items.reduce((n, it) => n + it.deadlines.filter((d) => d.hard).length, 0);
  const lanes = Object.values(s.lanes).reduce((n, l) => n + l.work_items, 0);
  const steps: [string, string][] = [
    ['Import', `The export goes into kumulus.db unchanged, sheet by sheet${rows !== null ? ` (${rows} rows)` : ''}, with a SHA-256 of the file.`],
    [
      'Link',
      `Every claim to its policy (${s.queue.policies_linked_by_tool} linked by the tool), the noreply replies to their claims (${s.queue.orphan_messages_linked}), the calls to their claims, and second reports of the same damage merged into the older claim (${s.queue.duplicate_claims_merged}).`,
    ],
    [
      'Read',
      `What each customer said: glass, water, injury, questions, needs, frustration. Rules (phrase lists) and the AI reading of ${s.reading?.texts ?? 0} texts, each checked by Python, then combined.`,
    ],
    ['Deadlines', `${deadlines} deadlines with their source: R7 replies, hard deadlines (${hard}: repair approval, Personenschaden handover, rental day 14, lawyer letters), and deadlines in the texts.`],
    [
      'Check',
      `Every handbook rule against every claim, and every outgoing text against the facts: ${s.pending_drafts.total} pending AI drafts and ${s.suggested_customer_replies.total} prepared replies.`,
    ],
    ['Plan', `Each of the ${lanes} work items gets its step of the work plan and its reasons, in plain words.`],
    [
      'Prepare',
      `A checked reply for every case that needs one (${s.suggested_customer_replies.auto_send_eligible} pass every check), internal handovers for the hard deadlines, and ${s.claude_answers.used} texts Claude wrote in advance that pass the same checks.`,
    ],
    ['Write', 'kumulus_data.json for the app, the tool_* tables in kumulus.db, and report.md with every count.'],
  ];
  return (
    <>
      <p className={styles.text}>
        A Python pipeline does all of the thinking before the app opens; the app shows its results and records Lena's work.
        No language model runs in the app or at build time: the AI's reading and Claude's texts are files, checked like
        everything else.
      </p>
      <ol className={styles.list}>
        {steps.map(([title, text]) => (
          <li key={title}>
            <strong>{title}.</strong> {text}
          </li>
        ))}
      </ol>
    </>
  );
}
