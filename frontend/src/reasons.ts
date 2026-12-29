import type { DayDetail } from './api';

/**
 * The likely reason for the fires of a day. Satellites see heat and not its cause, so this is only a rule of thumb:
 * what usually burns in this state in this month. Sources:
 * - rice straw, September to December, and wheat stubble, April and May, in the north: NASA Earth Observatory, "A busy season for crop fires
 *   in northwestern India", and the study PMC8120930 (Haryana 2019: 11 October to 20 November, and 16 April to 21 May)
 * - land cleared for hill farming in the north-east, February to April: NASA Earth Observatory, "Fire in northeast India"
 * - forest fires, November to June, more than 95% of them started by people: National Disaster Response Force of India, "Forest fire"
 */
const FARMS = ['Punjab', 'Haryana', 'Delhi', 'Chandigarh', 'Uttar Pradesh', 'Bihar'];
const HILLS = ['Arunachal Pradesh', 'Assam', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Tripura'];

export interface Reason { key: string; name: string; text: string }
const REASONS: Record<string, Reason> = {
  rice: { key: 'rice', name: 'Rice straw burned after the harvest', text: 'Farmers burn the straw that is left on the field, so that they can sow the next crop quickly.' },
  wheat: { key: 'wheat', name: 'Wheat stubble burned after the harvest', text: 'The wheat is cut in April and May, and the dry stubble is burned to clear the field.' },
  jhum: { key: 'jhum', name: 'Hill land cleared for farming', text: 'Farmers cut and burn plants on the slopes before the rains, to prepare the soil. In India this is called jhum.' },
  forest: { key: 'forest', name: 'Fires in dry forest and grass', text: 'Dry leaves on the ground catch fire easily in these months. People start nearly all of them, by accident or on purpose.' },
  unknown: { key: 'unknown', name: 'No usual reason is known', text: 'No kind of fire is typical for this place in this month. It may be small fires, or steady heat from industry.' },
};
export function reasonFor(state: string, month: number): Reason {
  if (FARMS.includes(state)) return month >= 9 ? REASONS.rice : month === 4 || month === 5 ? REASONS.wheat : REASONS.unknown;
  if (HILLS.includes(state)) return month >= 2 && month <= 5 ? REASONS.jhum : month >= 11 || month === 1 || month === 6 ? REASONS.forest : REASONS.unknown;
  return month >= 11 || month <= 6 ? REASONS.forest : REASONS.unknown;
}
/** Each likely reason with its share of the day's fire, the largest first. The rules are about the states of India, so other countries get none. */
export function reasonsOf(detail: DayDetail, country: string | null): (Reason & { share: number; states: string[] })[] {
  if (country !== 'IND') return [];
  const month = Number(detail.day.slice(5, 7)), found = new Map<string, Reason & { share: number; states: string[] }>();
  for (const { name, share } of detail.places) {
    const reason = reasonFor(name, month), kept = found.get(reason.key) ?? { ...reason, share: 0, states: [] };
    kept.share += share; if (share >= 3 || !kept.states.length) kept.states.push(name); found.set(reason.key, kept);
  }
  return [...found.values()].sort((a, b) => b.share - a.share);
}
