import type { DayDetail } from './api';

/**
 * The likely reason for the fires of a day. Satellites see heat and not its cause, so this is only a rule of thumb:
 * what usually burns in this place, and in some places in this month. Sources:
 * - rice straw, September to December, and wheat stubble, April and May, in the north of India and in Pakistan's Punjab: NASA Earth Observatory,
 *   "A busy season for crop fires in northwestern India", and the study PMC8120930 (Haryana 2019: 11 October to 20 November, and 16 April to 21 May)
 * - land cleared for hill farming in the north-east of India, February to April: NASA Earth Observatory, "Fire in northeast India"
 * - forest fires in India, November to June, more than 95% of them started by people: National Disaster Response Force of India, "Forest fire"
 * - every other country: what kind of fire gives off the most carbon in its part of the world, 1997 to 2016: van der Werf and others (2017),
 *   "Global fire emissions estimates during 1997-2016", Earth System Science Data 9, 697-720, table 3 (GFED4s)
 * - who sets fires in Africa and in Southeast Asia, and why: NASA Earth Observatory, "Fires in central Africa" and "Fires in Burma, Thailand, Laos, and Vietnam"
 * - gas burned at oil fields: World Bank, "Global gas flaring rises", 23 June 2026, and the Payne Institute's VIIRS Nightfire
 * - bushfires in the south of Australia, December to February, and fires in its north in the dry months: Bureau of Meteorology, "Fire weather seasons"
 */
