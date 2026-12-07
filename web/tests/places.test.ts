/**
 * Where the storm cars stood (SPEC F11, I26): the counts come from the pipeline's work items, the threshold for an
 * on-site visit from config.yaml, and the Overview's link opens exactly the cases at that address.
 */
import { describe, expect, it } from 'vitest';
import { onSitePlaces, stormPlaces } from '../src/domain/places';
import { parseFilters, passes } from '../src/domain/filters';
import { stepOf } from '../src/domain/steps';
import { clockAt, loadData } from './support/data';

const data = loadData();
const PLACE = 'P+R Messestadt Ost, Riem';

describe('storm places (F11)', () => {
  it('finds 31 storm cars at one address, far ahead of the next place', () => {
    const [first, second] = stormPlaces(data.work_items);
    expect([first?.place, first?.count]).toEqual([PLACE, 31]);
    expect(second!.count).toBeLessThan(10);
    expect(first!.mustNotDrive).toBe(data.work_items.filter((it) => it.storm && it.location === PLACE && it.signals.must_not_drive).length);
  });

  it('proposes a visit on site only from the threshold in config.yaml on', () => {
    expect(data.rules.thresholds.on_site_assessment_min_cars).toBe(10);
    expect(onSitePlaces(data).map((p) => p.place)).toEqual([PLACE]);
    const strict = { ...data, rules: { ...data.rules, thresholds: { ...data.rules.thresholds, on_site_assessment_min_cars: 32 } } };
    expect(onSitePlaces(strict)).toEqual([]);
  });

  it('opens exactly those cases from the Overview link', () => {
    const f = parseFilters(new URLSearchParams(`place=${encodeURIComponent(PLACE)}`));
    const at0745 = clockAt('2026-07-14T07:45', data);
    const hits = data.work_items.filter((it) => passes(it, { step: stepOf(it, at0745), status: 'ready', nextDue: null }, f));
    expect(hits.length).toBe(data.work_items.filter((it) => it.location === PLACE).length);
    expect(hits.filter((it) => it.storm).length).toBe(31);
  });
});
