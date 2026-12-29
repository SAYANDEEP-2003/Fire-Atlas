"""Everything the region report says, worked out once from the store. No drawing here."""
from __future__ import annotations

import calendar
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

import numpy as np

from fireatlas import spots
from fireatlas.analysis.maps import SATELLITE_NAMES, found_spots, grid, steady_cells
from fireatlas.analysis.seasons import fire_seasons
from fireatlas.analysis.series import regions_for, time_series
from fireatlas.areas import Area, countries
from fireatlas.database import COLUMNS, GRID, Store, from_day, to_day
from fireatlas.harmonization.model import read_model
from fireatlas.states import cell_states, layout, outlines

LONGEST = 366                   # days in one report
SECTORS = [["south-west", "south", "south-east"], ["west", "centre", "east"], ["north-west", "north", "north-east"]]
MODIS = ("Terra", "Aqua")
WITH_THE = ("United ", "Netherlands", "Philippines", "Democratic", "Central African", "Czech", "Dominican Rep", "Republic of", "Gambia", "Bahamas", "Solomon", "Falkland")
CODES = {"T": "Terra", "A": "Aqua", "NPP": "Suomi NPP", "N20": "NOAA-20"}


class NothingToTell(ValueError):
    """There is no fire on the common scale in this choice, so there is nothing to draw."""


def shifted(moment: date, years: int) -> date:
    """The same day some years earlier. 29 February becomes the 28th."""
    year = moment.year - years
    last = calendar.monthrange(year, moment.month)[1]
    end_of_month = moment.day == calendar.monthrange(moment.year, moment.month)[1]
    return date(year, moment.month, last if end_of_month else min(moment.day, last))


