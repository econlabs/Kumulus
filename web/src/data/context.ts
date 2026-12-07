/**
 * The React context that carries the loaded data, and the hook to read it.
 */
import { createContext, useContext } from 'react';
import type { LoadedData } from './load';

export const DataContext = createContext<LoadedData | null>(null);

/** The loaded data; only inside <DataProvider>. */
export function useData(): LoadedData {
  const value = useContext(DataContext);
  if (!value) throw new Error('useData() is used outside <DataProvider>');
  return value;
}
