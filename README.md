# Fire Atlas

**NASA fire hot spots from MODIS and VIIRS on one common scale, from November 2000 to today.**

Fire Atlas takes the fire hot spots of two kinds of NASA sensor and turns them into one continuous record. You can then ask whether a month really had more fire than usual, and get an answer that does not depend on which satellite was looking.

- **Challenge:** [NASA Space Apps 2026](https://www.spaceappschallenge.org/), "Harmonization of MODIS and VIIRS Hot Spots"
- **Data:** [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- **Needs:** Python 3.10 or newer. No Docker and no database server.
- **Status:** The whole Python part works: data, common scale, counts, downloads, commands and web API. The pages are being built.

> A hot spot is one satellite observation, not one fire. A big fire gives many hot spots, and clouds hide some.

---

## Table of contents

1. [Why this project](#why-this-project)
2. [How it works](#how-it-works)
3. [The data](#the-data)
4. [The common scale](#the-common-scale)
5. [How the scale is tested](#how-the-scale-is-tested)
6. [What "usual" means](#what-usual-means)
7. [Fire seasons](#fire-seasons)
8. [Tech stack](#tech-stack)
9. [Folder structure](#folder-structure)
10. [Run it locally](#run-it-locally)
11. [API](#api)
12. [Limitations](#limitations)
13. [What comes next](#what-comes-next)
14. [Changes by date](#changes-by-date)
15. [Credits](#credits)
16. [License](#license)

---

## Why this project

MODIS has reported fires from space since November 2000, and VIIRS since January 2012. VIIRS has smaller pixels (375 m against 1 km) and sees smaller fires, so it reports several times as many hot spots for the same burning.

Put the two records together and fire seems to explode in 2012, when only the sensor changed. Drop one of them and you lose either the long history or the recent years.

Fire Atlas was built to answer one question: **how do you compare 26 years of fire when the sensor changed halfway?**

## How it works

```mermaid
flowchart LR
    A["Yearly country files<br/>since November 2000, no key"] --> C["Read and filter"]
    B["FIRMS Area API<br/>latest months and Suomi NPP, free key"] --> C
    C --> D[("SQLite store<br/>each day counted once")]
    D --> E["Compare MODIS and VIIRS<br/>per 2° zone, month, day or night"]
    E --> F["One record in<br/>MODIS-equivalent detections"]
    E --> G["Test on years left out"]
    F --> H["Counts, usual month,<br/>map cells, summary"]
    H --> I["Web API"]
    H --> J["CSV files and PDF"]
```

1. **Download.** The history of a country comes from NASA's yearly country files. Fire Atlas reads the index of each large zip first and then only the part with your country.
2. **Read and filter.** Hot spots with low confidence are left out: under 30% for MODIS, and `l` for VIIRS.
3. **Store.** Everything goes into one SQLite file. Standard data replaces near-real-time data for the same day, so no day is counted twice.
4. **Compare.** Where both sensors flew, their ratio is worked out for each place, month, and day or night pass.
5. **Merge.** Every day becomes one number in the same unit, whichever satellites saw it.
6. **Test.** Each year is left out in turn and worked out from VIIRS alone, then compared with what MODIS reported.
7. **Analyse.** The merged record gives counts over time, the usual month, map cells and a written summary. The web API serves them.

## The data

| Satellite | Sensor | Pixel | Launched | Fire record begins | Needs the key |
|---|---|---|---|---|---|
| Terra | MODIS | 1 km | 18 December 1999 | 1 November 2000 | No |
| Aqua | MODIS | 1 km | 4 May 2002 | 4 July 2002 | No |
| Suomi NPP | VIIRS | 375 m | 28 October 2011 | 20 January 2012, until 1 November 2026 | Yes |
| NOAA-20 | VIIRS | 375 m | 18 November 2017 | 1 April 2018 | No |

- **Standard and near-real-time:** NASA publishes near-real-time data within hours and replaces it some months later. Standard data takes over the days that it covers.
- **Zero and unknown:** a day that was imported and has no hot spot is zero. A day that was not imported is unknown and is never counted as zero.
- **Place and time:** hot spots are kept with their exact place, and also counted on a 0.25° grid per UTC day.
- **Made-up data:** `demo.py` makes an invented world with a known answer, for the tests and for trying things out. It never mixes with NASA data.

## The common scale

The unit is a **MODIS-equivalent detection**: what Terra and Aqua together would have reported. MODIS is the reference because its record is the longest.

**1. A factor for each VIIRS satellite.** On days that MODIS and the satellite both saw, up to the end of 2022:

```
k = MODIS detections / VIIRS detections
```

It is worked out for each 2° × 2° zone, calendar month, and day or night pass, because the ratio changes with the size and the timing of fires.

**2. Steady small numbers.** A zone with few detections would give a ratio made of chance. Each ratio is blended with an expected one, as if 50 more VIIRS detections had been seen:

```
k = (MODIS + 50 × expected) / (VIIRS + 50)
```

**3. One estimate per day.** A day seen by several satellites has several measurements of the same thing:

```
harmonised = sum(n) / sum(1 / k)        with k = 1 for MODIS
```

One more satellite makes the estimate steadier. It does not add fires.

**4. Both ends of the record.**

| Years | What is special | What Fire Atlas does |
|---|---|---|
| Before 4 July 2002 | Only Terra was in the record | Scales Terra up, from how it compared with Terra and Aqua in 2003 to 2007 |
| After 2022 | Terra and Aqua drift from their orbits | Lets VIIRS lead on the days that it saw |
| Any | A satellite was silent for some days | Finds these days from the other satellites and leaves it out, so that silence is not read as "no fire" |

[The method in full](docs/method.md) has the details and the sources.

## How the scale is tested

Each year is left out in turn. The factors are made from the other years and turn the left-out year's VIIRS hot spots into MODIS-equivalent ones. The result is compared with what MODIS reported that year. Two simpler methods get the same test: one ratio for every place and month, and no conversion.

| Measure | Meaning |
|---|---|
| Typical error | The sum of all misses divided by the total. Lower is better. |
| Bias | Whether the estimates are too high or too low overall. 0% is best. |
| KGE | Kling-Gupta efficiency, which joins correlation, bias and spread. 1 is best. |

Three things go further than one figure for a whole country:

- **Size of area.** The test runs for a country and for squares of 2°, 1°, 0.5° and 0.25°, because small areas are less certain.
- **Later years.** The factors are made from the first years only and tried on the years after them.
- **Chance.** Small counts scatter, so even a perfect scale would miss. The app shows how much of the error that explains.

When a month differs from usual, Fire Atlas also says whether the difference is larger than the error of the scale for an area of that size.

The automatic tests run this on the made-up data, where the right answer is known. **No accuracy figure for real fires is given here yet**, because it has to be measured on imported NASA data. The `accuracy` command measures it for the country that you name.

## What "usual" means

A month is compared with the same month in earlier years, by the median and the middle half (25th to 75th percentile).

- Only complete months count as history.
- When the month is still running, its first days are compared with the same first days of earlier years.
- With fewer than five earlier years, Fire Atlas says that it needs more history.

## Fire seasons

A season is a run of dates on which more burns than the year's average pace. A place can have several seasons, or none when it burns evenly all year.

For each year, the season starts when a tenth of its fire has happened, ends when nine tenths have, and peaks in its busiest week. Fire Atlas gives the usual dates, how much they vary, and every single year.

## Tech stack

| Part | Tools |
|---|---|
| Language | Python 3.10 or newer |
| Store | SQLite, through Python's own `sqlite3` |
| Web API | FastAPI, uvicorn |
| Pages | React 18, TypeScript, Vite |
| Charts and map | Apache ECharts 5, MapLibre GL JS 5 |
| Country outlines | Natural Earth 1:10m, simplified |
| Tests and checks | pytest, Ruff, GitHub Actions |

## Folder structure

```
fire-atlas/
├── backend/
│   ├── fireatlas/
│   │   ├── config.py             settings from .env
│   │   ├── key.py                checks the NASA key without showing it
│   │   ├── database.py           the SQLite store and its tables
│   │   ├── areas.py              study areas: country, rectangle or drawn shape
│   │   ├── demo.py               the made-up data set with a known answer
│   │   ├── jobs.py               imports in the background, with progress and a stop button
│   │   ├── reports.py            CSV files and the PDF
│   │   ├── main.py               the web app
│   │   ├── cli.py                commands for the terminal
│   │   ├── accuracy.py           the measured accuracy as a page of text
│   │   ├── ingest/               read FIRMS files, download them, store each day once
│   │   ├── harmonization/        the common scale, its tests, and silent satellites
│   │   ├── analysis/             counts, days, seasons, the usual month, map cells, the summary
│   │   ├── routes/               the web API
│   │   └── reference/            country outlines
│   ├── tests/                    automatic tests, no internet needed
│   ├── pyproject.toml            project, test and lint settings
│   └── requirements.txt          the two Python packages for the web part
├── frontend/
│   ├── src/                      the app, the API client, formats, colours and styles
│   └── tests/                    tests for numbers, dates and links
├── docs/
│   └── method.md                 the method in full, with formulas and limits
├── scripts/
│   └── build_reference.py        makes the country outlines from Natural Earth
├── .github/
│   └── workflows/                automatic checks on every push
└── LICENSE
```

## Run it locally

You need Python 3.10 or newer. The commands are for PowerShell.

```powershell
git clone https://github.com/SAYANDEEP-2003/Fire-Atlas.git
cd Fire-Atlas
```

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd backend
```

```powershell
..\.venv\Scripts\python -m fireatlas.cli import India   # the whole history of a country, no key needed
..\.venv\Scripts\python -m fireatlas.cli accuracy       # how accurate the common scale is on it, by size of area
..\.venv\Scripts\python -m fireatlas.cli demo           # made-up numbers instead, to look around
..\.venv\Scripts\python -m fireatlas.cli serve --no-browser
```

While `serve` runs, <http://localhost:8000/docs> lists the web API and lets you try it.

### The NASA key

The history needs no key. The latest months and VIIRS on Suomi NPP do.

1. Ask for a free key at <https://firms.modaps.eosdis.nasa.gov/api/map_key/>.
2. Make a file named `.env` in the project folder with this one line: `FIRMS_API_KEY=your-key`. Git ignores the file, so the key is not published.
3. Check it. The answer never shows the key.

```powershell
cd backend
python -m fireatlas.key
```

### Run the tests

```powershell
cd backend
python -m pip install -r requirements.txt pytest ruff httpx
python -m pytest
python -m ruff check .
```

## API

The API answers on your own computer only. All addresses start with `/api/v1`.

| Address | What it gives |
|---|---|
| `/status`, `/countries`, `/key` | what is stored, the countries, and whether NASA accepts your key |
| `/import`, `/import/stop`, `/demo` | start or stop an import, or fill an empty store with made-up data |
| `/series` | counts per day, month or year |
| `/compare` | a month against its history |
| `/days`, `/seasons` | every day against other years, and the fire seasons |
| `/harmonization` | the scale's settings and its test |
| `/sensors` | both sensors side by side, as reported |
| `/summary`, `/explain` | the selection in sentences, and optional answers from a language model |
| `/map/grid`, `/map/months`, `/map/difference`, `/map/hotspots`, `/map/steady` | what the map draws |
| `/imagery` | links to NASA satellite pictures of a day |
| `/reports/...` | hot spots, counts and usual months as CSV, and a PDF |

## Limitations

- **Observations, not fires.** Hot spots do not measure how much land burned.
- **Clouds and smoke** hide fires from both sensors, and days without a satellite pass are not corrected.
- **Accuracy on real fires is not measured here yet.** The tests use made-up data and a stand-in for NASA's site.
- **Steady heat** such as gas flares and steel works is in the data and is not removed. The map can outline places that burn all year.
- **Small areas** are less certain than large ones. In single map cells, most of the error is chance.
- **Fire power** is kept as reported. Only the counts are put on one scale.
- **NOAA-21** (VIIRS since 2023) is not used, because it never flew beside MODIS while MODIS was stable.
- **The newest months** are near-real-time data and less exact until NASA replaces them.

## What comes next

- The pages: overview, fire map, calendar, comparison and the scale itself
- One double-click to start everything
- Later: the app online, with a daily automatic update from NASA on the server

## Changes by date

The newest day comes first.

### December 29, 2026

- **Added:** the map and the downloads to the web API
- **Added:** terminal commands to import, check, try the demo and start the web API
- **Added:** the accuracy for squares of 2° to 0.25°, on years left out and on later years, and one command that measures it on NASA data
- **Added:** a check of whether a difference is larger than the error of the scale
- **Added:** fire seasons: when they usually start, peak and end, and when they did each year
- **Added:** every day of the record against the same two weeks of all other years
- **Added:** the months of a year per map cell, and places that burn all year
- **Fixed:** a satellite that was silent for some days is no longer counted as having seen no fire
- **Fixed:** Suomi NPP ends with its last whole day, November 1, 2026
- **Added:** the launch date of every satellite beside the first day of its fire record
- **Added:** the web project with React and TypeScript, and a client for the API

### December 28, 2026

- **Added:** counts per day, month and year on the common scale
- **Added:** the usual month: any month against its median over the earlier years
- **Added:** counts per map cell, unusual places, and single hot spots with their weight
- **Added:** a selection described in plain sentences, and optional answers from a language model
- **Added:** CSV files and a one-page PDF
- **Added:** imports in the background, and the first part of the web API

### December 27, 2026

- **Added:** the common scale: how many MODIS detections one VIIRS detection stands for, per zone, month, and day or night
- **Added:** one merged record of both sensors, in MODIS-equivalent detections
- **Added:** the test of the scale on years that it was not made from
- **Added:** a made-up data set with a known answer, always marked as made up, and tests that check the scale against it
- **Added:** imports: a file that was downloaded by hand, a country's whole history, which carries on after a stop, and the latest months
- **Added:** [the method in full](docs/method.md)
- **Changed:** this README: a fuller form, with this list of changes by date

### December 26, 2026

- **Changed:** the project starts again from scratch and needs Python alone
- **Removed:** Docker, the PostGIS backend with its migrations, and a second backend that nothing used
- **Removed:** the old pages, data collector, sample files, notes and drawings, and empty placeholder files
- **Added:** one SQLite file as the store, in place of a database server
- **Added:** a reader for FIRMS files from MODIS and VIIRS
- **Added:** downloads: NASA's yearly country files from November 2000 on, and the latest months and Suomi NPP with a NASA key
- **Added:** study areas by country, rectangle or drawn shape, with outlines from Natural Earth
- **Added:** a check of the NASA key that never shows the key
- **Changed:** the automatic checks on every push now test the new Python part
- **Changed:** each day is now counted once, also when it is imported again

### November 15, 2026

- **Added:** the first version: a regional dashboard with Docker and a PostGIS database, replaced in December

## Credits

- **Fire data:** [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/), part of NASA's Earth Science Data and Information System. NASA does not endorse this project.
- **Country outlines:** [Natural Earth](https://www.naturalearthdata.com/), public domain, India's point of view.
- **Satellite pictures:** [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/) and Worldview.
- **Ideas from research and from other teams:** the sources are listed in [the method](docs/method.md).

Made by **Sayandeep Biswas**.

## License

MIT License. See [LICENSE](LICENSE).
