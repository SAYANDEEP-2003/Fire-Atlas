"""The region report: a richly illustrated PDF with the facts of one region and period, in plain words."""
from __future__ import annotations

import calendar
import io
import math
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from reportlab.lib.colors import Color, HexColor, linearlyInterpolatedColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import registerFont, registerFontFamily, stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from fireatlas.areas import countries

FONTS = Path(__file__).with_name("fonts")
W, H = 595.0, 842.0
LEFT, RIGHT = 44.0, 551.0
WIDE = RIGHT - LEFT
PAPER, INK, SOFT, FAINT, RULE = map(HexColor, ("#fbf8f1", "#23201c", "#5b5145", "#8b7f6e", "#d8cfbe"))
ACCENT, NAVY, SAND, NIGHT, LAND, EDGE = map(HexColor, ("#c2410c", "#1d2433", "#f3ecdf", "#0b1521", "#1b2a3b", "#4a6680"))
ONE, MODIS, VIIRS = map(HexColor, ("#d9541a", "#5b54c9", "#0f8a76"))
EMBER = ("#4a1f1c", "#7a2c1f", "#b5431f", "#e8692a", "#ff9f4a", "#ffe9b0")
COOL, WARM = ("#22405f", "#3f8ddb", "#a9d4ff"), ("#6b2a17", "#e8692a", "#ffc98a")
SHORT = [calendar.month_abbr[m] for m in range(1, 13)]
LONG = [calendar.month_name[m] for m in range(1, 13)]


def ramp(stops, share: float) -> Color:
    position = min(1.0, max(0.0, share)) * (len(stops) - 1)
    index = min(len(stops) - 2, int(position))
    return linearlyInterpolatedColor(HexColor(stops[index]), HexColor(stops[index + 1]), 0, 1, position - index)


def num(value: float | None, digits: int = 0) -> str:
    return "–" if value is None else f"{value:,.{digits}f}"


def percent(value: float | None) -> str:
    if value is not None and round(value) == 0:
        return "0%"
    return "–" if value is None else f"{'+' if value >= 0 else '−'}{abs(value):.0f}%"


def day_name(day: date, year: bool = True) -> str:
    return f"{day.day} {LONG[day.month - 1]}" + (f" {day.year}" if year else "")


def year_day(text: str) -> str:
    return f"{int(text[3:])} {LONG[int(text[:2]) - 1]}"


def capital(text: str) -> str:
    return text[0].upper() + text[1:]


def more_less(value: float) -> str:
    return "about as much fire as" if abs(value) < 3 else f"{abs(value):.0f}% {'more' if value > 0 else 'less'} fire than"


def place_name(lat: float, lon: float) -> str:
    lon = lon - 360 if lon > 180 else lon
    return f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"


def nice_top(value: float) -> float:
    if value <= 0:
        return 1.0
    size = 10 ** math.floor(math.log10(value))
    return next(step * size for step in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if step * size >= value)


