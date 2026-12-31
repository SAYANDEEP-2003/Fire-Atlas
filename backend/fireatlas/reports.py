"""Downloads: CSV files and a one-page PDF. The PDF is written directly, so no library is needed."""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone

DETECTION_COLUMNS = ["acq_datetime", "latitude", "longitude", "sensor", "satellite", "confidence", "frp_mw",
                     "daynight", "quality", "modis_equivalent"]
SERIES_COLUMNS = ["period_start", "modis", "viirs", "harmonized", "frp_mean_mw", "covered_days", "modis_days", "viirs_days", "complete"]
WARNING = "MADE-UP DEMO DATA, NOT NASA OBSERVATIONS"


def csv_lines(columns: list[str], rows: Iterable[dict], synthetic: bool) -> Iterator[str]:
    """CSV text in pieces. Made-up data carries a warning column in every row."""
    buffer = io.StringIO()
    names = [*columns, "warning"] if synthetic else columns
    writer = csv.DictWriter(buffer, names, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    for index, row in enumerate(rows, 1):
        writer.writerow({**row, "warning": WARNING} if synthetic else row)
        if index % 2000 == 0:
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()
    yield buffer.getvalue()


ABOUT = """\
FIRE ATLAS: ABOUT THESE FILES
{warning}
Place:    {place}
Dates:    {dates}
Made on:  {made}
Website:  https://fire-atlas-chi.vercel.app
Method:   https://github.com/SAYANDEEP-2003/Fire-Atlas/blob/main/docs/method.md

WHAT IS COUNTED
A hot spot (detection) is one satellite observation, not one fire and not a burned area. Days are days in UTC.
MODIS hot spots with a confidence under 30% and VIIRS hot spots with low confidence are left out.
An empty field means unknown. It never means zero. A day that was seen and had no hot spot is 0.

per-month and per-day
  period_start      first day of the month, or the day
  modis             hot spots of MODIS, as reported (Terra since November 2000, Aqua since July 2002, Aqua alone since December 2026)
  viirs             hot spots of VIIRS, as reported (Suomi NPP from January 2012 to 1 November 2026, NOAA-20 since April 2018)
  harmonized        both on one scale, in MODIS-equivalent hot spots: what Terra and Aqua together would have reported
  frp_mean_mw       mean fire radiative power of a hot spot in megawatts, as reported, both sensors mixed. Not on one scale
  covered_days      days of the period that are known
  modis_days        days that MODIS saw
  viirs_days        days that VIIRS saw
  complete          whether every day of the period is known

usual-months
  month             1 to 12
  n                 years in the comparison
  min, p25, median, p75, max    of the same month in all other years, in MODIS-equivalent hot spots
  year, current     the year that is compared, and its value

hotspots
  acq_datetime      time of the observation in UTC
  latitude, longitude           degrees, WGS 84, the middle of the pixel
  sensor, satellite
  confidence        0 to 100 for MODIS; n (nominal) or h (high) for VIIRS
  frp_mw            fire radiative power in megawatts
  daynight          D or N
  quality           standard, or near-real-time until NASA replaces it some months later
  modis_equivalent  what this hot spot adds to the common scale. Add this column up to get "harmonized"

HOW EXACT IT IS
{exact}
A small area has a larger error than a country, and part of it is chance that no method can remove.
From November 2000 to July 2002 only Terra flew. Those counts are raised to what both satellites would have reported.
After 2022 the scale follows VIIRS, which looks in the early afternoon and at night. Where people burn later in the day,
as in Punjab in recent years, "harmonized" is too low. Compare it with the column modis there.
The satellites cannot see fire under clouds, and small or short fires are missed.

HOW TO NAME THE SOURCE
{source}
Fire Atlas (Team Beyond Gravity, NASA Space Apps Challenge 2026): counts on one scale. Downloaded on {made}.
Factors and errors change a little when NASA replaces near-real-time data, so keep this date with your results.
"""
NASA_SOURCE = """\
MODIS Collection 61 NRT Hotspot / Active Fire Detections MCD14DL distributed from NASA FIRMS. doi:10.5067/FIRMS/MODIS/MCD14DL.NRT.0061
NRT VIIRS 375 m Active Fire product VNP14IMGT distributed from NASA FIRMS. doi:10.5067/FIRMS/VIIRS/VNP14IMGT_NRT.002
NRT VIIRS 375 m Active Fire product VJ114IMGTDL_NRT distributed from NASA FIRMS. doi:10.5067/FIRMS/VIIRS/VJ114IMGT_NRT.002
Older days are standard data of the same products. NASA FIRMS: https://earthdata.nasa.gov/firms"""


def about_text(place: str, dates: tuple, model: dict | None, error: float | None, synthetic: bool) -> str:
    """The words that go with the tables: units, errors, limits and the source."""
    exact = ["The common scale is not made yet, so the column harmonized is MODIS alone, or empty."]
    if model and model["calibrated"]:
        exact = [f"In a typical month, the scale is off by about {error:.1f}% for a place of this size." if error is not None else "The error of the scale has not been measured yet."]
        exact.append("It was measured by leaving out one year after the other, working it out from VIIRS alone, and comparing it with MODIS.")
        for key, name in (("snpp", "Suomi NPP"), ("noaa20", "NOAA-20")):
            facts = model["sources"].get(key) or {}
            if facts.get("calibrated") and facts.get("viirs_per_modis"):
                exact.append(f"VIIRS on {name} reports {facts['viirs_per_modis']:.1f} hot spots for each one of MODIS, over all places together. The factors differ by place, month, and day or night.")
    start, end = dates
    return ABOUT.format(warning=f"\n{WARNING}\n" if synthetic else "", place=place, dates=f"{start or 'the first day'} to {end or 'the last day'}",
                        made=datetime.now(timezone.utc).strftime("%d %B %Y"), exact="\n".join(exact), source="These files hold invented data. Do not use them as a source." if synthetic else NASA_SOURCE)


def _text(x: float, y: float, size: float, value: str, bold: bool = False, grey: float = 0.15) -> str:
    code = value.replace("\u2212", "-").encode("cp1252", errors="replace").hex().upper()
    return f"BT {grey} g /F{2 if bold else 1} {size} Tf {x:.1f} {y:.1f} Td <{code}> Tj ET"


def _wrap(text: str, width: int = 98) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        if len(line) + len(word) + 1 > width and line:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*lines, line]


