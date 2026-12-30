import type { Clock } from '../zone';
import type { Bounds, Region, Selection, Status } from '../api';
import type { Outline, Sketch } from '../place';

type Ring = [number, number][];

export type PageName = 'home' | 'overview' | 'map' | 'calendar' | 'day' | 'compare' | 'scale' | 'downloads';
/** The steps that are open on the calendar. They stay open while the reader looks at a day. */
export interface Steps { year: number | null; month: number | null; day: string | null }
export interface PageProps {
  selection: Selection; status: Status; regions: Region[]; version: number;
  setSelection: (selection: Selection) => void; open: (page: PageName) => void;
  /** The regions inside the chosen country, and the time that the reader asked about. */
  states: string[]; clock: Clock;
  /** The outline of the chosen state, and the box around the chosen place. Both are empty for the whole world. */
  outline: Ring[] | null; frame: Bounds | null;
  /** The area that was drawn last, whether it is chosen now or not. `draw` chooses a new one, and `removeDrawing` takes it away. */
  sketch: Sketch | null; draw: (shape: Outline) => void; removeDrawing: () => void;
}
