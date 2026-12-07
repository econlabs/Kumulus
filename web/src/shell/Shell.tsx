/**
 * The frame of every pane: top bar (wordmark, the four tabs, the clock, "My work"), the deadline bar, any
 * notice about storage or data, the pane itself, and the footer.
 */
import { useLayoutEffect, useRef } from 'react';
import { Outlet, useLocation } from 'react-router';
import { Tooltip } from 'radix-ui';
import { useData } from '../data/context';
import { useDb } from '../db/context';
import { useOverview } from '../state/useOverview';
import { useClock } from '../state/useClock';
import { ClockSync } from '../state/ClockSync';
import { Banner } from '../components/Banner';
import { Toaster } from '../components/Toast';
import { Wordmark } from './Wordmark';
import { NavTabs } from './NavTabs';
import { ClockControl } from './ClockControl';
import { MyWorkMenu } from './MyWorkMenu';
import { DeadlineBar } from './DeadlineBar';
import { Footer } from './Footer';
import styles from './Shell.module.css';

/** Notices about where Lena's work is kept and which data it was made on. */
function Notices() {
  const { data } = useData();
  const { info } = useDb();
  return (
    <>
      {info.readOnly && (
        // The lock on the workspace is taken when the window opens, so closing the other tab alone doesn't free this one.
        <Banner>
          Open in another tab: this window shows the data but records nothing. To work here, close the other tab, then{' '}
          <button type="button" className={styles.reload} onClick={() => window.location.reload()}>
            reload this window
          </button>
          .
        </Banner>
      )}
      {!info.readOnly && info.storage === 'memory' && (
        <Banner>Your work isn&apos;t saved in this window. Use Download my work before closing it.</Banner>
      )}
      {info.workspaceDataVersion && info.workspaceDataVersion !== data.meta.data_version && (
        <Banner tone="neutral">
          Your work was started on other data (version {info.workspaceDataVersion}). It stays attached to its claims; anything
          whose claims are not in this data is listed in Activity.
        </Banner>
      )}
    </>
  );
}

export function Shell() {
  const overview = useOverview();
  const clock = useClock();
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const pane = pathname.split('/')[1] ?? '';
  // A new pane starts at its top. A layout effect runs before the panes' own effects, so a pane can still scroll
  // to a part of itself afterwards (How it works, #/how/units).
  useLayoutEffect(() => {
    main.current?.scrollTo({ top: 0 });
  }, [pane]);
  return (
    <Tooltip.Provider delayDuration={300}>
      <ClockSync />
      <div className={styles.shell}>
        <header className={styles.topbar}>
          <Wordmark />
          <NavTabs needYou={overview.split.needYouOpen} />
          <div className={styles.tools}>
            <ClockControl />
            <MyWorkMenu />
          </div>
        </header>
        <DeadlineBar overdue={overview.overdue} next={overview.nextHard} now={clock.now} />
        <Notices />
        <main ref={main} className={styles.main}>
          <Outlet />
        </main>
        <Footer />
      </div>
      <Toaster />
    </Tooltip.Provider>
  );
}
