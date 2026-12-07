/**
 * Where the storm cars stood (SPEC F11, I26). Many cars at one address can be assessed in one Dekra visit on site
 * instead of one appointment each; that is a proposal for the team lead, so the Overview names the place once
 * instead of a tab grouping the list by district every day.
 *
 * The places are counted over the pipeline's work items (their `location`, "Street, District"); the threshold for
 * proposing a visit comes from config.yaml (`on_site_assessment_min_cars`), never from the app.
 */
import type { KumulusData, WorkItem } from './types';

export interface StormPlace {
  /** The address as the claims give it, e.g. "P+R Messestadt Ost, Riem". */
  place: string;
  /** Storm work items at this address. */
  count: number;
  /** Of these, cars that must not be driven (broken glass, water inside): they can't be driven to an assessment point. */
  mustNotDrive: number;
}

/** The storm's addresses, most cars first; places with the same count by name. */
export function stormPlaces(items: WorkItem[]): StormPlace[] {
  const byPlace = new Map<string, WorkItem[]>();
  for (const it of items) {
    if (!it.storm || !it.location) continue;
    byPlace.set(it.location, [...(byPlace.get(it.location) ?? []), it]);
  }
  return [...byPlace]
    .map(([place, list]) => ({ place, count: list.length, mustNotDrive: list.filter((it) => it.signals.must_not_drive).length }))
    .sort((a, b) => b.count - a.count || a.place.localeCompare(b.place));
}

/** The places with enough storm cars to propose one visit on site (config.yaml), most cars first. */
export function onSitePlaces(data: KumulusData): StormPlace[] {
  const min = data.rules.thresholds.on_site_assessment_min_cars;
  return stormPlaces(data.work_items).filter((p) => p.count >= min);
}
