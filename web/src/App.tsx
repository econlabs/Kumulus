/**
 * The app: data first, then the databases, then the four panes under one shell (SPEC 8, A7). Hash routes, so deep
 * links work on GitHub Pages (D-5).
 */
import { lazy, Suspense } from 'react';
import { HashRouter, Route, Routes } from 'react-router';
import { DataProvider } from './data/DataProvider';
import { DbProvider } from './db/DbProvider';
import { Shell } from './shell/Shell';
import { OverviewPage } from './pages/overview/OverviewPage';
import { ClaimsPage } from './pages/claims/ClaimsPage';
import { ActivityPage } from './pages/activity/ActivityPage';
// How it works is read rarely and carries its own charts: it loads when opened.
const HowItWorksPage = lazy(() => import('./pages/how/HowItWorksPage'));

export function App() {
  return (
    <DataProvider>
      <DbProvider>
        <HashRouter>
          <Routes>
            <Route element={<Shell />}>
              <Route index element={<OverviewPage />} />
              <Route path="claims/*" element={<ClaimsPage />} />
              <Route path="activity" element={<ActivityPage />} />
              <Route
                path="how/*"
                element={
                  <Suspense fallback={<p role="status">Opening How it works …</p>}>
                    <HowItWorksPage />
                  </Suspense>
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