class Report:
    def __init__(self, facts):
        self.f = facts
        self.buffer = io.BytesIO()
        self.c = Canvas(self.buffer, pagesize=(W, H), pageCompression=1)
        self.c.setTitle(f"{facts.name}: fires from {day_name(facts.start)} to {day_name(facts.end)}")
        self.c.setAuthor("Fire Atlas")
        self.c.setCreator("Fire Atlas")
        self.c.setProducer("Fire Atlas")
        self.c.setSubject("MODIS and VIIRS hot spots on one scale")
        self.page = 0
        self.figure = 0
        registerFontFamily("Caladea", normal="Caladea", bold="Caladea-Bold", italic="Caladea-Italic", boldItalic="Caladea-Bold")
        registerFontFamily("Archivo", normal="Archivo", bold="Archivo-Bold", italic="Archivo", boldItalic="Archivo-Bold")

    # Small drawing helpers. All positions count from the top of the page, as a reader does.
    def text(self, x, y, value, size=9.0, font="Archivo", color=INK, align="left", width=None):
        self.c.setFillColor(color)
        if width:
            while stringWidth(value, font, size) > width and size > 5:
                size -= .25
        self.c.setFont(font, size)
        {"left": self.c.drawString, "right": self.c.drawRightString, "center": self.c.drawCentredString}[align](x, H - y, value)

    def para(self, x, y, width, value, size=10.6, font="Caladea", color=INK, lead=1.42) -> float:
        style = ParagraphStyle("p", fontName=font, fontSize=size, leading=size * lead, textColor=color)
        block = Paragraph(value, style)
        _, height = block.wrap(width, 2000)
        block.drawOn(self.c, x, H - y - height)
        return y + height

    def box(self, x, y, w, h, fill=None, radius=0.0, stroke=None, line=.6):
        self.c.setLineWidth(line)
        if fill is not None:
            self.c.setFillColor(fill)
        if stroke is not None:
            self.c.setStrokeColor(stroke)
        if radius:
            self.c.roundRect(x, H - y - h, w, h, radius, fill=int(fill is not None), stroke=int(stroke is not None))
        else:
            self.c.rect(x, H - y - h, w, h, fill=int(fill is not None), stroke=int(stroke is not None))

    def line(self, x1, y1, x2, y2, color=RULE, width=.6, dash=None):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(width)
        self.c.setDash(dash or [])
        self.c.line(x1, H - y1, x2, H - y2)
        self.c.setDash([])

    def caption(self, y, value, x=LEFT, width=WIDE) -> float:
        self.figure += 1
        return self.para(x, y, width, f'<font color="#c2410c"><b>Picture {self.figure}.</b></font> {value}', 8.2, "Archivo", SOFT, 1.4)

    def heading(self, x, y, value) -> float:
        self.text(x, y + 10, value, 11.5, "Archivo-Bold", ACCENT)
        return y + 17

    def new_page(self, title: str, lead: str) -> float:
        if self.page:
            self.c.showPage()
        self.page += 1
        self.box(0, 0, W, H, PAPER)
        self.text(LEFT, 34, self.f.name.upper(), 7.6, "Archivo-SemiBold", FAINT)
        self.text(RIGHT, 34, f"{day_name(self.f.start)} to {day_name(self.f.end)}".upper(), 7.6, "Archivo-SemiBold", FAINT, "right")
        self.line(LEFT, 41, RIGHT, 41)
        credit = "Made-up demo data in the form of NASA hot spots. Not NASA observations." if self.f.synthetic else "Hot spots: NASA FIRMS, MODIS and VIIRS."
        self.text(LEFT, H - 22, f"{credit} Outlines: Natural Earth.", 7.4, "Archivo", FAINT)
        self.text(RIGHT, H - 22, str(self.page), 8.6, "Archivo-SemiBold", FAINT, "right")
        top = 50.0
        if self.f.synthetic:
            self.box(LEFT, 48, WIDE, 17, HexColor("#ffe2b0"), 4)
            self.text(LEFT + 9, 59.8, "MADE-UP DEMO DATA. These fires are invented and are not NASA observations.", 8, "Archivo-Bold", HexColor("#7a3b00"))
            top = 72.0
        self.text(LEFT, top + 33, title, 31, "Archivo-Bold", INK, width=WIDE)
        return self.para(LEFT, top + 43, WIDE, f"<i>{lead}</i>", 12.6, "Caladea-Italic", SOFT, 1.36) + 11

    def table(self, x, y, widths, head, rows, size=8.4, row=15.2, colors=None, align=None) -> float:
        total = sum(widths)
        self.box(x, y, total, row + 2, NAVY, 3)
        align = align or ["left"] + ["right"] * (len(widths) - 1)
        def put(values, at, font, color):
            left = x
            for i, (value, width) in enumerate(zip(values, widths, strict=True)):
                ink = (colors or {}).get(i, color) if color is INK else color
                place = left + 7 if align[i] == "left" else left + width - 7
                self.text(place, at, str(value), size, font if i else ("Archivo-SemiBold" if color is INK else font), ink, align[i], width - 9)
                left += width
        put(head, y + row / 2 + 4.2, "Archivo-Bold", HexColor("#ffffff"))
        y += row + 2
        for values in rows:
            put(values, y + row / 2 + 3, "Archivo", INK)
            y += row
            self.line(x, y, x + total, y, RULE, .5)
        return y

    # Charts
    def scale(self, x, y, w, h, top, unit=""):
        steps = {1: 5, 1.5: 3, 2: 4, 2.5: 5, 3: 3, 4: 4, 5: 5, 6: 3, 8: 4}[round(top / 10 ** math.floor(math.log10(top)), 1)]
        for i in range(steps + 1):
            value, at = top * i / steps, y + h - h * i / steps
            self.line(x, at, x + w, at, RULE, .5)
            label = f"{value / 1000:g}k" if top >= 10000 and i else f"{round(value, 3):,g}"
            self.text(x - 5, at + 2.6, label + (unit if i == steps else ""), 7, "Archivo", FAINT, "right")

    def bars(self, x, y, w, h, groups, top, gap=.24):
        """Groups of bars. Each group is a list of (value, colour)."""
        step = w / len(groups)
        for i, group in enumerate(groups):
            size = step * (1 - gap) / len(group)
            for k, (value, color) in enumerate(group):
                if value:
                    height = max(.7, min(1, value / top) * h)
                    self.box(x + i * step + step * gap / 2 + k * size, y + h - height, size * (.92 if len(group) > 1 else 1), height, color)

    def legend(self, x, y, items) -> float:
        for color, label in items:
            self.box(x, y - 6.5, 8, 8, color, 2)
            self.text(x + 12, y, label, 8.2, "Archivo", SOFT)
            x += 12 + stringWidth(label, "Archivo", 8.2) + 16
        return x

    # Maps
    def view(self, x, y, w, h, box, pad=.05):
        """A flat map of the box, centred in the frame. Returns the function from lon and lat to the page."""
        west, south, east, north = box
        north, south = min(84, north), max(-84, south)
        up = lambda lat: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))
        dx, dy = max(.5, east - west) * (1 + 2 * pad), max(.5, up(north) - up(south)) * (1 + 2 * pad)
        k = min(w / dx, h / dy)
        cx, cy = (west + east) / 2, (up(north) + up(south)) / 2
        go = lambda lon, lat: (x + w / 2 + (lon - cx) * k, y + h / 2 - (up(max(-84, min(84, lat))) - cy) * k)
        go.k, go.frame = k, (x, y, w, h)
        reach = (cx - w / 2 / k, cx + w / 2 / k)
        go.lon, go.up = reach, (cy - h / 2 / k, cy + h / 2 / k)
        go.mercator = up
        return go

    def open_map(self, go, radius=8):
        x, y, w, h = go.frame
        self.c.saveState()
        path = self.c.beginPath()
        path.roundRect(x, H - y - h, w, h, radius)
        self.c.clipPath(path, stroke=0)
        self.box(x, y, w, h, NIGHT)
        mine = self.f.area.region
        for own in (False, True):
            path = self.c.beginPath()
            for (code, country), turn in ((item, turn) for item in countries().items() for turn in ((0, 360) if go.lon[1] > 180 else (0,))):
                if (code == mine) != own:
                    continue
                west, south, east, north = country["bbox"]
                if east + turn < go.lon[0] or west + turn > go.lon[1] or go.mercator(max(-84, min(84, north))) < go.up[0] or go.mercator(max(-84, min(84, south))) > go.up[1]:
                    continue
                for polygon in country["polygons"]:
                    last = None
                    for lon, lat in polygon[0]:
                        px, py = go(lon + turn, lat)
                        if last is None:
                            path.moveTo(px, H - py)
                        elif abs(px - last[0]) + abs(py - last[1]) > .7:
                            path.lineTo(px, H - py)
                        else:
                            continue
                        last = (px, py)
                    path.close()
            self.c.setFillColor(HexColor("#22364a") if own else HexColor("#142130"))
            self.c.setStrokeColor(EDGE if own else HexColor("#2c4055"))
            self.c.setLineWidth(.7 if own else .4)
            self.c.drawPath(path, fill=1, stroke=1)
        self.edges(go, HexColor("#4a6680"), .45)

    def edges(self, go, color, width):
        """The states of a country, or the line around the chosen state or drawing."""
        f = self.f
        chosen = [f.area.polygon] if f.area.polygon else f.outlines.get(f.area.state, []) if f.area.state else [ring for rings in f.outlines.values() for ring in rings] if f.states else []
        path = self.c.beginPath()
        for ring in chosen:
            last = None
            for lon, lat in (*ring, ring[0]):
                px, py = go(f.turn(lon), lat)
                if last is None or abs(px - last[0]) > 200:
                    path.moveTo(px, H - py)
                elif abs(px - last[0]) + abs(py - last[1]) > .7:
                    path.lineTo(px, H - py)
                else:
                    continue
                last = (px, py)
        self.c.setStrokeColor(color if f.states else HexColor("#f3efe6"))
        self.c.setLineWidth(width if f.states else 1.1)
        self.c.drawPath(path, fill=0, stroke=1)

    def close_map(self):
        self.c.setFillAlpha(1)
        self.c.restoreState()

    @staticmethod
    def cell(go, size):
        """A hexagon is never smaller than the squares the record is kept in, or empty stripes would show."""
        return max(size, go.k * .25 * .66)

    @staticmethod
    def in_hexagons(go, cells, size) -> dict[tuple[int, int], float]:
        """Adds map squares up in hexagons on the page. Each square is shared out by its four quarters."""
        sums: dict[tuple[int, int], float] = {}
        wide, tall = size * math.sqrt(3), size * 1.5
        for lon, lat, amount in cells:
            for dx in (.0625, .1875):
                for dy in (.0625, .1875):
                    px, py = go(lon + dx, lat + dy)
                    near = []
                    for row in (math.floor(py / tall), math.floor(py / tall) + 1):
                        column = round(px / wide - (row % 2) / 2)
                        near.append(((px - (column + (row % 2) / 2) * wide) ** 2 + (py - row * tall) ** 2, column, row))
                    _, column, row = min(near)
                    sums[(column, row)] = sums.get((column, row), 0) + amount / 4
        return sums

    def honeycomb(self, sums, size, stops=EMBER, top=None, signed=False):
        """Draws the hexagons. More fire gives a stronger and denser colour."""
        wide, tall = size * math.sqrt(3), size * 1.5
        if top is None:
            ordered = sorted(abs(v) for v in sums.values())
            top = ordered[int(len(ordered) * .985)] if ordered else 1
        for (column, row), value in sorted(sums.items(), key=lambda item: abs(item[1])):
            share = math.sqrt(min(1, abs(value) / top)) if top else 0
            if share < (.16 if signed else .02):
                continue
            px, py = (column + (row % 2) / 2) * wide, row * tall
            colors = (WARM if value > 0 else COOL) if signed else stops
            self.c.setFillColor(ramp(colors, share if signed else .08 + .92 * share))
            self.c.setFillAlpha(.35 + .65 * share)
            path = self.c.beginPath()
            for i in range(6):
                angle = math.radians(60 * i + 30)
                point = (px + size * .93 * math.cos(angle), H - py - size * .93 * math.sin(angle))
                path.lineTo(*point) if i else path.moveTo(*point)
            path.close()
            self.c.drawPath(path, fill=1, stroke=0)
        self.c.setFillAlpha(1)
        return top

    def map_key(self, x, y, left, right, stops=EMBER, width=104):
        self.box(x, y, width + 20, 31, HexColor("#0c141f"), 6, HexColor("#2a3d52"))
        for i in range(40):
            self.box(x + 10 + i * width / 40, y + 7, width / 40 + .3, 6, ramp(stops, i / 39))
        self.text(x + 10, y + 24, left, 7.4, "Archivo", HexColor("#c2cad4"))
        self.text(x + 10 + width, y + 24, right, 7.4, "Archivo", HexColor("#c2cad4"), "right")

    def tag(self, x, y, value, size=9):
        width = stringWidth(value, "Archivo-Bold", size) + 14
        self.box(x, y, width, size + 9, HexColor("#0c141f"), (size + 9) / 2, HexColor("#3d5a73"))
        self.text(x + 7, y + size + 3, value, size, "Archivo-Bold", HexColor("#f3efe6"))

    def fact_box(self, x, y, w, title, rows, row=21) -> float:
        height = 32 + row * len(rows) + 5
        self.box(x, y, w, height, NAVY, 7)
        self.text(x + 15, y + 20, title.upper(), 8.4, "Archivo-Bold", HexColor("#ffb35c"))
        at = y + 28
        for label, value in rows:
            self.line(x + 15, at, x + w - 15, at, HexColor("#3a4357"), .5)
            self.text(x + 15, at + 14, label, 9, "Archivo", HexColor("#c9c6bd"))
            self.text(x + w - 15, at + 14, value, 9.4, "Archivo-Bold", HexColor("#ffffff"), "right", w - 40 - stringWidth(label, "Archivo", 9))
            at += row
        return y + height

    # The pages
    def make(self) -> bytes:
        f = self.f
        self.opening()
        self.three_records()
        if len([y for y, r in f.year_rows.items() if r["complete"]]) >= 5 and f.last >= date(2014, 12, 31):
            self.since_the_start()
        self.where()
        self.busiest_places()
        if f.seasons.get("available") and f.seasons["seasons"]:
            self.season()
        self.day_by_day()
        self.month_by_month()
        if f.usual:
            self.against_usual()
        self.heat()
        if f.steady["cells"]:
            self.all_year()
        self.every_year()
        self.c.save()
        return self.buffer.getvalue()

    def opening(self):
        f = self.f
        y = self.new_page(f.name, f"Where, when and how much it burned from {day_name(f.start)} to {day_name(f.end)}, as seen from space.")
        go = self.view(LEFT, y, WIDE, 368, f.box, .03)
        self.open_map(go)
        size = self.cell(go, 5)
        self.honeycomb(self.in_hexagons(go, [(c["west"], c["south"], c["harmonized"]) for c in f.cells], size), size)
        self.map_key(LEFT + 12, y + 368 - 43, "Little fire", "Much fire")
        self.close_map()
        y = self.caption(y + 375, f"All fire in {f.place} in this period. Each cell of the honeycomb adds up the hot spots inside it. The brighter the cell, the more fire.") + 12
        lead = f.called(f.parts[0][0])
        change = (f.one / f.usual - 1) * 100 if f.usual else None
        column = 246
        after = self.para(LEFT, y, column, (
            f"Satellites that pass over {f.place} every day look for heat. A place that is much hotter than the ground around it is "
            f"called a <b>hot spot</b>, and most hot spots are fires. In this period {f.place} had <b>{num(f.one)} hot spots</b>, with every "
            f"satellite counted on one scale." + (f" That is <b>{more_less(change)}</b> a usual year." if change is not None and f.end - f.start > timedelta(360) else
                                                  f" That is <b>{more_less(change)}</b> usual for these dates." if change is not None else ""))
            + "", 11)
        yy = self.para(LEFT, max(y + 104, after + 7), column, (
            f"The part with the most fire was <b>{lead}</b>, with {f.parts[0][1] / f.one * 100:.0f}% of the total. The busiest day was "
            f"<b>{day_name(f.busiest_days[0])}</b>, with {num(f.days[f.busiest_days[0]]['harmonized'])} hot spots."), 11)
        inside = [((d.year, d.month)) for d in f.inside]
        months = sorted(set(inside), key=lambda key: -(f.month_rows[key]["one"] or 0))
        rows = [("Hot spots on one scale", num(f.one)), ("Seen by MODIS", num(f.modis)), ("Seen by VIIRS", num(f.viirs) if f.has_viirs else "not flying yet")]
        if change is not None:
            rows.append(("Against usual", percent(change)))
            rows.append(("Place among years", f"{sum(v > f.one for v in f.windows.values()) + 1} of {len(f.windows) + 1}"))
        rows += [("Busiest month", f"{LONG[months[0][1] - 1]} {months[0][0]}"), ("Busiest day", day_name(f.busiest_days[0]))]
        if f.seasons.get("available") and f.seasons["seasons"]:
            season = f.seasons["seasons"][0]
            rows.append(("Usual fire season", f"{year_day(season['start']['usual'])} to {year_day(season['end']['usual'])}"))
        self.fact_box(LEFT + column + 21, y + 2, WIDE - column - 21, "At a glance", rows)
        return yy

    def three_records(self):
        f = self.f
        ratio = f.viirs / f.modis if f.modis else None
        y = self.new_page("One place, three counts", f"The same fires in {f.place}, counted by MODIS, by VIIRS, and by both on one scale.")
        w, h = (WIDE - 24) / 3, 178
        for i, (label, key, amount, color, stops) in enumerate((
                ("MODIS", "modis", f.modis, MODIS, ("#241f45", "#4a43a0", "#8f8bff", "#dedcff")), ("VIIRS", "viirs", f.viirs, VIIRS, ("#0f2f2c", "#14695c", "#1fc4a6", "#ccfff4")), ("One scale", "harmonized", f.one, ONE, EMBER))):
            x = LEFT + i * (w + 12)
            go = self.view(x, y, w, h, f.box, .03)
            self.open_map(go, 7)
            size = self.cell(go, 2.9)
            self.honeycomb(self.in_hexagons(go, [(c["west"], c["south"], c[key] or 0) for c in f.cells], size), size, stops)
            self.close_map()
            self.text(x, y + h + 21, label, 12.5, "Archivo-Bold", color)
            self.text(x, y + h + 45, num(amount), 24, "Archivo-Bold")
            self.text(x, y + h + 58, ("hot spots, " + ("Terra and Aqua" if i == 0 else "Suomi NPP and NOAA-20")) if i < 2 else "hot spots, both together", 8.4, "Archivo", SOFT)
        y = self.caption(y + h + 72, "The three maps show the same ground and the same dates. Each has its own colours, so that all three can be read.") + 14
        half = (WIDE - 26) / 2
        a = self.heading(LEFT, y, "MODIS, the older eye")
        a = self.para(LEFT, a, half, "MODIS is a camera for heat on two NASA satellites, Terra and Aqua. It has watched fires since the year 2000. It sees the ground in squares about 1 km wide, so a small fire can stay hidden.") + 9
        a = self.heading(LEFT, a, "VIIRS, the sharper eye")
        a = self.para(LEFT, a, half, "VIIRS is the newer camera, on Suomi NPP since 2012 and on NOAA-20 since 2018. Its squares are about 375 m wide. It finds small fires that MODIS misses, and it can count one large fire many times.")
        x = LEFT + half + 26
        b = self.heading(x, y, "Why the numbers differ")
        b = self.para(x, b, half, (f"The fires are the same, but the eyes are not. In this period VIIRS counted <b>{ratio:.1f} hot spots for each one</b> that MODIS counted. " if ratio else "")
                      + "More hot spots from VIIRS do not mean more fire." if f.has_viirs else "VIIRS was not flying yet in this period, so only MODIS could count these fires. The VIIRS map is empty for that reason, and not because nothing burned.") + 9
        b = self.heading(x, b, "What one scale does")
        b = self.para(x, b, half, "VIIRS finds more hot spots, so on one scale each of them counts for less: only as much as it is worth in MODIS hot spots. Then a day in 2003 can stand beside a day in " + f"{f.last.year}.")
        y = max(a, b) + 16
        rows = []
        keys = sorted({(d.year, d.month) for d in f.inside})
        top = nice_top(max(max(f.month_rows[k]["modis"] or 0, f.month_rows[k]["viirs"] or 0) for k in keys))
        left, wide = LEFT + 26, WIDE - 26
        height = H - 50 - y - 58
        self.legend(LEFT, y + 6, [(MODIS, "MODIS"), (VIIRS, "VIIRS"), (ONE, "One scale")])
        y += 20
        self.scale(left, y, wide, height, top)
        keys = keys if len(keys) <= 36 else keys[-36:]
        self.bars(left, y, wide, height, [[(f.month_rows[k]["modis"], MODIS), (f.month_rows[k]["viirs"], VIIRS), (f.month_rows[k]["one"], ONE)] for k in keys], top)
        for i, (year, month) in enumerate(keys):
            if len(keys) <= 14 or i % 3 == 0:
                self.text(left + (i + .5) * wide / len(keys), y + height + 11, SHORT[month - 1] + (f" {year}" if i == 0 or month == 1 else ""), 7.4, "Archivo", FAINT, "center")
        self.caption(y + height + 19, "Each month in all three counts. MODIS and the one scale stay close together." + (" VIIRS stands far above them." if f.has_viirs else ""))
        return rows

    def since_the_start(self):
        f = self.f
        years = sorted(f.year_rows)
        full = [y for y in years if f.year_rows[y]["complete"]]
        early = [y for y in full if y <= 2011]
        late = [y for y in full if y >= 2020]
        y = self.new_page("What really changed", f"New satellites make {f.place} look as if it burns far more than before. On one scale the picture is different.")
        mean = lambda group, key: sum((f.year_rows[v]["modis"] + (f.year_rows[v]["viirs"] or 0)) if key == "raw" else f.year_rows[v]["one"] for v in group) / len(group)
        left, wide, height = LEFT + 26, WIDE - 26, 176
        raw_top = nice_top(max(r["modis"] + (r["viirs"] or 0) for r in f.year_rows.values()))
        y = self.heading(LEFT, y, "If you simply add MODIS and VIIRS together") + 6
        self.scale(left, y, wide, height, raw_top)
        step = wide / len(years)
        for i, year in enumerate(years):
            row = f.year_rows[year]
            a = row["modis"] / raw_top * height
            b = (row["viirs"] or 0) / raw_top * height
            x = left + i * step + step * .12
            self.box(x, y + height - a, step * .76, a, MODIS)
            if b:
                self.box(x, y + height - a - b, step * .76, b - .6, VIIRS)
        for year, label in ((2012, "VIIRS starts on Suomi NPP"), (2018, "NOAA-20 joins")):
            if year in f.year_rows:
                x = left + years.index(year) * step
                self.line(x, y - 2, x, y + height, INK, .7, [2, 2])
                self.text(x - 4, y + 8 if year == 2012 else y + 8, label, 8, "Archivo-SemiBold", INK, "right")
        self.year_axis(left, y + height, step, years)
        self.legend(LEFT, y + height + 27, [(MODIS, "MODIS"), (VIIRS, "VIIRS")])
        y = self.caption(y + height + 35, f"All hot spots per year in {f.place}, as the satellites sent them. The jumps come when new satellites start to look.") + 14
        y = self.heading(LEFT, y, "The same years on one scale") + 6
        top = nice_top(max(r["one"] for r in f.year_rows.values()))
        self.scale(left, y, wide, height, top)
        self.bars(left, y, wide, height, [[(f.year_rows[v]["one"], ONE if f.year_rows[v]["complete"] else HexColor("#eeb79b"))] for v in years], top)
        self.year_axis(left, y + height, step, years)
        partial = [str(v) for v in years if not f.year_rows[v]["complete"]]
        y = self.caption(y + height + 19, "Fire per year, with every satellite on one scale." + (" Until July 2002 only one MODIS satellite was flying, so those years are raised to match." if (f.model or {}).get("terra_only_scaled") and f.first.year < 2002 else "") + (f" The pale years, {' and '.join(partial)}, have days missing." if partial else "")) + 14
        if early and late:
            raw, one = mean(late, "raw") / mean(early, "raw"), (mean(late, "one") / mean(early, "one") - 1) * 100
            half = (WIDE - 20) / 2
            span_a, span_b = f"{early[0]} to {early[-1]}", f"{late[0]} to {late[-1]}"
            for x, color, big, words in ((LEFT, VIIRS, f"{raw:.1f} times", f"What the raw counts seem to say: that {f.place} had {raw:.1f} times as many fires a year in {span_b} as in {span_a}."),
                                         (LEFT + half + 20, ONE, "About the same" if abs(one) < 5 else percent(one), f"What really happened between the same years, on one scale: {'almost no change' if abs(one) < 5 else 'more fire' if one > 0 else 'less fire'}.")):
                self.box(x, y, half, 92, SAND, 6)
                self.box(x, y, half, 3, color)
                self.text(x + 14, y + 35, big, 24, "Archivo-Bold", color)
                self.para(x + 14, y + 43, half - 28, words, 9.4, "Archivo", INK, 1.38)

    def year_axis(self, x, y, step, years):
        for i, year in enumerate(years):
            if len(years) <= 14 or year % 5 == 0 or i == len(years) - 1 and year % 5 > 1:
                self.text(x + (i + .5) * step, y + 11, str(year), 7.4, "Archivo", FAINT, "center")

    def where(self):
        f = self.f
        y = self.new_page("Where it burned", f"{capital(f.called(f.parts[0][0]))} had the most fire, with {f.parts[0][1] / f.one * 100:.0f}% of the total.")
        height = 408
        go = self.view(LEFT, y, WIDE, height, f.box, .02)
        self.open_map(go)
        size = self.cell(go, 5.6)
        self.honeycomb(self.in_hexagons(go, [(c["west"], c["south"], c["harmonized"]) for c in f.cells], size), size)
        west, south, east, north = f.box
        if f.states:
            self.edges(go, HexColor("#a9c0d3"), .6)
        for i in () if f.states else (1, 2):
            a, b = go(west + (east - west) * i / 3, south), go(west + (east - west) * i / 3, north)
            self.line(a[0], y, b[0], y + height, HexColor("#6d8aa3"), .5, [1.5, 3])
            a = go(west, south + (north - south) * i / 3)
            self.line(LEFT, a[1], RIGHT, a[1], HexColor("#6d8aa3"), .5, [1.5, 3])
        for number, place in enumerate(f.places, 1):
            a, b = go(place["west"], place["south"] + 2), go(place["west"] + 2, place["south"])
            self.c.setStrokeColor(HexColor("#f3efe6"))
            self.c.setLineWidth(1.1)
            self.c.rect(a[0], H - b[1], b[0] - a[0], b[1] - a[1], fill=0, stroke=1)
            self.c.setFillColor(HexColor("#f3efe6"))
            self.c.circle(b[0] + 9, H - a[1] + 1, 7.5, fill=1, stroke=0)
            self.text(b[0] + 9, a[1] + 2.2, str(number), 9, "Archivo-Bold", NAVY, "center")
        self.map_key(LEFT + 12, y + height - 43, "Little fire", "Much fire")
        self.close_map()
        y = self.caption(y + height + 7, (f"{f.name} with its states or provinces. " if f.states else f"{capital(f.place)} in nine parts. ") + (f"The boxes 1 to {len(f.places)} are the busiest places" if len(f.places) > 1 else "The box is the busiest place") + ", shown close up on the next page.") + 12
        top = f.parts[0][1]
        for name, amount in f.parts[:9]:
            share = amount / f.one * 100
            self.text(LEFT, y + 10, capital(name), 9.6, "Archivo-SemiBold", width=116)
            self.box(LEFT + 122, y + 2, 256, 11, SAND, 2)
            self.box(LEFT + 122, y + 2, max(1.5, 256 * amount / top), 11, ONE, 2)
            self.text(LEFT + 445, y + 10.5, num(amount), 9.4, "Archivo", INK, "right")
            self.text(RIGHT, y + 10.5, "under 1%" if share < 1 else f"{share:.0f}%", 9.4, "Archivo-Bold", INK, "right")
            y += 18.4
        if len(f.parts) > 9:
            self.text(LEFT, y + 8, f"The other {len(f.parts) - 9} together: {sum(amount for _, amount in f.parts[9:]) / f.one * 100:.1f}%", 7.8, "Archivo", SOFT)
        self.text(LEFT + 445, y + 8, "hot spots", 7.4, "Archivo", FAINT, "right")
        self.text(RIGHT, y + 8, "of all fire", 7.4, "Archivo", FAINT, "right")

    def busiest_places(self):
        f = self.f
        y = self.new_page("The busiest places", ("Three areas" if len(f.places) == 3 else "Two areas" if len(f.places) == 2 else "One area") + f" of about 200 km by 200 km, with {'its' if len(f.places) == 1 else 'their'} single hot spots.")
        size, gap = 191, 19
        for number, place in enumerate(f.places, 1):
            box = (place["west"], place["south"], place["west"] + 2, place["south"] + 2)
            go = self.view(LEFT, y, size + 20, size, box, .01)
            self.open_map(go, 7)
            for sensor, color in (("VIIRS", HexColor("#1fa98f")), ("MODIS", HexColor("#9d99ff"))):
                self.c.setFillColor(color)
                self.c.setFillAlpha(.5 if sensor == "VIIRS" else .75)
                points = [p for p in place["points"] if p[2] == sensor]
                for lon, lat, _, heat in points[::max(1, math.ceil(len(points) / 3000))]:
                    px, py = go(lon, lat)
                    self.c.circle(px, H - py, .55 + min(1.5, math.log10(1 + heat) * .6), fill=1, stroke=0)
            self.c.setFillAlpha(1)
            self.tag(LEFT + 9, y + 9, f"{number}")
            self.close_map()
            x = LEFT + size + 40
            wide = RIGHT - x
            best = max(place["months"], key=lambda key: place["months"][key])
            self.text(x, y + 14, f"In {f.called(place['part'])}", 14, "Archivo-Bold", width=wide)
            self.text(x, y + 28, f"Around {place_name(place['south'] + 1, place['west'] + 1)}", 8.8, "Archivo", SOFT)
            share = place["months"][best] / (sum(place["months"].values()) or 1) * 100
            after = self.para(x, y + 36, wide, (
                f"<b>{num(place['one'])} hot spots</b> on one scale, which is {place['one'] / f.one * 100:.0f}% of all fire in {f.place}. MODIS counted {num(place['modis'])} here and VIIRS "
                f"{num(place['viirs'])}. The busiest month was {LONG[best[1] - 1]} {best[0]}, with {share:.0f}% of the fire of this place."), 10.2)
            keys = sorted({(d.year, d.month) for d in f.inside})[-24:]
            height = y + size - after - 26
            top = max(place["months"].values()) or 1
            self.bars(x, after + 8, wide, height, [[(place["months"].get(k, 0), ONE)] for k in keys], top)
            self.line(x, after + 8 + height, x + wide, after + 8 + height, FAINT, .6)
            for i, (_, month) in enumerate(keys):
                self.text(x + (i + .5) * wide / len(keys), y + size - 7, SHORT[month - 1] if len(keys) <= 14 else SHORT[month - 1][0], 7.2, "Archivo", FAINT, "center")
            y += size + gap
        self.legend(LEFT, y + 1, [(HexColor("#7f7af0"), "MODIS hot spot"), (HexColor("#1fa98f"), "VIIRS hot spot")])
        self.caption(y + 8, "Every dot is one hot spot, and a larger dot gave off more heat. Where there are very many, an even share is drawn. The bars show the fire of each month on one scale.")

    def season(self):
        f = self.f
        seasons = f.seasons["seasons"]
        main = seasons[0]
        y = self.new_page("When it burns", f"The main fire season usually runs from {year_day(main['start']['usual'])} to {year_day(main['end']['usual'])}.")
        curve = f.seasons["curve"]
        height, left, wide = 176, LEFT + 26, WIDE - 26
        smooth = [sum(curve[(i + k) % 365] for k in range(-3, 4)) / 7 for i in range(365)]
        top = nice_top(max(smooth) * 1.18)
        for index, season in enumerate(seasons):
            a, b = [(date(2001, int(t[:2]), int(t[3:])) - date(2001, 1, 1)).days for t in (season["start"]["usual"], season["end"]["usual"])]
            for from_day, to_day in ([(a, b)] if a <= b else [(a, 364), (0, b)]):
                self.box(left + from_day * wide / 365, y, (to_day - from_day) * wide / 365, height, HexColor("#fbe3cf"))
            self.text(left + ((a + b) / 2 if a <= b else a + 10) * wide / 365, y + 11, "Main season" if not index else "Second season", 8.6, "Archivo-Bold", ACCENT, "center")
        self.scale(left, y, wide, height, top, unit="%")
        path = self.c.beginPath()
        path.moveTo(left, H - y - height)
        for i, value in enumerate(smooth):
            path.lineTo(left + (i + .5) * wide / 365, H - (y + height - value / top * height))
        path.lineTo(left + wide, H - y - height)
        path.close()
        self.c.setFillColor(ONE)
        self.c.setFillAlpha(.85)
        self.c.drawPath(path, fill=1, stroke=0)
        self.c.setFillAlpha(1)
        starts = [(date(2001, m, 1) - date(2001, 1, 1)).days for m in range(1, 13)]
        for m, start in enumerate(starts):
            self.text(left + (start + 15) * wide / 365, y + height + 11, SHORT[m], 7.6, "Archivo", FAINT, "center")
        y = self.caption(y + height + 19, f"A usual year in {f.place}. The height shows how much of a year’s fire falls on each day, worked out from {len(f.seasons['years'])} years.") + 12
        words = []
        for index, season in enumerate(seasons):
            words.append(f"The <b>{'main' if not index else 'second'} season</b> usually starts around {year_day(season['start']['usual'])}, is busiest around {year_day(season['peak']['usual'])} "
                         f"and ends around {year_day(season['end']['usual'])}. It holds {season['share'] * 100:.0f}% of a usual year’s fire.")
        y = self.para(LEFT, y, WIDE, " ".join(words), 11) + 14
        blocks = seasons[:2]
        half = (WIDE - 24 * (len(blocks) - 1)) / len(blocks)
        bottom = H - 58
        for k, season in enumerate(blocks):
            x = LEFT + k * (half + 24)
            at = self.heading(x, y, ("Main" if not k else "Second") + " season, year by year") + 14
            position = lambda text: (date(2001, int(text[5:7]), min(28, int(text[8:10])) if text[5:7] == "02" else int(text[8:10])) - date(2001, 1, 1)).days
            points = [(row["year"], position(row["start"]), position(row["peak"]), position(row["end"])) for row in reversed(season["years"])]
            points = [(year, a, b if b >= a else b + 365, c if c >= a else c + 365) for year, a, b, c in points]
            low, high = min(p[1] for p in points) - 8, max(p[3] for p in points) + 8
            px = lambda v, x=x, low=low, high=high: x + 30 + (v - low) * (half - 34) / (high - low)
            for m in range(24):
                start = starts[m % 12] + 365 * (m // 12)
                if low <= start <= high:
                    self.line(px(start), at - 4, px(start), bottom, RULE, .5)
                    self.text(px(start) + 2, at - 6, SHORT[m % 12], 7.2, "Archivo", FAINT)
            row = (bottom - at) / len(points)
            for i, (year, a, b, c) in enumerate(points):
                middle = at + (i + .5) * row
                self.text(x, middle + 2.6, str(year), 7.4, "Archivo-SemiBold" if year == f.end.year else "Archivo", INK if year == f.end.year else SOFT)
                self.box(px(a), middle - 2, px(c) - px(a), 4, ONE, 2)
                self.c.setFillColor(PAPER)
                self.c.setStrokeColor(NAVY)
                self.c.setLineWidth(1.1)
                self.c.circle(px(b), H - middle, 2.7, fill=1, stroke=1)
        self.caption(bottom + 5, "Each bar runs from the start to the end of the season in that year. The ring marks its busiest time.")

    def day_by_day(self):
        f = self.f
        keys = sorted({(d.year, d.month) for d in f.inside})[-12:]
        best = f.busiest_days[0]
        y = self.new_page("Day by day", f"Each square is one day. The busiest was {day_name(best)}, with {num(f.days[best]['harmonized'])} hot spots on one scale.")
        values = sorted(row["harmonized"] for row in f.days.values() if row["harmonized"])
        top = values[int(len(values) * .985)]
        gap, columns = 20, 3
        wide = (WIDE - gap * (columns - 1)) / columns
        cell = wide / 7
        for index, (year, month) in enumerate(keys):
            x, at = LEFT + index % columns * (wide + gap), y + index // columns * 128
            self.text(x, at + 9, f"{LONG[month - 1]} {year}", 9.8, "Archivo-Bold")
            for i, letter in enumerate("MTWTFSS"):
                self.text(x + (i + .5) * cell, at + 20, letter, 6.6, "Archivo", FAINT, "center")
            first = date(year, month, 1).weekday()
            for d in range(1, calendar.monthrange(year, month)[1] + 1):
                spot = first + d - 1
                px, py = x + spot % 7 * cell, at + 24 + spot // 7 * 16
                row = f.days.get(date(year, month, d))
                inside = f.start <= date(year, month, d) <= f.end
                known = row is not None and row["harmonized"] is not None and inside
                share = math.sqrt(min(1, row["harmonized"] / top)) if known else 0
                color = ramp(("#f6e6d3", "#f7c08d", "#ee8a45", "#cf4d17", "#8f2a0c"), share) if known else None
                self.box(px + .8, py, cell - 1.6, 14.4, color, 2.5, None if known else RULE)
                self.text(px + cell / 2, py + 10, str(d), 7, "Archivo-SemiBold" if share > .6 else "Archivo", HexColor("#ffffff") if share > .6 else SOFT if known else FAINT, "center")
        y += (len(keys) + columns - 1) // columns * 128 + 2
        for i in range(40):
            self.box(LEFT + 44 + i * 3, y, 3.3, 8, ramp(("#f6e6d3", "#f7c08d", "#ee8a45", "#cf4d17", "#8f2a0c"), i / 39))
        self.text(LEFT, y + 7.5, "Little fire", 8, "Archivo", SOFT)
        self.text(LEFT + 170, y + 7.5, "Much fire", 8, "Archivo", SOFT)
        y += 22
        if y < H - 150:
            y = self.heading(LEFT, y, "The ten busiest days") + 3
            half = (WIDE - 20) / 2
            rows = [(str(i), day_name(d), num(f.days[d]["harmonized"]), num(f.days[d]["modis"]), num(f.days[d]["viirs"])) for i, d in enumerate(f.busiest_days, 1)]
            for k in (0, 1):
                self.table(LEFT + k * (half + 20), y, [20, half - 20 - 52 - 40 - 42, 52, 40, 42], ("", "Day", "One scale", "MODIS", "VIIRS"), rows[k * 5:k * 5 + 5], 8, 14.6, {2: ONE}, ["left", "left", "right", "right", "right"])

    def month_by_month(self):
        f = self.f
        keys = sorted({(d.year, d.month) for d in f.inside})[-12:]
        usual = {k: f.usual_month(*k) for k in keys}
        best = max(keys, key=lambda k: f.month_rows[k]["one"] or 0)
        y = self.new_page("Month by month", f"{LONG[best[1] - 1]} {best[0]} was the busiest month, with {num(f.month_rows[best]['one'])} hot spots on one scale.")
        left, wide, height = LEFT + 26, WIDE - 26, 240
        top = nice_top(max([f.month_rows[k]["one"] or 0 for k in keys] + [u or 0 for u, _ in usual.values()]))
        self.scale(left, y, wide, height, top)
        step = wide / len(keys)
        self.bars(left, y, wide, height, [[(f.month_rows[k]["one"], ONE)] for k in keys], top, .34)
        for i, key in enumerate(keys):
            middle = left + (i + .5) * step
            value, normal = f.month_rows[key]["one"] or 0, usual[key][0]
            self.text(middle, y + height - max(value, normal or 0) / top * height - 5, num(value), 8.4, "Archivo-SemiBold", INK, "center")
            if normal is not None:
                at = y + height - normal / top * height
                self.line(middle - step * .43, at, middle + step * .43, at, NAVY, 2)
            self.text(middle, y + height + 12, SHORT[key[1] - 1], 8.4, "Archivo", SOFT, "center")
            if i == 0 or key[1] == 1:
                self.text(middle, y + height + 22, str(key[0]), 7.4, "Archivo", FAINT, "center")
        self.box(LEFT, y + height + 32.5, 8, 8, ONE, 2)
        self.text(LEFT + 12, y + height + 39, "This period", 8.2, "Archivo", SOFT)
        self.line(LEFT + 74, y + height + 36.5, LEFT + 90, y + height + 36.5, NAVY, 2)
        self.text(LEFT + 95, y + height + 39, "Usual for the month", 8.2, "Archivo", SOFT)
        y = self.caption(y + height + 48, "Fire of each month on one scale. The dark line is the usual amount: half of the other years had more, and half had less.") + 14
        rows = []
        for key in keys:
            row, (normal, others) = f.month_rows[key], usual[key]
            rank = sum(v > (row["one"] or 0) for v in others) + 1
            rows.append((f"{LONG[key[1] - 1]} {key[0]}" + ("" if row["complete"] else " *"), num(row["modis"]), num(row["viirs"]), num(row["one"]), num(normal),
                         percent((row["one"] / normal - 1) * 100) if normal and normal >= 20 else "–", f"{rank} of {len(others) + 1}" if others else "–"))
        y = self.table(LEFT, y, [116, 58, 62, 68, 58, 72, 73], ("Month", "MODIS", "VIIRS", "One scale", "Usual", "Difference", "Place"), rows, 8.8, 17.4, {3: ONE})
        above = [k for k in keys if usual[k][0] and usual[k][0] >= 20 and (f.month_rows[k]["one"] or 0) > usual[k][0] * 1.1]
        below = [k for k in keys if usual[k][0] and usual[k][0] >= 20 and (f.month_rows[k]["one"] or 0) < usual[k][0] * .9]
        names = lambda group: ", ".join(LONG[m - 1] for _, m in group[:-1]) + (" and " if len(group) > 1 else "") + LONG[group[-1][1] - 1] if group else "No month"
        self.para(LEFT, y + 11, WIDE, f"<b>{names(above)}</b> had clearly more fire than usual. <b>{names(below)}</b> had clearly less. Place 1 means the most fire of all years. "
                  "Months with very little fire show no difference, because a few hot spots would change it.", 10.4)

    def against_usual(self):
        f = self.f
        change = (f.one / f.usual - 1) * 100
        y = self.new_page("More or less than usual", f"{f.place[0].upper() + f.place[1:]} had {more_less(change)} usual.")
        height = 318
        go = self.view(LEFT, y, WIDE, height, f.box, .02)
        self.open_map(go)
        triples = lambda cells: [(c["west"], c["south"], c["harmonized"]) for c in cells]
        size = self.cell(go, 7.5)
        now = self.in_hexagons(go, triples(f.cells), size)
        then = [self.in_hexagons(go, triples(cells), size) for cells in f.window_cells]
        self.honeycomb({key: now.get(key, 0) - median(one.get(key, 0) for one in then) for key in set(now).union(*then)}, size, signed=True)
        self.map_key(LEFT + 12, y + height - 43, "Less than usual", "More", (*COOL[::-1], "#1d2938", *WARM), 130)
        self.close_map()
        y = self.caption(y + height + 7, f"Orange cells had more fire than usual for these dates, and blue cells had less. Usual is the middle of {len(f.windows)} other years.") + 13
        parts_now, parts_usual = dict(f.parts), {}
        by_year = []
        for cells in f.window_cells:
            totals: dict[str, float] = {}
            for c in cells:
                name = f.part_of(c)
                totals[name] = totals.get(name, 0) + c["harmonized"]
            by_year.append(totals)
        for name in set(parts_now).union(*by_year):
            parts_usual[name] = median(one.get(name, 0) for one in by_year)
        sides = sorted(((name, parts_now.get(name, 0) - value) for name, value in parts_usual.items()), key=lambda item: item[1])
        up, down = sides[-1], sides[0]
        y = self.para(LEFT, y, WIDE, (f"The largest rise was in <b>{f.called(up[0])}</b>" if up[1] > 0 else "No part had a rise") + (f", and the largest fall in <b>{f.called(down[0])}</b>." if down[1] < 0 else ".")
                      + f" In total the period had {num(f.one)} hot spots, against a usual {num(f.usual)}.", 11) + 14
        y = self.heading(LEFT, y, "The same dates in every year") + 5
        years = sorted([*f.windows, f.end.year])
        values = {**f.windows, f.end.year: f.one}
        left, wide, height = LEFT + 26, WIDE - 26, H - 78 - y - 20
        top = nice_top(max(values.values()))
        self.scale(left, y, wide, height, top)
        self.bars(left, y, wide, height, [[(values[v], ONE if v == f.end.year else HexColor("#b9ab94"))] for v in years], top)
        at = y + height - f.usual / top * height
        self.line(left, at, left + wide, at, NAVY, 1.4)
        self.text(left + 2, at - 4, f"usual: {num(f.usual)}", 8, "Archivo-Bold", NAVY)
        self.year_axis(left, y + height, wide / len(years), years)
        rank = sum(v > f.one for v in f.windows.values()) + 1
        self.caption(y + height + 18, f"Fire from {day_name(f.start, False)} to {day_name(f.end, False)}, for the year in which the period ends. This period is number {rank} of {len(years)}, counted from the most fire.")

    def heat(self):
        f = self.f
        both = sum(f.night.values())
        dark = sum(v for (_, n), v in f.night.items() if n == "N") / both * 100 if both else 0
        y = self.new_page("Heat, day and night", f"{100 - dark:.0f}% of the hot spots were seen by day and {dark:.0f}% at night.")
        half = (WIDE - 26) / 2
        a = self.heading(LEFT, y, "Day and night") + 4
        for sensor, color in (("MODIS", MODIS), ("VIIRS", VIIRS)):
            total = f.night[(sensor, "D")] + f.night[(sensor, "N")]
            if not total:
                continue
            share = f.night[(sensor, "D")] / total
            self.text(LEFT, a + 11, sensor, 9.6, "Archivo-Bold", color)
            bar = half - 48 - 50
            self.box(LEFT + 48, a, bar, 17, NAVY, 3)
            self.box(LEFT + 48, a, bar * share, 17, HexColor("#ffcf70"), 3)
            self.text(LEFT + 54, a + 12, f"{share * 100:.0f}% day", 8.4, "Archivo-Bold", INK)
            self.text(LEFT + half, a + 12, f"{100 - share * 100:.0f}% night", 8.4, "Archivo-Bold", INK, "right")
            a += 24
        a = self.para(LEFT, a + 2, half, "Fires that people light in fields and forests burn mostly in the afternoon, when it is warm and dry. A fire that is still seen at night is often a large one.", 10.4) + 12
        x = LEFT + half + 26
        b = self.heading(x, y, "Which satellite saw how much") + 4
        most = max(f.satellites.values())
        for name in ("Terra", "Aqua", "Suomi NPP", "NOAA-20"):
            if f.satellites[name]:
                self.text(x, b + 10.5, name, 9.2, "Archivo-SemiBold")
                self.box(x + 60, b + 1, max(2, (half - 112) * f.satellites[name] / most), 13, MODIS if name in ("Terra", "Aqua") else VIIRS, 2)
                self.text(x + half, b + 11, num(f.satellites[name]), 9, "Archivo", INK, "right")
                b += 20
        if f.satellites["Suomi NPP"] and f.end >= date(2026, 11, 2):
            b = self.para(x, b + 2, half, "Suomi NPP stopped sending fire data on 2 November 2026. From then on, NOAA-20 is the VIIRS satellite in this count.", 9.6, "Caladea", SOFT)
        y = max(a, b + 12)
        y = self.heading(LEFT, y, "How strong the fires were") + 5
        keys = sorted({(d.year, d.month) for d in f.inside})[-12:]
        left, wide, height = LEFT + 26, WIDE - 26, 156
        top = nice_top(max(f.heat_months.values(), default=0))
        self.scale(left, y, wide, height, top, unit=" MW")
        self.bars(left, y, wide, height, [[(f.heat_months.get(("MODIS", *k)), MODIS), (f.heat_months.get(("VIIRS", *k)), VIIRS)] for k in keys], top)
        for i, (_, month) in enumerate(keys):
            self.text(left + (i + .5) * wide / len(keys), y + height + 11, SHORT[month - 1], 7.6, "Archivo", FAINT, "center")
        self.legend(LEFT, y + height + 27, [(MODIS, "MODIS"), (VIIRS, "VIIRS")])
        y = self.caption(y + height + 35, "The average heat of a hot spot in each month, in megawatts (MW). One megawatt is about the power of 500 electric kettles. MODIS shows higher values, because its squares are larger and hold more fire.") + 13
        y = self.heading(LEFT, y, "The ten strongest hot spots") + 3
        rows = [(str(i), day_name(date.fromisoformat(when[:10])), place_name(lat, lon), f.part(lon, lat), satellite, "night" if n == "N" else "day", f"{heat:,.0f} MW")
                for i, (heat, when, lat, lon, satellite, n) in enumerate(f.strongest, 1)]
        self.table(LEFT, y, [22, 106, 118, 78, 68, 48, 67], ("", "Day", "Place", "State" if f.states else "Part", "Satellite", "Time", "Heat"), rows, 8.6, 15.4, {6: ACCENT}, ["left"] * 6 + ["right"])

    def all_year(self):
        f = self.f
        cells, share = f.steady["cells"], f.steady["share"] or 0
        years = f.steady["years"]
        y = self.new_page("Places that burn all year", f"{len(cells)} small area{'' if len(cells) == 1 else 's'} with heat in nearly every month: {share * 100:.0f}% of all fire.")
        height = 372
        go = self.view(LEFT, y, WIDE, height, f.box, .02)
        self.open_map(go)
        most = max(c["per_year"] for c in cells)
        for cell in reversed(cells):
            px, py = go(f.turn(cell["west"]) + .125, cell["south"] + .125)
            size = 1.4 + 2.8 * math.sqrt(cell["per_year"] / most)
            self.c.setFillColor(HexColor("#ffcf70"))
            self.c.setFillAlpha(.22)
            self.c.circle(px, H - py, size * 1.9, fill=1, stroke=0)
            self.c.setFillAlpha(.95)
            self.c.circle(px, H - py, size * .62, fill=1, stroke=0)
        self.c.setFillAlpha(1)
        self.close_map()
        y = self.caption(y + height + 7, f"Areas of about 25 km by 25 km with heat in at least ten months of the year, in most years from {years[0]} to {years[-1]}. A larger light means more hot spots.") + 13
        half = 226
        self.para(LEFT, y, half, "Fires in fields and forests come and go with the seasons. Heat that stays all year often has another cause, like a <b>steel works</b>, a <b>gas flame</b> at an oil field, a <b>power station</b> or a <b>coal mine that burns</b>. "
                  "The satellites cannot tell which one it is, so this is a hint and not a proof.<br/><br/>These places are counted in all the numbers of this report. They are few, so they change the totals very little.", 10.8)
        x = LEFT + half + 24
        rows = [(str(i), place_name(c["south"] + .125, c["west"] + .125), f.part_of(c), num(c["per_year"], 1)) for i, c in enumerate(cells[:10], 1)]
        self.table(x, y, [20, 118, 62, WIDE - half - 24 - 200], ("", "Place", "State" if f.states else "Part", "A year"), rows, 8.6, 16, {3: ACCENT}, ["left", "left", "left", "right"])

    def every_year(self):
        f = self.f
        full = [r["one"] for r in f.year_rows.values() if r["complete"]]
        most = max((y for y in f.year_rows if f.year_rows[y]["complete"]), key=lambda y: f.year_rows[y]["one"], default=None)
        least = min((y for y in f.year_rows if f.year_rows[y]["complete"]), key=lambda y: f.year_rows[y]["one"], default=None)
        y = self.new_page("Every year in numbers", f"The most fire was in {most}, and the least in {least}." if most else "All years that are known.")
        middle = sorted(full)[len(full) // 2] if len(full) >= 5 else None
        rows = [(f"{year}" + ("" if r["complete"] else " *"), num(r["modis"]), num(r["viirs"]) if r["viirs"] is not None else "–", num(r["one"]),
                 percent((r["one"] / middle - 1) * 100) if middle and r["complete"] else "–", LONG[r["month"] - 1], day_name(r["day"], False), num(f.days[r["day"]]["harmonized"]))
                for year, r in sorted(f.year_rows.items(), reverse=True)]
        room = H - 160 - y
        row = min(18.6, room / (len(rows) + 1.2))
        y = self.table(LEFT, y, [46, 56, 58, 62, 70, 78, 90, 47], ("Year", "MODIS", "VIIRS", "One scale", "Against usual", "Busiest month", "Busiest day", "That day"), rows, 8.5, row, {3: ONE},
                       ["left", "right", "right", "right", "right", "left", "left", "right"])
        notes = []
        if any(not r["complete"] for r in f.year_rows.values()):
            notes.append("* Some days of this year are missing.")
        errors = self.errors()
        y = self.para(LEFT, y + 9, WIDE, " ".join([*notes, "Usual is the middle year of all complete years. A dash means that VIIRS was not flying yet." + (" Until July 2002 only Terra carried MODIS, so the one scale raises those years to match two satellites." if (f.model or {}).get("terra_only_scaled") and f.first.year < 2002 else "")]), 8.6, "Archivo", SOFT) + 9
        self.box(LEFT, y, WIDE, 82, SAND, 6)
        self.box(LEFT, y, WIDE, 3, ACCENT)
        self.text(LEFT + 14, y + 21, "How exact these numbers are", 11, "Archivo-Bold", ACCENT)
        self.para(LEFT + 14, y + 27, WIDE - 28, errors + " A hot spot is a sign of heat, not a separate fire, and it does not say how much was damaged. Clouds can hide a fire from the satellites.", 9.4, "Archivo", INK, 1.42)

    def errors(self) -> str:
        source = (self.f.model or {}).get("sources", {}).get("noaa20") or {}
        card = ((source.get("scorecard") or {}).get("left_out")) or {}
        whole, small = card.get("country"), card.get("1")
        if not whole:
            return "The two cameras are brought onto one scale by comparing the days on which both looked."
        text = f"When VIIRS counts are turned into the one scale, a month of the whole region is usually right to within {whole['fire_atlas_percent']:.0f}%."
        if small:
            text += f" For a small area of about 100 km by 100 km it is usually within {small['fire_atlas_percent']:.0f}%."
        return text


def region_report(facts) -> bytes:
    """The finished PDF."""
    for name in ("Archivo-Regular", "Archivo-SemiBold", "Archivo-Bold", "Caladea-Regular", "Caladea-Bold", "Caladea-Italic"):
        registerFont(TTFont(name.replace("-Regular", ""), str(FONTS / f"{name}.ttf")))
    return Report(facts).make()
