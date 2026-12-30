"""The accuracy of the common scale as a page of text, from the data that is stored here."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from fireatlas.database import Store
from fireatlas.harmonization.model import STABLE_UNTIL, read_model

FIRST_YEAR, LAST_YEAR = 2018, STABLE_UNTIL.year   # NOAA-20 begins in 2018; the MODIS satellites drift after 2022
NAMES = {"snpp": "Suomi NPP", "noaa20": "NOAA-20"}
SIZE_NAMES = {"country": "Whole country", "2": "2° square, about 220 km", "1": "1° square, about 110 km",
              "0.5": "0.5° square, about 55 km", "0.25": "0.25° square, about 28 km"}


def _table(card: dict) -> list[str]:
    lines = ["| Size of area | Fire Atlas | One ratio | Pixel area only | Chance alone, about |", "|---|---:|---:|---:|---:|"]
    for size, name in SIZE_NAMES.items():
        row = card.get(size)
        if row:
            lines.append(f"| {name} | **{row['fire_atlas_percent']:.1f}%** | {row['single_ratio_percent']:.1f}% "
                         f"| {row['pixel_area_percent']:.1f}% | {row['chance_percent']:.1f}% |")
    return lines


def accuracy_page(db: Store) -> str:
    """Markdown with the measured errors. Raises ValueError when there is nothing to report."""
    model = read_model(db)
    tested = {k: f for k, f in (model or {}).get("sources", {}).items() if f.get("calibrated") and f.get("scorecard")}
    if not tested:
        raise ValueError("The accuracy cannot be measured yet. Import MODIS and VIIRS for 2018 to 2022 first.")
    places = db.execute("SELECT name, synthetic FROM region ORDER BY name").fetchall()
    named = ', '.join(row["name"] for row in places) if len(places) <= 12 else "the whole world"
    lines = ["# How accurate is the common scale?", ""]
    if any(row["synthetic"] for row in places):
        lines += ["**Made-up demo data. These figures test the method and say nothing about real NASA data.**", ""]
    lines += [f"Measured on {date.today():%d %B %Y} with NASA FIRMS standard data for "
              f"{named}." if not any(row["synthetic"] for row in places)
              else f"Measured on {date.today():%d %B %Y}.", "",
              "The figure is the typical monthly error: all misses added up, as a share of what MODIS reported. Lower is better. "
              "Each year was worked out from VIIRS with factors that had not seen that year, and was then compared with MODIS.", ""]
    for key, facts in tested.items():
        card, monthly = facts["scorecard"], facts["validation"]["monthly"]["fire_atlas"]
        later = card["later_years"]
        lines += [f"## VIIRS on {NAMES[key]}", "",
                  f"{facts['overlap_days']:,} days were seen by both sensors. VIIRS reports {facts['viirs_per_modis']:.1f} detections "
                  f"for each MODIS one. For all places together the bias is {monthly['bias_percent']:+.1f}% and the correlation "
                  f"{monthly['correlation']:.3f}.", "",
                  "### Each year left out in turn", "", *_table(card["left_out"]), "",
                  f"### Factors from {later['made_from'][0]} to {later['made_from'][-1]}, tested on "
                  f"{later['tested_on'][0]} to {later['tested_on'][-1]}", "", *_table(later), ""]
    lines += ["## How to read this", "",
              "- **One ratio** divides every VIIRS count by the same number. **Pixel area only** uses the size of the pixels, "
              "with no data at all.",
              "- **Chance alone** is the error that a perfect conversion would still have, because small counts scatter. "
              "It takes detections as independent. Fires come in clusters, so the real floor is higher.",
              "- In the smallest squares most counts are close to zero, so every method misses by a similar share there.",
              "- The error grows as areas shrink. Trust a district's total less than a country's.",
              "- MODIS is the reference here and not the truth: it misses small fires and fires under cloud.", ""]
    return "\n".join(lines)


def write_page(db: Store, path: Path) -> None:
    """Save the page. Made-up data is refused, so that its figures never stand in the documentation."""
    if db.execute("SELECT 1 FROM region WHERE synthetic").fetchone():
        raise ValueError("The stored data is made up, so its accuracy is not written to a file. Import a country first.")
    text = accuracy_page(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