def _bars(rows: list[tuple[str, float]], x: float, y: float, width: float, height: float) -> list[str]:
    top = max((v for _, v in rows), default=0) or 1
    step = width / max(1, len(rows))
    out = ["0.85 g", f"{x:.1f} {y:.1f} {width:.1f} 0.6 re f", "0.91 0.36 0.16 rg"]
    out += [f"{x + i * step:.2f} {y:.1f} {max(0.4, step * 0.78):.2f} {v / top * height:.2f} re f"
            for i, (_, v) in enumerate(rows)]
    if rows:
        out += [_text(x, y - 12, 7.5, rows[0][0], grey=.45), _text(x + width - 34, y - 12, 7.5, rows[-1][0], grey=.45),
                _text(x, y + height + 5, 7.5, f"highest: {top:,.0f}", grey=.45)]
    return out


def summary_pdf(title: str, lines: list[str], monthly: list[tuple[str, float]], synthetic: bool) -> bytes:
    page = ["0.08 0.09 0.13 rg 0 742 612 50 re f", _text(48, 761, 17, "Fire Atlas", True, grey=1),
            _text(150, 761, 10, title, grey=.85)]
    y = 716.0
    if synthetic:
        page += ["0.98 0.90 0.72 rg", f"48 {y - 8:.0f} 516 20 re f", _text(56, y - 2, 9, WARNING, True, grey=.2)]
        y -= 34
    page += [_text(48, y, 11, "Activity per month, MODIS-equivalent detections", True)]
    page += _bars(monthly, 48, y - 150, 516, 125)
    y -= 192
    page.append(_text(48, y, 11, "Summary", True))
    y -= 17
    for line in lines:
        for part in _wrap(line):
            page.append(_text(48, y, 9.5, part))
            y -= 13.5
        y -= 4
    made = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    page.append(_text(48, 36, 8, f"Source: NASA FIRMS (MODIS Terra and Aqua, VIIRS Suomi NPP and NOAA-20). Made {made}."
                      if not synthetic else f"Made-up demo data. Made {made}.", grey=.45))
    stream = "\n".join(page).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [5 0 R] /Count 1 >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents 6 0 R >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    output, offsets = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for index, body in enumerate(objects, 1):
        offsets.append(len(output))
        output += b"%d 0 obj\n" % index + body + b"\nendobj\n"
    start = len(output)
    output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    output += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    output += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, start)
    return bytes(output)