const FARMS = ['Punjab', 'Haryana', 'Delhi', 'Chandigarh', 'Uttar Pradesh', 'Bihar'];
const HILLS = ['Arunachal Pradesh', 'Assam', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Tripura'];
const RAINFOREST = ['Acre', 'Amapá', 'Amazonas', 'Pará', 'Rondônia', 'Roraima'];

export interface Reason { key: string; name: string; text: string }
const REASONS: Record<string, Reason> = {
  rice: { key: 'rice', name: 'Rice straw burned after the harvest', text: 'Farmers burn the straw that is left on the field, so that they can sow the next crop quickly.' },
  wheat: { key: 'wheat', name: 'Wheat stubble burned after the harvest', text: 'The wheat is cut in April and May, and the dry stubble is burned to clear the field.' },
  jhum: { key: 'jhum', name: 'Hill land cleared for farming', text: 'Farmers cut and burn plants on the slopes before the rains, to prepare the soil. In India this is called jhum.' },
  forest: { key: 'forest', name: 'Fires in dry forest and grass', text: 'Dry leaves on the ground catch fire easily in these months. People start nearly all of them, by accident or on purpose.' },
  savanna: { key: 'savanna', name: 'Dry grass and bush burned', text: 'People burn old grass to renew pasture and to clear farmland. Some of these fires start by accident or by lightning.' },
  clearing: { key: 'clearing', name: 'Forest or peat land cleared by fire', text: 'Trees are cut and burned to make room for pasture, crops or plantations. Dry peat can keep burning under the ground.' },
  boreal: { key: 'boreal', name: 'Fires in northern forest', text: 'Lightning and people start them, and in a dry summer they can burn for weeks.' },
  temperate: { key: 'temperate', name: 'Fires in forest and grass', text: 'Wildfires in dry months, and in cooler months also fires that are lit on purpose to clear land.' },
  bushfire: { key: 'bushfire', name: 'Bushfires in dry forest', text: 'December to February is the fire season in the south of Australia.' },
  farm: { key: 'farm', name: 'Fields burned to clear them', text: 'Farmers burn straw and old plants after the harvest or before sowing.' },
  flare: { key: 'flare', name: 'Gas burned at oil fields', text: 'Oil fields burn gas that they do not use. Satellites see this heat day after day, although it is no wildfire.' },
  coast: { key: 'coast', name: 'Heat on a coast or at sea', text: 'These spots lie just outside the outlines of the countries. They may be fires on a coast, or gas burned at oil platforms.' },
  unknown: { key: 'unknown', name: 'No usual reason is known', text: 'No kind of fire is typical for this place in this month. It may be small fires, or steady heat from industry.' },
};

/** The parts of the world of the study: its main kind of fire, that kind's share of the carbon from fires there, and the countries. */
const PARTS: [name: string, kind: string, share: number, codes: string][] = [
  ['northern North America', 'boreal', 87, 'CAN'],
  ['the USA and its surroundings', 'temperate', 46, 'USA'],
  ['Mexico and Central America', 'savanna', 46, 'MEX BLZ GTM HND SLV NIC CRI PAN CUB HTI DOM JAM PRI BHS TTO'],
  ['the north of South America', 'savanna', 71, 'COL VEN GUY SUR ECU'],
  ['the south of South America', 'savanna', 49, 'BRA BOL PER PRY ARG URY CHL'],
  ['Europe', 'farm', 59, 'ALB AND AUT BLR BEL BIH BGR HRV CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LIE LTU LUX MLT MDA MNE NLD MKD NOR POL PRT ROU SRB SVK SVN ESP SWE CHE UKR GBR'],
  ['the Middle East and North Africa', 'farm', 61, 'ARM AZE GEO CYP EGY IRN ISR JOR LBN MAR PSX SYR TUN TUR YEM'],
  ['Africa north of the Equator', 'savanna', 88, 'BEN BFA CMR CAF TCD CIV DJI GNQ ERI ETH GMB GHA GIN GNB LBR MLI MRT NER NGA SEN SLE SOM SDS SDN TGO UGA'],
  ['Africa south of the Equator', 'savanna', 92, 'AGO BWA BDI COD COG GAB KEN LSO MDG MWI MOZ NAM RWA STP ZAF TZA ZMB ZWE SWZ COM'],
  ['northern Asia', 'boreal', 80, 'RUS'],
  ['Central and East Asia', 'farm', 44, 'AFG CHN PRK KOR JPN KAZ KGZ MNG PAK TJK TKM UZB TWN HKG'],
  ['Southeast Asia', 'savanna', 53, 'BGD BTN KHM LAO MMR NPL LKA THA VNM PHL'],
  ['Indonesia and its neighbours', 'clearing', 87, 'IDN MYS BRN PNG TLS SGP'],
  ['Australia and New Zealand', 'savanna', 86, 'AUS NZL'],
];
/** Dry countries with much oil, where hardly anything can burn. */
const OIL = new Set(['DZA', 'BHR', 'IRQ', 'KWT', 'LBY', 'OMN', 'QAT', 'SAU', 'ARE']);

/** `alone` adds the figure of the study, which holds for one part of the world and not for several countries together. */
function inPart(part: (typeof PARTS)[number], alone = true): Reason {
  const [name, kind, share] = part, reason = REASONS[kind];
  return !alone ? reason : { ...reason, text: `${reason.text} In ${name}, ${share}% of the carbon from fires comes from this kind.` };
}
export function reasonFor(state: string, month: number, country = 'IND', alone = true): Reason {
  if (country === 'IND') {
    if (FARMS.includes(state)) return month >= 9 ? REASONS.rice : month === 4 || month === 5 ? REASONS.wheat : REASONS.unknown;
    if (HILLS.includes(state)) return month >= 2 && month <= 5 ? REASONS.jhum : month >= 11 || month === 1 || month === 6 ? REASONS.forest : REASONS.unknown;
    return month >= 11 || month <= 6 ? REASONS.forest : REASONS.unknown;
  }
  if (country === 'PAK' && state === 'Punjab') return month >= 9 ? REASONS.rice : month === 4 || month === 5 ? REASONS.wheat : REASONS.farm;
  if (country === 'BRA' && RAINFOREST.includes(state)) return REASONS.clearing;
  if (country === 'USA' && state === 'Alaska') return inPart(PARTS[0]);
  if (country === 'AUS' && ['Victoria', 'Tasmania', 'New South Wales', 'South Australia', 'Australian Capital Territory'].includes(state)) return month === 12 || month <= 2 ? REASONS.bushfire : REASONS.farm;
  if (OIL.has(country)) return REASONS.flare;
  const part = PARTS.find(item => item[3].split(' ').includes(country));
  return part ? inPart(part, alone) : REASONS.unknown;
}

export interface DayReason extends Reason { share: number; states: string[] }
/**
 * Each likely reason with its share of the day's fire, the largest first. The places of a day are the states of a country, or countries
 * when a wider area was chosen; `codes` gives the code of a country by its name.
 */
export function reasonsOf(detail: DayDetail, country: string | null, codes: Map<string, string> = new Map()): DayReason[] {
  const month = Number(detail.day.slice(5, 7)), found = new Map<string, DayReason>();
  for (const { name, share } of detail.places) {
    // For a wider area only the country is known, and in India the reason depends on the state.
    const reason = name === 'Outside all countries' ? REASONS.coast : country ? reasonFor(name, month, country) : codes.get(name) === 'IND' ? inIndia(month) : reasonFor('', month, codes.get(name) ?? '', false);
    const kept = found.get(reason.key) ?? { ...reason, share: 0, states: [] };
    kept.share += share; if (share >= 3 || !kept.states.length) kept.states.push(name); found.set(reason.key, kept);
  }
  return [...found.values()].sort((a, b) => b.share - a.share);
}
/** All of India at once: what most of its fire is in each month. */
function inIndia(month: number): Reason {
  return month === 10 || month === 11 ? REASONS.rice : month === 4 || month === 5 ? { ...REASONS.forest, text: 'In spring, dry forest, hill land and wheat stubble burn in different parts of India. Choose India to see its states.' } : reasonFor('', month);
}