class Facts:
    def __init__(self, db: Store, area: Area, name: str, start: date | None, end: date | None, synthetic: bool) -> None:
        self.db, self.area, self.name, self.synthetic = db, area, name, synthetic
        self.place = "the selected area" if area.bbox or area.polygon else area.state or (f"the {name}" if name.startswith(WITH_THE) else name)
        self.model = read_model(db)
        self.regions = regions_for(db, area)
        rows = time_series(db, area, None, None, "day")["series"] if self.regions else []
        self.days = {date.fromisoformat(row["period_start"]): row for row in rows}
        if not self.days:
            raise NothingToTell
        self.first, self.last = min(self.days), max(self.days)
        self.end = min(end or self.last, self.last)
        self.start = max(start or self.first, self.first, self.end - timedelta(LONGEST - 1) if start else shifted(self.end, 1) + timedelta(1))
        self.inside = [day for day in self.days if self.start <= day <= self.end]
        self.modis = sum(self.days[day]["modis"] or 0 for day in self.inside)
        self.viirs = sum(self.days[day]["viirs"] or 0 for day in self.inside)
        self.one = sum(self.days[day]["harmonized"] or 0 for day in self.inside)
        if self.one <= 0:
            raise NothingToTell
        self.has_viirs = any(self.days[day]["viirs"] is not None for day in self.inside)
        self.busiest_days = sorted(self.inside, key=lambda day: -(self.days[day]["harmonized"] or 0))[:10]
        self._months()
        self._years()
        self._frame()
        self._windows()
        self._places()
        self._heat()
        self.seasons = fire_seasons(db, area)
        self.steady = steady_cells(db, area)

    # Time

    def total(self, start: date, end: date) -> float | None:
        """The fire of a span on the common scale, or None when any of its days is not known."""
        rows = [self.days.get(start + timedelta(i)) for i in range((end - start).days + 1)]
        if any(row is None or row["harmonized"] is None for row in rows):
            return None
        return sum(row["harmonized"] for row in rows)

    def _months(self) -> None:
        self.month_rows = {}
        by_month = defaultdict(list)
        for day, row in self.days.items():
            by_month[(day.year, day.month)].append(row)
        for (year, month), rows in sorted(by_month.items()):
            entry = {name: sum(row[key] or 0 for row in rows) if any(row[key] is not None for row in rows) else None
                     for name, key in (("modis", "modis"), ("viirs", "viirs"), ("one", "harmonized"))}
            self.month_rows[(year, month)] = {**entry, "complete": len(rows) == calendar.monthrange(year, month)[1]}

    def usual_month(self, year: int, month: int) -> tuple[float | None, list[float]]:
        others = [row["one"] for (y, m), row in self.month_rows.items()
                  if m == month and y != year and row["complete"] and row["one"] is not None]
        return (median(others) if len(others) >= 5 else None), others

    def _years(self) -> None:
        self.year_rows = {}
        best: dict[int, date] = {}
        for day, row in self.days.items():
            if day.year not in best or (row["harmonized"] or 0) > (self.days[best[day.year]]["harmonized"] or 0):
                best[day.year] = day
        for year in sorted(best):
            rows = {month: row for (y, month), row in self.month_rows.items() if y == year}
            self.year_rows[year] = {
                "modis": sum(row["modis"] or 0 for row in rows.values()),
                "viirs": sum(row["viirs"] or 0 for row in rows.values()) if any(row["viirs"] is not None for row in rows.values()) else None,
                "one": sum(row["one"] or 0 for row in rows.values()),
                "complete": len(rows) == 12 and all(row["complete"] for row in rows.values()),
                "month": max(rows, key=lambda month: rows[month]["one"] or 0), "day": best[year]}

    def _windows(self) -> None:
        """The same dates in other years: what is usual for this period, in total and per map square."""
        self.windows: dict[int, float] = {}
        spans = {}
        for back in range(self.end.year - self.last.year - 1, self.end.year - self.first.year + 1):
            if back == 0:
                continue
            start, end = shifted(self.start, back), shifted(self.end, back)
            if start >= self.first and end <= self.last and (value := self.total(start, end)) is not None:
                self.windows[end.year], spans[end.year] = value, (start, end)
        enough = len(self.windows) >= 5
        self.usual = median(self.windows.values()) if enough else None
        self.window_cells = [self.squares(*span) for span in spans.values()] if self.usual else []

    # Place

    def turn(self, lon: float) -> float:
        """Longitudes of places on both sides of the 180 degree line run on past 180."""
        return lon + 360 if lon < self.cut else lon

    def _frame(self) -> None:
        """What the maps show: the area, or the country with everything that lies near its largest part."""
        self.cut = -181.0
        self.states = layout(self.area.region) if self.area.region and self.area.is_whole else None
        self.outlines = outlines(self.area.region) if self.area.region else {}
        if self.states:
            cells, numbers = cell_states(self.area.region)
            self.state_of = dict(zip(cells.tolist(), numbers.tolist(), strict=True))
        if self.area.extent:
            self.box = tuple(self.area.extent)
            if self.area.state:                        # the squares of a state reach over its border, the map need not
                points = [point for ring in self.outlines[self.area.state] for point in ring]
                self.box = (min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points))
            if self.box[2] > 180:
                self.cut = self.box[0]
            return
        rings = [polygon[0] for polygon in countries()[self.area.region]["polygons"]]
        if max(point[0] for ring in rings for point in ring) - min(point[0] for ring in rings for point in ring) > 180:
            east = [[point[0] % 360 for point in ring] for ring in rings]
            if max(map(max, east)) - min(map(min, east)) < 350:
                self.cut = 0.0
        frames = [(min(xs), min(ys), max(xs), max(ys)) for ring in rings
                  for xs, ys in [([self.turn(point[0]) for point in ring], [point[1] for point in ring])]]
        west, south, east, north = max(frames, key=lambda f: (f[2] - f[0]) * (f[3] - f[1]))
        grown = True
        while grown:
            grown, near = False, .3 * max(east - west, north - south)
            for a, b, c, d in frames:
                if (a < west or b < south or c > east or d > north) and a < east + near and c > west - near and b < north + near and d > south - near:
                    west, south, east, north, grown = min(a, west), min(b, south), max(c, east), max(d, north), True
        self.box = (west, south, east, north)

    def squares(self, start: date, end: date) -> list[dict]:
        cells = grid(self.db, self.area, start, end)
        if self.cut > -181:
            for cell in cells:
                cell["west"] = self.turn(cell["west"])
        return cells

    def part_of(self, cell: dict) -> str:
        """The state of a map square, or its side of the area where no states are drawn."""
        if self.states:
            number = self.state_of.get(round((cell["south"] + 90) / GRID) * COLUMNS + round((cell["west"] + 180) / GRID) % COLUMNS, 255)
            return "Elsewhere" if number == 255 else self.states.names[number]
        return self.sector(cell["west"] + GRID / 2, cell["south"] + GRID / 2)

    def part(self, lon: float, lat: float) -> str:
        """The state of a place, or its side of the area."""
        if self.states:
            number = int(self.states.at(np.asarray(lon), np.asarray(lat)))
            return "Elsewhere" if number == 255 else self.states.names[number]
        return self.sector(self.turn(lon), lat)

    def sector(self, lon: float, lat: float) -> str:
        west, south, east, north = self.box
        return SECTORS[min(2, max(0, int((lat - south) / (north - south) * 3)))][min(2, max(0, int((lon - west) / (east - west) * 3)))]

    def called(self, part: str) -> str:
        """A part as it is said in a sentence."""
        return part if self.states else f"the {part}"

    def _places(self) -> None:
        self.cells = self.squares(self.start, self.end)
        parts: Counter = Counter()
        for cell in self.cells:
            parts[self.part_of(cell)] += cell["harmonized"]
        self.parts = [(name, amount) for name, amount in parts.most_common() if amount > 0]
        # The busiest places: blocks of two degrees that do not touch each other, the fullest first.
        value = {(round(cell["west"] * 4), round(cell["south"] * 4)): cell["harmonized"] for cell in self.cells}
        ranked = []
        for x, y in value:
            if self.area.extent and len(value) > 64 and (x / 4 + 1 > self.box[2] or y / 4 + 1 > self.box[3]):
                continue
            ranked.append((sum(value.get((x + i, y + j), 0) for i in range(8) for j in range(8)), x, y))
        chosen: list[dict] = []
        for amount, x, y in sorted(ranked, reverse=True):
            if len(chosen) == 3 or amount <= 0:
                break
            if all(abs(x - place["x"]) > 12 or abs(y - place["y"]) > 12 for place in chosen):
                chosen.append({"x": x, "y": y, "west": x / 4, "south": y / 4, "one": amount})
        self.places = [place for place in chosen if place is chosen[0] or place["one"] >= self.one * .03]
        for place in self.places:
            inside: Counter = Counter()
            place["modis"] = place["viirs"] = 0
            for cell in self.cells:
                if self.in_block(place, cell):
                    inside[self.part_of(cell)] += cell["harmonized"]
                    place["modis"] += cell["modis"]
                    place["viirs"] += cell["viirs"]
            place["part"] = inside.most_common(1)[0][0]
            place["points"], place["months"] = [], {}
            if not self.area.extent:                   # a whole country is not read hot spot by hot spot, only these blocks
                west = place["west"] if place["west"] < 180 else place["west"] - 360
                block = Area(self.area.region, (west, place["south"], west + 2, min(90.0, place["south"] + 2)))
                for part in found_spots(self.db, block, self.start, self.end):
                    self._points(place, part)
        for year, month in sorted({(day.year, day.month) for day in self.inside}):
            begin, close = date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
            cells = self.squares(max(begin, self.start), min(close, self.end))
            for place in self.places:
                place["months"][(year, month)] = sum(cell["harmonized"] for cell in cells if self.in_block(place, cell))

    @staticmethod
    def in_block(place: dict, cell: dict) -> bool:
        return place["west"] <= cell["west"] < place["west"] + 2 and place["south"] <= cell["south"] < place["south"] + 2

    def _points(self, place: dict, part: spots.Spots) -> None:
        lon, lat = part.lon / spots.STEPS - 180, part.lat / spots.STEPS - 90
        lon = np.where(lon < self.cut, lon + 360, lon)
        near = (lon >= place["west"]) & (lon < place["west"] + 2) & (lat >= place["south"]) & (lat < place["south"] + 2)
        power = np.where(part.power == spots.NO_POWER, 0, part.power)[near] / 100
        place["points"] += [(x, y, "MODIS" if satellite < 2 else "VIIRS", heat) for x, y, satellite, heat in
                            zip(lon[near].tolist(), lat[near].tolist(), part.satellite[near].tolist(), power.tolist(), strict=True)]

    # Heat

    def _heat(self) -> None:
        """Satellites, day and night, and heat. A country has these added up by day, so only a few days are read one by one."""
        self.satellites, self.night = Counter(), Counter()
        heat: dict = defaultdict(lambda: [0, 0])
        strongest: list[tuple] = []

        def keep(part: spots.Spots) -> None:
            power = part.power.astype(float)
            power[part.power == spots.NO_POWER] = -1
            for i in (-power).argsort()[:10].tolist():
                if power[i] >= 0:
                    minute = int(part.minute[i])
                    strongest.append((float(power[i]) / 100, f"{from_day(int(part.day[i]))}T{minute // 60:02d}:{minute % 60:02d}", float(part.lat[i]) / spots.STEPS - 90,
                                      float(part.lon[i]) / spots.STEPS - 180, SATELLITE_NAMES[int(part.satellite[i])], "N" if part.night[i] else "D"))

        if self.area.is_whole:
            hottest: dict[date, int] = {}
            for day, code, dark, count, total, measured, most in self.db.execute(
                    """SELECT day, satellite, daynight, n, power_sum, power_n, power_max FROM day_count
                       WHERE region_id = ANY(%s) AND day BETWEEN %s AND %s""", (self.regions, to_day(self.start), to_day(self.end))):
                moment, name = from_day(day), CODES[code]
                sensor = "MODIS" if name in MODIS else "VIIRS"
                self.satellites[name] += count
                self.night[(sensor, dark)] += count
                entry = heat[(sensor, moment.year, moment.month)]
                entry[0] += int(total)
                entry[1] += int(measured)
                hottest[moment] = max(hottest.get(moment, 0), most if measured else 0)
            for day in sorted(hottest, key=lambda day: -hottest[day])[:10]:
                for part in found_spots(self.db, self.area, day, day):
                    keep(part)
        else:
            for part in found_spots(self.db, self.area, self.start, self.end):
                for place in self.places:
                    self._points(place, part)
                keep(part)
                months, measured = part.month, part.power != spots.NO_POWER
                for number, name in enumerate(SATELLITE_NAMES):
                    mine = part.satellite == number
                    sensor, dark = "MODIS" if name in MODIS else "VIIRS", int((mine & (part.night > 0)).sum())
                    self.satellites[name] += int(mine.sum())
                    self.night[(sensor, "N")] += dark
                    self.night[(sensor, "D")] += int(mine.sum()) - dark
                    for month in np.unique(months[mine & measured]).tolist():
                        own = mine & measured & (months == month)
                        entry = heat[(sensor, month // 12, month % 12 + 1)]
                        entry[0] += int(part.power[own].sum())
                        entry[1] += int(own.sum())
        self.heat_months = {key: total / 100 / count for key, (total, count) in heat.items() if count}
        self.strongest = sorted(set(strongest), reverse=True)[:10]
