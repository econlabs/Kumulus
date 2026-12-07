/**
 * The parts of How it works in reading order (SPEC 16.1) and the pages of their own (16.2–16.5). The route of a part
 * is its id (`#/how/units`); a page's route is its id too (`#/how/joins`, `#/how/data/claims`).
 */
import type { ComponentType } from 'react';
import { Findings } from './parts/Findings';
import { Units } from './parts/Units';
import { DataFlow } from './parts/DataFlow';
import { Pipeline } from './parts/Pipeline';
import { Rules } from './parts/Rules';
import { Reading } from './parts/Reading';
import { Autonomy } from './parts/Autonomy';
import { Evidence } from './parts/Evidence';
import { OneNumber } from './parts/OneNumber';
import { Assumptions } from './parts/Assumptions';
import { LeftOut } from './parts/LeftOut';
import { Glossary } from './parts/Glossary';
import { More } from './parts/More';
import { JoinsPage } from './pages/JoinsPage';
import { ChecksPage } from './pages/ChecksPage';
import { HandbookPage } from './pages/HandbookPage';
import { RawDataPage } from './pages/RawDataPage';

export interface Part {
  id: string;
  n: number;
  title: string;
  Component: ComponentType;
}

export const PARTS: Part[] = [
  { id: 'findings', n: 1, title: 'The morning in numbers', Component: Findings },
  { id: 'units', n: 2, title: 'Claims and work items', Component: Units },
  { id: 'flow', n: 3, title: 'Where the data comes from and where the work goes', Component: DataFlow },
  { id: 'pipeline', n: 4, title: 'What the tool does', Component: Pipeline },
  { id: 'rules', n: 5, title: 'The rules and their checks', Component: Rules },
  { id: 'reading', n: 6, title: 'The AI reading of the inbound texts', Component: Reading },
  { id: 'autonomy', n: 7, title: 'What the AI may send alone', Component: Autonomy },
  { id: 'evidence', n: 8, title: 'Evidence', Component: Evidence },
  { id: 'one-number', n: 9, title: 'The one number', Component: OneNumber },
  { id: 'assumptions', n: 10, title: 'Assumptions', Component: Assumptions },
  { id: 'left-out', n: 11, title: 'What we left out, and why', Component: LeftOut },
  { id: 'glossary', n: 12, title: 'German terms', Component: Glossary },
  { id: 'more', n: 13, title: 'Joins, checks, handbook, raw data', Component: More },
];

export interface Page {
  id: string;
  title: string;
  Component: ComponentType<{ tab: string | null }>;
}

export const PAGES: Page[] = [
  { id: 'joins', title: 'Joins', Component: JoinsPage },
  { id: 'checks', title: 'Plausibility checks', Component: ChecksPage },
  { id: 'handbook', title: 'Handbook check per claim', Component: HandbookPage },
  { id: 'data', title: 'Raw data', Component: RawDataPage },
];
