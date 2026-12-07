/**
 * Makes the loaded data available to every screen, and shows the loading and error states (SPEC 5.4).
 */
import { useEffect, useState, type ReactNode } from 'react';
import { DataLoadError, loadData, type LoadedData } from './load';
import { DataContext } from './context';
import { LoadScreen } from '../components/LoadScreen';

type State = { status: 'loading' } | { status: 'ready'; loaded: LoadedData } | { status: 'error'; error: Error };

/** Loads kumulus_data.json once and renders its children when it is ready. */
export function DataProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ status: 'loading' });
  useEffect(() => {
    let cancelled = false;
    loadData().then(
      (loaded) => !cancelled && setState({ status: 'ready', loaded }),
      (error: Error) => !cancelled && setState({ status: 'error', error }),
    );
    return () => {
      cancelled = true;
    };
  }, []);

  if (state.status === 'loading') return <LoadScreen title="Loading the morning's data" />;
  if (state.status === 'error')
    return (
      <LoadScreen
        title="The data could not be loaded"
        detail={state.error.message}
        fix={state.error instanceof DataLoadError ? state.error.fix : 'Reload the page.'}
      />
    );
  return <DataContext.Provider value={state.loaded}>{children}</DataContext.Provider>;
}
