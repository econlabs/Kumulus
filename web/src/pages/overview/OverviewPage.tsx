/**
 * The Overview pane: what lies ahead today and how far Lena is. No single claims, only the summary; every
 * element leads to the work it counts. Everything fits on one screen at 1440 × 900, and the clock moves
 * every number on it.
 */
import { useMemo } from 'react';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useOverview } from '../../state/useOverview';
import { useClock } from '../../state/useClock';
import { HeroLine } from './HeroLine';
import { KpiStrip } from './KpiStrip';
import { DayTimeline } from './DayTimeline';
import { DontMiss } from './DontMiss';
import { WorkPlan } from './WorkPlan';
import { FrequentQuestions } from './FrequentQuestions';
import { AiDrafts, Coverage } from './CoverageAndDrafts';
import styles from './OverviewPage.module.css';

export function OverviewPage() {
  const { data } = useData();
  const o = useOverview();
  const { now } = useClock();
  // The question types Lena answered once (workspace.db).
  const { workspace } = useDb();
  const answered = useMemo(() => new Set(workspace.answers.keys()), [workspace.answers]);
  return (
    <div className={styles.grid}>
      <h1 className="visually-hidden">Overview</h1>
      <div className={`${styles.cell} ${styles.hero}`}>
        <HeroLine hero={o.hero} now={now} />
      </div>
      <div className={`${styles.cell} ${styles.kpi}`}>
        <KpiStrip o={o} now={now} />
      </div>
      <div className={`${styles.cell} ${styles.time}`}>
        <DayTimeline o={o} now={now} />
      </div>
      <div className={`${styles.cell} ${styles.miss}`}>
        <DontMiss o={o} />
      </div>
      <div className={`${styles.cell} ${styles.plan}`}>
        <WorkPlan o={o} />
      </div>
      <div className={`${styles.cell} ${styles.questions}`}>
        <FrequentQuestions clusters={data.summary.question_clusters} answered={answered} />
      </div>
      <div className={styles.side}>
        <Coverage o={o} data={data} />
        <AiDrafts data={data} />
      </div>
    </div>
  );
}
