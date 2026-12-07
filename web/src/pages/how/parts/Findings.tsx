/**
 * Part 1, the morning in numbers (SPEC section 1): what the pipeline found in the export, and what each finding means
 * for the tool. Every number is computed from the pipeline's output (domain/findings.ts).
 */
import { useMemo } from 'react';
import { useData } from '../../../data/context';
import { findings } from '../../../domain/findings';
import { formatDay, formatDueShort, formatTime } from '../../../domain/time';
import { WithTerms } from '../../../components/WithTerms';
import styles from './parts.module.css';

export function Findings() {
  const { data } = useData();
  const f = useMemo(() => findings(data), [data]);
  const L = f.lena.checker_vs_lena;
  const snapshot = Date.parse(`${data.meta.snapshot_at}Z`) / 60_000;
  const rows: [string, string, string][] = [
    [
      'F1',
      `${f.claims} claims are ${f.workItems} damage events: ${f.duplicatesMerged} customers reported the same damage twice (R4).`,
      'One work item per damage event. Duplicates are merged, and the customer gets one reply.',
    ],
    [
      'F2',
      `${f.linkedByTool} claims arrived without a policy. The pipeline links all of them: ${f.linkConfidence.high ?? 0} with high and ${f.linkConfidence.medium ?? 0} with medium confidence. In ${f.platesCorrected} cases the voice agent misheard the plate.`,
      'Checking the policy first (R1) is only possible after linking. Each link shows its evidence; a link found by one identifier only waits for Lena (D-11).',
    ],
    [
      'F3',
      `All ${f.pendingDrafts} pending AI drafts break at least one rule (${f.draftsBlocked} blocked). ${f.stormDraftsConfirmingCover} storm drafts confirm cover before anyone has assessed the damage (R1); ${f.flag('DEDUCTIBLE_IGNORED')} ignore the deductible; ${f.flag('ASKS_FOR_PHOTOS_AGAIN')} ask again for photos the customer already sent; ${f.flag('GLASS_48H')} promise a glass repair within 48 hours, which the handbook doesn't back.`,
      'Lena must not simply send the AI drafts. The tool shows why each one is blocked and offers a checked reply instead.',
    ],
    [
      'F4',
      `${f.stormNotCovered} storm cars have only Haftpflicht, so the hail damage is not covered. The AI drafts of ${f.stormNotCoveredDraftsSayCovered} of them say it is.`,
      'A step of its own (5c, or 2 if the car must not be driven). Telling a customer "not covered" always needs a person.',
    ],
    [
      'F5',
      `${f.hardToday.length} hard deadlines fall on ${formatDay(snapshot)}: ${f.hardToday.map((d) => `${d.title} (${formatTime(d.due)})`).join('; ')}.`,
      'They are pinned to the top with a countdown, and their messages are prepared.',
    ],
    [
      'F6',
      `${f.orphanReplies} customers answered weeks ago${f.orphanFrom !== null && f.orphanTo !== null ? ` (${formatDay(f.orphanFrom)} to ${formatDay(f.orphanTo)})` : ''} by replying to the noreply address. Their claims still say "waiting on customer".`,
      'They have waited longest, so they are in step 3, "Customers waiting too long".',
    ],
    [
      'F7',
      `${f.mustNotDriveStorm} storm cars must not be driven (broken glass or water inside, R5): ${f.safetySimple} with nothing else open, ${f.safetyWithMore} with something else open as well.`,
      'All of them are in step 2, whatever else is open (I13): the do-not-drive message with the Klarsicht offer goes out before people drive to work.',
    ],
    [
      'F8',
      `${f.openQuestions} open questions fall into ${f.questionTypes} types: ${f.topQuestions.map((q) => `${q.count} "${q.label}"`).join(', ')} and so on.`,
      'Lena answers each type once, and the answer fills every reply that needs it.',
    ],
    [
      'F9',
      `All ${f.firstReplies} storm customers need a first reply within one working day (R7). The first is due ${f.firstDue !== null ? formatDueShort(f.firstDue, snapshot) : '–'}, ${f.dueBySnapshotMidnight} are due by midnight, ${f.overnight} overnight, the last ${f.lastDue !== null ? formatDueShort(f.lastDue, snapshot) : '–'}.`,
      'The one number and the day timeline are built around these deadlines.',
    ],
    [
      'F10',
      `Lena's own history is the test: of her ${f.lena.handled_drafts} handled pre-storm drafts, the checks flag ${L.flagged_and_changed} of the ${L.flagged_and_changed + L.not_flagged_but_changed} she edited or discarded, and leave ${L.not_flagged_and_unchanged} of the ${L.not_flagged_and_unchanged + L.flagged_but_sent_unchanged} she sent unchanged clean.`,
      'Evidence that the checks match her judgement, and the basis of the autonomy policy: what she sent unchanged is what the AI may send alone.',
    ],
    [
      'F11',
      f.biggestPlace
        ? `${f.biggestPlace.count} storm cars stood at one place: ${f.biggestPlace.place}. ${f.biggestPlace.mustNotDrive} of them must not be driven, so they can't come to an assessment point.`
        : 'No place with several storm cars.',
      'One Dekra visit there could assess all of them instead of one appointment each. A decision for the team lead, made once: the Overview names the place and links to its cases; the list has a district filter, not a tab (I26).',
    ],
  ];
  return (
    <>
      <p className={styles.text}>
        A hailstorm hit Munich on {formatDay(snapshot - 1440)} evening. At {formatTime(snapshot)} the next morning the export
        holds {f.claims} claims: {f.storm} damage events from the storm and {f.older} older work items. What the pipeline found,
        and what each finding means for the tool:
      </p>
      <ol className={styles.findings}>
        {rows.map(([id, finding, consequence]) => (
          <li key={id} className={styles.finding}>
            <span className={styles.fid}>{id}</span>
            <p>
              <WithTerms text={finding} />
            </p>
            <p className={styles.consequence}>
              <WithTerms text={consequence} />
            </p>
          </li>
        ))}
      </ol>
    </>
  );
}
