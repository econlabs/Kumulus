/**
 * How it works (SPEC 16, decision G3): why the tool says what it says, and whether to trust it. Written for the
 * assessors and read top to bottom. Every numbered part has its own route (`#/how/units`, …) that scrolls to it, so
 * it can be linked in the walkthrough; the joins, the plausibility checks, the handbook check per claim and the raw
 * data are pages of their own (16.2–16.5).
 *
 * Loaded only when opened (code-split), with its charts.
 */
import { useLayoutEffect } from 'react';
import { useParams } from 'react-router';
import { PARTS, PAGES } from './contents';
import { Contents } from './Contents';
import { Story } from './Story';
import styles from './HowItWorksPage.module.css';

export default function HowItWorksPage() {
  const { '*': rest = '' } = useParams();
  const [first = '', second = null] = rest.split('/');
  const page = PAGES.find((p) => p.id === first) ?? null;
  const part = PARTS.find((p) => p.id === first)?.id ?? null;
  // A page of its own starts at its top (the parts scroll themselves into view, Story).
  useLayoutEffect(() => {
    if (page) document.querySelector('main')?.scrollTo({ top: 0 });
  }, [page]);
  return (
    <div className={styles.page}>
      <Contents current={page?.id ?? part} />
      <div className={styles.content}>{page ? <page.Component tab={second} /> : <Story focus={part} />}</div>
    </div>
  );
}
