/** The Claims pane (SPEC 10-12): the list on the left, the case on the right. Built in M4. */
import { Planned } from '../../components/Planned';

export function ClaimsPage() {
  return (
    <Planned title="Claims" milestone="M4">
      Which case now, and what to do with it: the work items grouped by step, due time, question, channel, coverage or
      location; the case with its reply, live checks, actions and history; batch approval and answer once.
    </Planned>
  );
}
