/** The Activity pane (SPEC 14.6): the record of the day from workspace.db. Built in M5. */
import { Planned } from '../../components/Planned';

export function ActivityPage() {
  return (
    <Planned title="Activity" milestone="M5">
      What has been done, by whom and when: every action of the morning with its simulated and real time, undo, the
      handover for a colleague, and the export of Lena's work.
    </Planned>
  );
}
