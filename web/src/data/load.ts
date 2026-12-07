/**
 * Loading kumulus_data.json (SPEC 5.4): fetch it next to the app, check the schema version, build the indexes.
 *
 * The app refuses data of another schema version (P1) and says which command fixes a missing file, rather than
 * rendering something half right.
 */
import type { KumulusData, WorkItem } from '../domain/types';
import { workPlan, type Step } from '../domain/steps';

/** The data contract version this app reads (meta.schema_version, P1). */
export const SCHEMA_VERSION = 1;

/** Where the data files are: next to the app, under its base path (GitHub Pages serves under /<repo>/). */
export const dataUrl = (file: string): string => `${import.meta.env.BASE_URL}data/${file}`;

/** The data plus what every screen looks up often. */
export interface LoadedData {
  data: KumulusData;
  /** Work items by id. */
  itemById: ReadonlyMap<string, WorkItem>;
  /** The work item a claim belongs to (duplicates point to the merged item). */
  itemByClaim: ReadonlyMap<string, string>;
  /** The work plan with texts from config.yaml. */
  plan: Step[];
  /** German terms of the handbook glossary, by term (tooltips, G2). */
  glossary: ReadonlyMap<string, { meaning: string; source: string }>;
}

/** A load failure with the step that failed and what to do about it. */
export class DataLoadError extends Error {
  constructor(
    message: string,
    readonly fix: string,
  ) {
    super(message);
    this.name = 'DataLoadError';
  }
}

/** Build the indexes of a loaded data file. */
export function indexData(data: KumulusData): LoadedData {
  const itemById = new Map(data.work_items.map((it) => [it.id, it]));
  const itemByClaim = new Map<string, string>();
  for (const it of data.work_items) for (const c of it.claim_ids) itemByClaim.set(c, it.id);
  const glossary = new Map(data.rules.glossary.terms.map((t) => [t.term, { meaning: t.meaning, source: t.source }]));
  return { data, itemById, itemByClaim, plan: workPlan(data.rules.thresholds), glossary };
}

/** Fetch, check and index the data. */
export async function loadData(fetcher: typeof fetch = fetch): Promise<LoadedData> {
  let response: Response;
  try {
    response = await fetcher(dataUrl('kumulus_data.json'));
  } catch (e) {
    throw new DataLoadError(`The data could not be fetched: ${(e as Error).message}.`, 'Check the connection and reload the page.');
  }
  if (!response.ok)
    throw new DataLoadError(
      `kumulus_data.json was not found (HTTP ${response.status}).`,
      'Run `npm run data` in web/ to build it with the pipeline, then reload.',
    );
  const data = (await response.json()) as KumulusData;
  const version = data.meta?.schema_version;
  if (version !== SCHEMA_VERSION)
    throw new DataLoadError(
      `The data has schema version ${version ?? 'none'}; this app reads version ${SCHEMA_VERSION}.`,
      'Rebuild the data with the pipeline of this repository (`npm run data`), then reload.',
    );
  return indexData(data);
}
