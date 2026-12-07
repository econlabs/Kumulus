/** How it works (SPEC 16): why the tool says what it says, and the evidence. Built in M6. */
import { Planned } from '../../components/Planned';

export function HowItWorksPage() {
  return (
    <Planned title="How it works" milestone="M6">
      Why the tool says this, and whether to trust it: claims and work items, the data flow, the rules and their
      numbers, the AI reading, the joins, the plausibility checks, the handbook check per claim and the raw data.
    </Planned>
  );
}
