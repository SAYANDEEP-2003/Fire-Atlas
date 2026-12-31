import type { PageName } from './pages/types';

/** One stop of the tour: a page, the thing on it that lights up, and what to know about it. */
export interface Stop {
  page: PageName;
  /** The first of these that is on the page. `panel:` names a part of the page by its heading. */
  at: string[];
  title: string; text: string;
  /** Buttons that must be on or off before, as [button, wanted]. The tour presses them itself. */
  first?: [string, boolean][];
}

const MODE = (n: number) => `.map-top .choice button:nth-child(${n})`;
const LAYERS = '.map-tools [aria-controls="map-layers"]', FLAME = '.guide-flame';

export const CHAPTERS: { name: string; stops: Stop[] }[] = [
  { name: 'Start', stops: [
    { page: 'home', at: ['.film-text.is-hero', '.film-stage'], title: 'Welcome to Fire Atlas', text: 'Satellites look for heat on the ground every day. Fire Atlas puts more than 20 years of what they saw into one map and one calendar. Scroll down on this page to see how it works.' },
    { page: 'home', at: ['.top nav'], title: 'The tabs', text: 'Each tab opens one page. Your place and your dates stay the same when you go from one page to the next.' },
    { page: 'home', at: ['.ask-start', '.home-ask'], title: 'Choose where and when', text: 'Click a box to pick from its list, or just type, for example “Ind” or “March”. Then click Run Fire Atlas. A region, a day and a time are extra.' }] },
  { name: 'Overview', stops: [
    { page: 'overview', at: ['.controls'], title: 'Change the place or the dates', text: 'These boxes are on most pages. Area is the country, and Region is a state or province in it. You can pick or type in every box, dates too.' },
    { page: 'overview', at: ['.scene-text', '.scene'], title: 'The answer in one sentence', text: 'Read this first. It says whether this month has more fire than usual, or less.' },
    { page: 'overview', at: ['.scene-strip'], title: 'This month in other years', text: 'Each dot is the same month in another year, and the large dot is now. Point at a dot to read its year.' },
    { page: 'overview', at: ['.stats'], title: 'MODIS, VIIRS and one scale', text: 'Two kinds of cameras count the same fire differently: the newer VIIRS sees much smaller fires than MODIS. So Fire Atlas also counts both on one scale, which is fair for comparing years.' }] },
  { name: 'Map', stops: [
    { page: 'map', at: ['.map-top .choice'], first: [[MODE(1), true]], title: 'Three ways to look', text: 'Density shows how much fire there was. Against usual shows where there was more or less than in other years. Hot spots shows every single one in an area that you draw.' },
    { page: 'map', at: ['.map-switch'], title: 'Whose fire the map shows', text: 'See the hot spots of MODIS, of VIIRS, or of both on one scale.' },
    { page: 'map', at: ['.maplibregl-ctrl-group'], title: 'Zoom in', text: 'Click plus, turn the mouse wheel, or spread two fingers. The glow becomes a honeycomb and then single hot spots, between rivers, towns, streets and buildings. Click anywhere on the fire to read about it.' },
    { page: 'map', at: ['.map-tools'], title: 'The tools', text: 'Rectangle and Polygon draw your own area. Fly to area goes back to your place. Full screen makes the map as large as your screen, and Shrink brings it back. The button with three lines opens and closes this bar: Expand shows the names, and Collapse leaves only the pictures.' },
    { page: 'map', at: ['.map-ask', '.map-legend'], first: [[MODE(3), true]], title: 'Every hot spot in your area', text: 'In Hot spots, draw a rectangle or a polygon first. The hot spots inside it appear, and a card lets you remove the area or study it in the calendar. The other pages then follow your area too.' },
    { page: 'map', at: ['.map-side', '.map-tools'], first: [[MODE(1), true], [LAYERS, true]], title: 'Layers', text: 'Change to the satellite picture, choose other colours, or outline places that burn all year. You can also type a place by its latitude and longitude.' },
    { page: 'map', at: ['.timeline'], first: [[LAYERS, false]], title: 'Watch a year go by', text: 'Click a month, or press play to see one month after the other. With an area drawn, this works for its single hot spots too. All brings back your whole period.' },
    { page: 'map', at: ['.map-legend'], title: 'What the colours mean', text: 'The legend always belongs to what the map shows right now.' },
    { page: 'map', at: ['.map-source-button', '.map-source'], title: 'Where the map comes from', text: 'Click the small i to read who made the streets, the pictures and the fire data in this view.' }] },
  { name: 'Calendar', stops: [
    { page: 'calendar', at: ['main .panel'], title: 'Every day of the record', text: 'Each row is a year and each small square is a day. The brighter it is, the more fire. A line marks your dates. Click a year to open it below.' },
    { page: 'calendar', at: ['.year-bar'], title: 'Go to another year', text: 'Drag the slider, or type a year. The season, the months and the days below change with it.' },
    { page: 'calendar', at: ['panel:Every month of', 'main .panel'], title: 'Open a month', text: 'Click a bar to see that month in detail: its days, its map and how it compares with other years.' },
    { page: 'calendar', at: ['.year-months', 'main .panel'], title: 'Open a date', text: 'Click any day. It opens in a tab of its own, which slides out of Calendar and slides back when you leave.' }] },
  { name: 'A day', stops: [
    { page: 'day', at: ['.day-rating'], title: 'The rating of the day', text: 'From Very low to Very high, compared with every other day of the record in this place. Nothing here can be changed by accident: it is a page to read.' },
    { page: 'day', at: ['.day-where', '.day-seen'], title: 'Where it burned', text: 'The map shows the fire of this one day, and the list says which states had the most of it.' },
    { page: 'day', at: ['.day-seen'], title: 'What each camera saw', text: 'The same day, counted by MODIS, by VIIRS and on one scale.' },
    { page: 'day', at: ['panel:Weather in'], title: 'The weather', text: 'Heat, rain, moisture and wind on that day, where it burned the most.' },
    { page: 'day', at: ['panel:Likely reason'], title: 'The likely reason', text: 'A careful guess from the place and the month, such as crop burning or forest fire. Satellites see heat, not its cause.' },
    { page: 'day', at: ['panel:News from', 'panel:The week before'], title: 'The news', text: 'Only large fires in this place in those days, on the land, in landfills or with many deaths, and what they do to the climate, the air and wildlife. They come from newspapers, NASA and other space agencies, in English, each with its link. When there are none, the page says so.' }] },
  { name: 'The flame', stops: [
    { page: 'day', at: [FLAME], first: [[FLAME, false]], title: 'Meet the flame', text: 'This little flame lives at the bottom of every day. Click it when you want to ask something.' },
    { page: 'day', at: ['.guide-window', FLAME], first: [[FLAME, true]], title: 'Ask it anything about fire', text: 'It explains the day in simple words, and it answers questions about Fire Atlas, NASA’s fire data, MODIS and VIIRS, in your own language. Click a question to begin.' },
    { page: 'day', at: ['.talk-box', '.guide-window', FLAME], first: [[FLAME, true]], title: 'Type or speak', text: 'Write your question, or press the microphone, wait until it says Listening, and say it. Your words appear in the box, and nothing is sent before you press send. The flame is a chatbot and can make mistakes, so check its answers, and leave out anything personal.' }] },
  { name: 'Compare', stops: [
    { page: 'compare', at: ['.compare-what'], title: 'What do you want to compare?', text: 'Two months, two years, two date ranges, two places, or one month against what is usual.' },
    { page: 'compare', at: ['.side-picks'], title: 'Side A and side B', text: 'A begins with the place you study. Give B another date or another place, and the answer below follows at once.' },
    { page: 'compare', at: ['.versus', '.side-picks'], title: 'The answer', text: 'One sentence says which side had more fire, and the bars show it for MODIS, VIIRS and one scale.' }] },
  { name: 'One scale', stops: [
    { page: 'scale', at: ['.sat-choice'], title: 'The four satellites', text: 'Click Terra, Aqua, Suomi NPP or NOAA-20 to see what each one adds, and which one has stopped.' },
    { page: 'scale', at: ['panel:How it works', '.steps'], title: 'How it works', text: 'Four steps turn different counts into one. The page also shows how far off the result can be, tested on years that were left out.' }] },
  { name: 'Downloads', stops: [
    { page: 'downloads', at: ['.files'], title: 'Take it with you', text: 'Tables of months, days and hot spots for Excel, and an illustrated report of your region as a PDF. The page prepares all the files for your place and dates. When Ready to download stands beside Files, you can save them.' },
    { page: 'home', at: ['.home-tour', '.home-ask'], title: 'That is all', text: 'You can take the tour again here whenever you like. Now choose a place and a time.' }] },
];

export const STOPS: (Stop & { chapter: number; place: number; of: number })[] = CHAPTERS.flatMap((chapter, n) => chapter.stops.map((stop, i) => ({ ...stop, chapter: n, place: i + 1, of: chapter.stops.length })));
/** The first stop of a chapter. */
export const beginOf = (chapter: number) => STOPS.findIndex(stop => stop.chapter === chapter);
