/**
 * The app: data first, then the databases, then the four panes under one shell (SPEC 8, A7). Hash routes, so deep
 * links work on GitHub Pages (D-5).
 *
 * The Overview is where Lena starts, so it comes with the app; the other panes load when first opened (code-split),
 * which keeps the first load small.
 */
import { lazy, Suspense, type ReactNode } from 'react';
import { HashRouter, Route, Routes } from 'react-router';
import { DataProvider } from './data/DataProvider';
import { DbProvider } from './db/DbProvider';
import { Shell } from './shell/Shell';
import { OverviewPage } from './pages/overview/OverviewPage';

const ClaimsPage = lazy(() => import('./pages/claims/ClaimsPage').then((m) => ({ default: m.ClaimsPage })));
const ActivityPage = lazy(() => import('./pages/activity/ActivityPage').then((m) => ({ default: m.ActivityPage })));
const HowItWorksPage = lazy(() => import('./pages/how/HowItWorksPage'));

/** A pane that loads when opened, with a short line while it does. */
function Pane({ name, children }: { name: string; children: ReactNode }) {
  return <Suspense fallback={<p role="status">Opening {name} …</p>}>{children}</Suspense>;
}

export function App() {
  return (
    <DataProvider>
      <DbProvider>
        <HashRouter>
          <Routes>
            <Route element={<Shell />}>
              <Route index element={<OverviewPage />} />
              <Route
                path="claims/*"
                element={
                  <Pane name="Claims">
                    <ClaimsPage />
                  </Pane>
                }
              />
              <Route
                path="activity"
                element={
                  <Pane name="Activity">
                    <ActivityPage />
                  </Pane>
                }
              />
              <Route
                path="how/*"
                element={
                  <Pane name="How it works">
                    <HowItWorksPage />
                  </Pane>
                }
              />
              <Route path="*" element={<OverviewPage />} />
            </Route>
          </Routes>
        </HashRouter>
      </DbProvider>
    </DataProvider>
  );
}
