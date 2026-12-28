"""Downloads: CSV files and a one-page PDF. The PDF is written directly, so no library is needed."""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone

DETECTION_COLUMNS = ["acq_datetime", "latitude", "longitude", "sensor", "satellite", "confidence", "frp_mw",
                     "daynight", "quality", "modis_equivalent"]
SERIES_COLUMNS = ["period_start", "modis", "viirs", "harmonized", "frp_mean_mw", "covered_days", "complete"]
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
