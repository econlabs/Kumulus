/**
 * The Activity pane (SPEC 14.6, decision I5), `#/activity`: the record of the day, read from workspace.db. The log
 * takes the width on the left; the summary, the handover for a colleague and the actions whose case is gone after
 * new data stand on the right. Both downloads are here too: Lena's work as workspace.db and the log as CSV.
 */
import { Download, FileSpreadsheet } from 'lucide-react';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { useToast } from '../../components/Toast';
import { Button } from '../../components/Button';
import { activityCsv, caseResolver } from '../../domain/activity';
import { describe } from '../../copy/activity';
import { fromMin } from '../../domain/time';
import { saveFile } from '../../util/files';
import { useActivity } from './useActivity';
import { ActivityLog } from './ActivityLog';
import { SummaryPanel } from './SummaryPanel';
import { HandoverPanel } from './HandoverPanel';
import { NotFoundPanel } from './NotFoundPanel';
import styles from './ActivityPage.module.css';

export function ActivityPage() {
  const { data, itemById } = useData();
  const { client, workspace } = useDb();
  const clock = useClock();
  const show = useToast((s) => s.show);
  const activity = useActivity();
  const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));

  const downloadWork = async () => {
    saveFile(await client.download(), 'workspace.db');
    show('Downloaded workspace.db');
  };
  const downloadCsv = () => {
    const csv = activityCsv(workspace.activity, caseResolver(data, itemById), itemById, (e) => describe(e, data.rules.workspace, labels));
    saveFile(new Blob([csv], { type: 'text/csv;charset=utf-8' }), `kumulus-activity-${fromMin(clock.now).replace(':', '')}.csv`);
    show('Downloaded the log as CSV');
  };

  return (
    <div className={styles.page}>
      <header className={styles.head}>
        <div>
          <h1 className={styles.title}>Activity</h1>
          <p className={styles.lead}>
            The record of the morning, newest first. Nothing is deleted: an undo is a row of its own, and the undone action
            stays in the record.
          </p>
        </div>
        <div className={styles.exports}>
          <Button icon={<Download size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void downloadWork()}>
            Download my work
          </Button>
          <Button
            icon={<FileSpreadsheet size={16} strokeWidth={1.75} aria-hidden="true" />}
            onClick={downloadCsv}
            disabled={workspace.activity.length === 0}
          >
            Download the log (CSV)
          </Button>
        </div>
      </header>
      <div className={styles.grid}>
        <ActivityLog activity={activity} labels={labels} />
        <aside className={styles.side} aria-label="Summary and handover">
          <SummaryPanel summary={activity.summary} holds={activity.holds} />
          <HandoverPanel text={activity.handover} />
          {activity.notFound.length > 0 && <NotFoundPanel entries={activity.notFound} labels={labels} />}
        </aside>
      </div>
    </div>
  );
}
