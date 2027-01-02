# Fire Atlas

**NASA fire hot spots from MODIS and VIIRS on one common scale, from November 2000 to today, for the whole Earth.**

[![Website](https://img.shields.io/badge/website-live-e8692a)](https://fire-atlas-chi.vercel.app)
[![Checks](https://github.com/SAYANDEEP-2003/Fire-Atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/SAYANDEEP-2003/Fire-Atlas/actions/workflows/ci.yml)
[![Data: NASA FIRMS](https://img.shields.io/badge/data-NASA%20FIRMS-0b3d91)](https://firms.modaps.eosdis.nasa.gov/)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)

<h2 align="center">Tech Stack</h2>

<p align="center">
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/python-dark.svg"><img src="docs/images/tech/python.svg" width="84" alt="Python"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/typescript-dark.svg"><img src="docs/images/tech/typescript.svg" width="84" alt="TypeScript"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/javascript-dark.svg"><img src="docs/images/tech/javascript.svg" width="84" alt="JavaScript"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/html-dark.svg"><img src="docs/images/tech/html.svg" width="84" alt="HTML"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/css-dark.svg"><img src="docs/images/tech/css.svg" width="84" alt="CSS"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/react-dark.svg"><img src="docs/images/tech/react.svg" width="84" alt="React"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/vite-dark.svg"><img src="docs/images/tech/vite.svg" width="84" alt="Vite"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/fastapi-dark.svg"><img src="docs/images/tech/fastapi.svg" width="84" alt="FastAPI"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/postgresql-dark.svg"><img src="docs/images/tech/postgresql.svg" width="84" alt="PostgreSQL"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/redis-dark.svg"><img src="docs/images/tech/redis.svg" width="84" alt="Redis"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/numpy-dark.svg"><img src="docs/images/tech/numpy.svg" width="84" alt="NumPy"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/h3-dark.svg"><img src="docs/images/tech/h3.svg" width="84" alt="H3"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/reportlab-dark.svg"><img src="docs/images/tech/reportlab.svg" width="84" alt="ReportLab"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/maplibre-dark.svg"><img src="docs/images/tech/maplibre.svg" width="84" alt="MapLibre"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/apacheecharts-dark.svg"><img src="docs/images/tech/apacheecharts.svg" width="84" alt="Apache ECharts"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/openstreetmap-dark.svg"><img src="docs/images/tech/openstreetmap.svg" width="84" alt="OpenStreetMap"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/maptiler-dark.svg"><img src="docs/images/tech/maptiler.svg" width="84" alt="MapTiler"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/groq-dark.svg"><img src="docs/images/tech/groq.svg" width="84" alt="Groq"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/ubuntu-dark.svg"><img src="docs/images/tech/ubuntu.svg" width="84" alt="Ubuntu"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/caddy-dark.svg"><img src="docs/images/tech/caddy.svg" width="84" alt="Caddy"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/azure-dark.svg"><img src="docs/images/tech/azure.svg" width="84" alt="Azure"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/vercel-dark.svg"><img src="docs/images/tech/vercel.svg" width="84" alt="Vercel"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/pytest-dark.svg"><img src="docs/images/tech/pytest.svg" width="84" alt="pytest"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/ruff-dark.svg"><img src="docs/images/tech/ruff.svg" width="84" alt="Ruff"></picture></a>
<a href="#what-each-part-is-built-with"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/tech/githubactions-dark.svg"><img src="docs/images/tech/githubactions.svg" width="84" alt="GitHub Actions"></picture></a>
</p>

![Home of Fire Atlas: the Earth, and the words Fire seen from space, counted on one scale](docs/images/home.webp)

Was this month's fire really unusual, or did only the satellite change? Fire Atlas turns the hot spots of four satellites and two kinds of camera into one continuous record. It then answers that question for any country, state or area that you draw, for every day since 1 November 2000.

- **Open it:** <https://fire-atlas-chi.vercel.app>. There is nothing to install and no account.
- **Challenge:** [NASA Space Apps 2026](https://www.spaceappschallenge.org/), "Harmonization of MODIS and VIIRS Hot Spots"
- **Made by:** Sayandeep Biswas, Team Beyond Gravity
- **Status:** complete. The website is live, and new NASA data arrives by itself every few hours.

> A hot spot is one satellite observation, not one fire. A big fire gives many hot spots, and clouds hide some.

The full details of this project are in the [Fire Atlas Encyclopedia](Report/Fire%20Atlas%20Encyclopedia.pdf), a book of 166 pages in the folder `Report`.

---

## Table of contents

**See it**

1. [Fire Atlas in one minute](#fire-atlas-in-one-minute)
2. [The problem in one picture](#the-problem-in-one-picture)
3. [What the challenge asks](#what-the-challenge-asks)
4. [What makes it different](#what-makes-it-different)
5. [The website, page by page](#the-website-page-by-page)
6. [The flame that answers questions](#the-flame-that-answers-questions)
7. [The tour](#the-tour)
8. [On a tablet and a phone](#on-a-tablet-and-a-phone)

**Understand it**

9. [How it works](#how-it-works)
10. [The data](#the-data)
11. [The common scale](#the-common-scale)
12. [How exact it is](#how-exact-it-is)
13. [What "usual" means](#what-usual-means)
14. [Fire seasons](#fire-seasons)
15. [Weather, news and likely reasons](#weather-news-and-likely-reasons)
16. [Limitations](#limitations)

**Build it**

17. [What each part is built with](#what-each-part-is-built-with)
18. [Architecture of the live website](#architecture-of-the-live-website)
19. [Folder structure](#folder-structure)
20. [Run it locally](#run-it-locally)
21. [API](#api)
22. [Tests](#tests)
23. [Security](#security)

**About it**

24. [Questions and answers](#questions-and-answers)
25. [What comes next](#what-comes-next)
26. [The guidebook](#the-guidebook)
27. [Changes by date](#changes-by-date)
28. [Conclusion](#conclusion)
29. [Suggestions](#suggestions)
30. [Credits](#credits)
31. [License](#license)

---

## Fire Atlas in one minute

1. **Choose a place and a time.** Any country, state, rectangle, drawn shape, or a latitude and a longitude.
2. **Read one sentence.** It says whether that month had more fire than usual, less, or about the same, on a scale that is fair to every year.
3. **Look closer.** Fly from the whole globe down to single hot spots between streets and buildings.
4. **Open a day.** See where it burned, at what hour, how it ranks among all days since 2000, the weather, the likely reason, and large fires in the news.
5. **Ask the flame.** A small chatbot explains the day in simple words, in your language.
6. **Take it with you.** Four tables for Excel and an illustrated report of your region as a PDF.

| | |
|---|---|
| ![Overview: is this month unusual?](docs/images/overview.webp) | ![Map: a year of fire on the whole Earth](docs/images/map-world.webp) |
| **Overview:** the answer in one sentence | **Map:** a year of fire on the whole Earth |
| ![Calendar: every day of the record](docs/images/calendar.webp) | ![A day, with the flame that answers questions](docs/images/flame.webp) |
| **Calendar:** every day since 2000, one row per year | **A day:** with the flame that answers questions |

All pictures here were taken from the live website on December 31, 2026, with NASA's data. The tablet's pictures are from January 2, 2027. The two calendars are always the newest, on all three screens: the circle under [Home](#home), the burning calendar under [Calendar](#calendar), and both [on a tablet and a phone](#on-a-tablet-and-a-phone). They are taken again whenever a new day has joined them. Most of them show Punjab in India in the autumn of 2020, when MODIS and VIIRS still passed at nearly the same hour.

## The problem in one picture

MODIS has reported fires from space since November 2000, and VIIRS since January 2012. VIIRS has smaller pixels (375 m against 1 km) and sees smaller fires, so it reports several times as many hot spots for the same burning.

Put the two records together and fire seems to explode in 2012, and again in 2018, when only new satellites joined. Drop one of them and you lose either the long history or the recent years.

![Hot spots of each year: added together the count jumps when VIIRS joins, and on one scale it does not](docs/images/one-scale.svg)

The whole world, read from the live website on December 31, 2026. Only years whose twelve months are complete are drawn.

| From 2011 to 2013 | Change |
|---|---:|
| MODIS and VIIRS added together | **+372%** |
| MODIS alone | −10% |
| Fire Atlas, on one scale | **−10%** |

Fire Atlas was built to answer one question: **how do you compare 26 years of fire when the sensor changed halfway?**

## What the challenge asks

[The challenge](https://www.spaceappschallenge.org/2026/challenges/modis-and-viirs-hot-spots/) asks for a web application in which the sensor of origin no longer matters.

| It asks for | Where it is |
|---|---|
| MODIS and VIIRS as one consistent record | [The common scale](#the-common-scale), and the One scale page with its test |
| A calendar of burning from the early 2000s to today | Calendar: every day of the record, one row per year |
| Which months and years had the most fire | Calendar and Overview |
| The current month against the historical median | The first sentence of Overview, and Compare |
| How a current fire compares with earlier ones | The page of a day, with the same date in every year |
| A region and dates of one's own | A country, a state, a rectangle, a shape drawn on the map, or a latitude and longitude |
| Analytics and visualizations to download | CSV files, a region report as PDF, and a button that saves a chart as a picture |
| A CSV file of the hot spots | Downloads |
| Colours that everyone can read | Every ramp goes steadily from dark to bright, and the map also has Viridis and Cividis. Charts can be switched to their numbers |

## What makes it different

| Question | The short way | What Fire Atlas does |
|---|---|---|
| How is VIIRS turned into MODIS? | One ratio for the whole world | A factor for each satellite, 2° zone, month, and day or night pass, steadied where there is little fire |
| How is it known to be right? | It looks smooth | Each year is left out and predicted, and compared with what MODIS saw. Two simpler methods take the same test beside it |
| How sure is it for a small area? | One figure for everything | The error is given for a country and for squares of 2°, 1°, 0.5° and 0.25°, with the part that is chance alone |
| What about the years at both ends? | Left out, or left to jump | Terra's lonely years before July 2002 are raised, and MODIS stops leading after 2022, when its satellites drift |
| What if a satellite was silent? | A quiet week looks like no fire | The other satellites show the gap, and those days are left out |
| Is an empty day a day without fire? | Often shown as zero | Unknown stays unknown, and below every dash stands its reason |
| Where does it work? | One country or region | 245 countries, their states, and any shape you draw |
| How far does it go down? | A map of squares | A globe, a honeycomb, and every single hot spot on a street map or a satellite picture |
| Who can read it? | Experts | One plain sentence comes first, charts after it. A tour explains every button, and a chatbot answers questions |

## The website, page by page

Every list can be typed into as well as picked from, dates too: "Ind" finds India, and "5 Mar 2024" is a date. The area that you study goes with you from page to page, also one that you drew. The address in the browser holds the place and the dates, so it opens the same view again later.

### Home

![Home: every day of the record as one ring for each year](docs/images/home-ring.webp)

This picture renews itself. It runs to **1 January 2027**. When NASA's data of the next day is on the website, GitHub takes it again.

Home tells the story in six scenes that move as you scroll: four satellites, two cameras, one fire with two different counts, and how they become one scale. It ends in a ring that holds **every day of the whole world's record**. Each circle is a year and each small light is a day. The brighter it is, the more fire. New days join it as they arrive.

At the end you choose a country and a month, or a region, a day and an hour, and press **Run Fire Atlas**.

| ![Home: everything goes on one scale](docs/images/home-scale.webp) | ![Home: choose where and when](docs/images/home-ask.webp) |
|---|---|
| How two cameras become one scale | Choose where and when |

### Overview

![Overview: one sentence says whether the month was unusual](docs/images/overview.webp)

The first thing on this page is a sentence, such as "more fire than usual", for the last month of your dates. Around it:

- a globe with the fire on it, and the place on a map
- the same month in every other year as dots, so you see at once where this one stands
- the counts of MODIS, of VIIRS and on one scale
- every year since 2000, with the days on which each new satellite joined, and in one sentence whether fire rises, falls, or only varies by chance
- a note where fires may have burned after VIIRS had passed, so that a low count is not read as less fire

If the month is still running, its first days are compared with the same first days of other years.

### Map

![Map: fire as a honeycomb over northern India](docs/images/map-honeycomb.webp)

From far away fire is a soft glow on the globe. Closer it becomes a honeycomb, and close by you see single hot spots between rivers, towns, streets and buildings.

- **Three ways to look:** Density, Against usual, and Hot spots.
- **Your own area:** draw a rectangle or a polygon, or type a latitude and a longitude. In Hot spots every hot spot inside it appears, month by month, for MODIS, VIIRS or both.
- **A year in motion:** press play and watch the months go by.
- **Normal or Satellite:** streets from OpenStreetMap, or pictures from space with the same roads, borders and names on top.
- **Layers:** three colour ramps, two of them made for colour-blind readers, and an outline of places that burn all year.
- **Click any fire** to read its time, satellite, power, confidence, and what it counts for on the common scale.

Only the side of the globe that faces you is loaded, and more of a region as you zoom in.

| ![Map: single hot spots in a drawn area](docs/images/map-hotspots.webp) | ![Map: the same hot spots on a satellite picture](docs/images/map-satellite.webp) |
|---|---|
| Every hot spot in an area that was drawn | The same place in Satellite |

### Calendar

![Calendar: one row per year, one tile per day](docs/images/calendar.webp)

This picture of India renews itself too. Its last day is **1 January 2027**, in the newest year's row on top.

Every day of the record is one tile. Each row is a year, so a fire season stands out as a bright band, and a year that burned early or late is easy to see. Colours show either how much burned, or how each day compares with the same two weeks of all other years.

Click a year and it opens below: its **fire season** with start, peak and end, its **twelve months**, a month in detail, and all its days. Click a day and it opens on a page of its own.

| ![Calendar: one year with its fire season and its months](docs/images/calendar-year.webp) |
|---|
| One year, with its fire season and its months |

### A day

![The page of a day: its rating and where it burned](docs/images/day.webp)

A page to read, for any day since November 2000:

- **The rating,** from Very low to Very high, against every other day of the record in this place
- **Where it burned,** on a map and by state, and the strongest hot spot
- **What each camera saw:** the same day counted by MODIS, by VIIRS and on one scale
- **Why it stands out:** its rank in the month, in the year, and among the same date of all years
- **At what hours** the satellites saw fire, in your time zone
- **The weather** where it burned most, against what is usual there
- **The likely reason,** such as crop burning or forest fire, always marked as a guess
- **Large fires in the news** of this place in those days, from NASA, Copernicus and newspapers, in English, each with its link

| ![A day: the weather, the likely reason and the news](docs/images/day-weather.webp) |
|---|
| The weather, the likely reason and the large fires in the news: India on April 21, 2016 |

### Compare

![Compare: two months side by side](docs/images/compare.webp)

Two months, two years, two date ranges or two places side by side, or one month against its usual. Each side chooses its own place and dates. One sentence says which side had more fire, another how sure that is, and the bars show it for MODIS, for VIIRS and on one scale.

### One scale

![One scale: the four satellites and how they are joined](docs/images/scale.webp)

This page opens the engine. Choose Terra, Aqua, Suomi NPP or NOAA-20 to see what each one adds, when it was launched, when its fire record begins, and that two of them have stopped: Suomi NPP after 1 November 2026, and Terra after 30 November 2026. Below stand the test of the scale, the error for each size of area, and the whole record as one line. Where a figure is missing, the reason stands below the dash.

| ![One scale: how exact it is](docs/images/scale-test.webp) |
|---|
| How exact the scale is, by size of area |

### Downloads

![Downloads: six files that are ready](docs/images/downloads.webp)

Six files for your place and dates: months, days, usual months and every single hot spot as CSV, a text that explains every column, its unit, its error and how to cite it, and the region report as PDF. Their names hold the place and the dates. They are prepared while you read. A line beside **Files** says when all of them are ready, and each shows its size.

Charts on every page have a button that saves them as a picture, with title, place, colours and source, and many can be switched to their numbers.

### The region report

Choose a country, a state or an area of your own and up to twelve months. Fire Atlas then draws a PDF that anyone can read: where it burned and when, the busiest places from close by, the fire season, every day, each month against its usual, the strongest hot spots, places that burn all year, and every year since 2000. MODIS, VIIRS and the common scale stand side by side.

## The flame that answers questions

![The flame has answered a question about a day](docs/images/flame.webp)

A small flame sits at the bottom right of the page of a day. It is a chatbot, drawn by us. It waves, falls asleep when nobody comes, looks things up on its laptop, and speaks its answer word by word.

- **It explains the day** in simple words or in detail, only from the figures on that page.
- **It knows Fire Atlas,** NASA's fire data, MODIS and VIIRS, and says how the scale is made.
- **It understands your language.** Type, or press the microphone and speak when it says Listening. Nothing is sent before you press send.
- **It stays with fire.** Other questions it turns down in a friendly way.
- **It is respectful.** An answer never has an emoji. Only a hello or a goodbye gets one, and it fits what you wrote.
- **It is careful.** It never sees who you are, and it says that it can make mistakes, so check its answers.

The answers come from an open model that runs at Groq. The key stays on the server and never reaches a browser.

## The tour

![The tour explains the tools of the map](docs/images/tour.webp)

A first visitor needs no manual. The tour starts on Home and lights up one thing after the other, in **36 short stops** and nine parts. Each part can be opened by itself, and a click beside the card ends it.

| Part | What it explains |
|---|---|
| Start | What Fire Atlas is, the tabs, and how to choose a place and a time |
| Overview | The boxes for place and dates, the answer in one sentence, the same month in other years, and the three counts |
| Map | The three ways to look, zooming, every tool, drawing an area, Layers, the months, the legend, and where the map comes from |
| Calendar | The years, the slider, a month, a date |
| A day | The rating, where it burned, what each camera saw, the weather, the likely reason, the news |
| The flame | How to ask, by typing or speaking |
| Compare | What can be compared, side A and side B, the answer |
| One scale | The four satellites, and how they become one |
| Downloads | The six files |

## On a tablet and a phone

The pages fit a laptop, a tablet and a phone, upright and sideways. These pictures show the same pages on a tablet with 820 × 1180 points, such as an iPad, and on a phone with 390 × 844. The circle calendar and the burning calendar are here on both screens. They renew themselves together with the large ones under [Home](#home) and [Calendar](#calendar).

### On a tablet

<p>
<img src="docs/images/tablet-home.webp" alt="Home on a tablet" width="270">
<img src="docs/images/tablet-ring.webp" alt="The circle calendar on a tablet" width="270">
<img src="docs/images/tablet-overview.webp" alt="Overview on a tablet" width="270">
<img src="docs/images/tablet-map.webp" alt="Map on a tablet" width="270">
<img src="docs/images/tablet-calendar.webp" alt="Calendar on a tablet" width="270">
<img src="docs/images/tablet-day.webp" alt="A day on a tablet" width="270">
</p>

### On a phone

The tools of the map fold to their pictures, a swipe turns the year, and the flame leans out of the way while you read.

<p>
<img src="docs/images/phone-ring.webp" alt="The circle calendar on a phone" width="160">
<img src="docs/images/phone-overview.webp" alt="Overview on a phone" width="160">
<img src="docs/images/phone-map.webp" alt="Map on a phone" width="160">
<img src="docs/images/phone-calendar.webp" alt="Calendar on a phone" width="160">
<img src="docs/images/phone-day.webp" alt="A day on a phone" width="160">
</p>

---

## How it works

```mermaid
flowchart LR
    A["Yearly country files<br/>one country, no key"] --> C["Read and filter"]
    B["FIRMS Area API<br/>the whole world, free key"] --> C
    C --> D[("PostgreSQL<br/>MODIS and VIIRS tables,<br/>each day counted once")]
    D --> E["Compare MODIS and VIIRS<br/>per 2° zone, month, day or night"]
    E --> F["One record in<br/>MODIS-equivalent detections"]
    E --> G["Test on years left out"]
    F --> H["Counts, usual month,<br/>map cells, summary"]
    H --> I["Web API"]
    I --> K[("Redis<br/>views in use")]
    H --> J["CSV files and PDF"]
    I --> P["The pages:<br/>globe, map, calendar"]
```

1. **Download.** The whole world comes from NASA's Area API, newest first. A single country can also come from the yearly country files, without a key.
2. **Read and filter.** Hot spots with low confidence are left out: under 30% for MODIS, and `l` for VIIRS.
3. **Store.** Everything goes into one PostgreSQL database, with a table for MODIS and one for VIIRS. Final data replaces near-real-time data for the same day, so no day is counted twice.
4. **Compare.** Where both sensors flew, their ratio is worked out for each place, month, and day or night pass.
5. **Merge.** Every day becomes one number in the same unit, whichever satellites saw it.
6. **Test.** Each year is left out in turn and worked out from VIIRS alone, then compared with what MODIS reported.
7. **Analyse.** The merged record gives counts over time, the usual month, maps and a written summary.
8. **Answer.** The web API sends only what is asked for: the side of the globe that faces you, and more of a region as you zoom in. Views in use are kept in Redis, so the next visitor gets them at once.
9. **Keep up.** New days from NASA are added every three hours.

## The data

| Satellite | Sensor | Pixel | Launched | Fire record begins | Needs the key |
|---|---|---|---|---|---|
| Terra | MODIS | 1 km | 18 December 1999 | 1 November 2000, until 30 November 2026 | No |
| Aqua | MODIS | 1 km | 4 May 2002 | 4 July 2002 | No |
| Suomi NPP | VIIRS | 375 m | 28 October 2011 | 20 January 2012, until 1 November 2026 | Yes |
| NOAA-20 | VIIRS | 375 m | 18 November 2017 | 1 April 2018 | No |

- **Standard and near-real-time:** NASA publishes near-real-time data within hours and replaces it some months later. Standard data takes over the days that it covers.
- **Zero and unknown:** a day that was imported and has no hot spot is zero. A day that was not imported is unknown and is never counted as zero.
- **Place and time:** hot spots are kept with their exact place, and also counted on a 0.25° grid per UTC day.
- **The store:** [how the data is fetched and kept](docs/data.md) has the tables and the commands.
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

## How exact it is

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

### Measured on NASA's data

This is the typical monthly error, read from the live website on December 31, 2026. It covers the whole world, on years that the scale had not seen. Lower is better. The figures change a little when more years are loaded and when NASA corrects its data.

**VIIRS on Suomi NPP**, tested on 11 years, 2012 to 2022:

| Size of area | Fire Atlas | One ratio everywhere | Pixel area only | Chance alone, about |
|---|---:|---:|---:|---:|
| A whole country | **6.2%** | 19.0% | 42.1% | 0.9% |
| 2° square, about 220 km | **13.2%** | 27.4% | 46.1% | 3.9% |
| 1° square, about 110 km | **19.1%** | 31.4% | 48.1% | 6.8% |
| 0.5° square, about 55 km | **26.2%** | 36.9% | 51.0% | 11.4% |
| 0.25° square, about 28 km | **36.0%** | 44.9% | 55.4% | 18.8% |

**VIIRS on NOAA-20**, tested on 5 years, 2018 to 2022:

| Size of area | Fire Atlas | One ratio everywhere | Pixel area only | Chance alone, about |
|---|---:|---:|---:|---:|
| A whole country | **7.0%** | 19.2% | 42.6% | 0.9% |
| 2° square, about 220 km | **14.5%** | 27.9% | 46.7% | 4.0% |
| 1° square, about 110 km | **20.4%** | 32.2% | 48.8% | 6.8% |
| 0.5° square, about 55 km | **27.6%** | 37.8% | 51.8% | 11.5% |
| 0.25° square, about 28 km | **37.2%** | 45.8% | 56.2% | 18.8% |

The automatic tests run the same on made-up data, where the right answer is known. The `accuracy` command measures it for the country that you name.

## What "usual" means

A month is compared with the same month in all other years, by the median and the middle half (25th to 75th percentile).

- Only complete months count as history.
- When the month is still running, its first days are compared with the same first days of the other years.
- With fewer than five other years, Fire Atlas says that it needs more history.

## Fire seasons

A season is a run of dates on which more burns than the year's average pace. A place can have several seasons, or none when it burns evenly all year.

For each year, the season starts when a tenth of its fire has happened, ends when nine tenths have, and peaks in its busiest week. Fire Atlas gives the usual dates, how much they vary, and every single year.

## Weather, news and likely reasons

Figures alone do not tell what happened. So the page of a day adds three things, each with its source.

- **Weather.** Temperature, rain, moisture and wind where it burned most, from [NASA POWER](https://power.larc.nasa.gov/), with [Open-Meteo](https://open-meteo.com/) as the second source. If you asked for an hour, the weather of that hour comes first.
- **News.** Only large fires in the chosen place, and what they do to the climate, the air and wildlife. That means a forest, grass, crop or peat fire of at least 100 hectares, a burning landfill, a fire that its story describes as large, or a fire in buildings in which at least ten people died. Fires listed by NASA (EONET) and Copernicus come first, then newspapers. Small fires, fires that became fewer, politics, crime and money are left out. Headlines in other languages are translated and marked. When there is no such story, the page says so, and it shows none from somewhere else. [The whole rule](docs/data.md#news-of-a-day)
- **Likely reasons.** Crop burning, forest fire, peat or grassland, from the place and the month. Satellites see heat and not its cause, so this is always called a guess.

## Limitations

- **Observations, not fires.** Hot spots do not measure how much land burned.
- **The hour of the pass.** After 2022, the common scale follows VIIRS, which looks in the early afternoon and at night. If people begin to burn later in the day, VIIRS misses those fires, and one scale falls although the burning goes on. This has happened in Punjab: crop fires peaked between 1 and 2 PM until 2021, and after 4 PM in recent years ([Jethva 2026](https://www.mdpi.com/2072-4292/18/10/1506)). MODIS on Aqua has drifted to about 4 PM there and sees some of them ([NASA](https://science.nasa.gov/earth/earth-observatory/aqua-satellite-eyes-punjab-fires/)). For Punjab on November 8, 2026, the website shows 1,407 hot spots of MODIS and about 77 on one scale. So a "less than usual" there in recent years means fewer hot spots at the hour of the pass. It does not prove less burning. When MODIS stands far above one scale, look at both.
- **Clouds and smoke** hide fires from both sensors, and days without a satellite pass are not corrected.
- **The accuracy** is measured against MODIS, which is the yardstick here and not the truth. MODIS misses small fires and fires under cloud. The test ends in 2022, so it does not show the effect of a new hour of burning.
- **Steady heat** such as gas flares and steel works is in the data and is not removed. The map can outline places that burn all year.
- **Small areas** are less certain than large ones. In single map cells, most of the error is chance.
- **Fire power** is kept as reported. Only the counts are put on one scale.
- **NOAA-21** (VIIRS since 2023) is not used, because it never flew beside MODIS while MODIS was stable.
- **The newest months** are near-real-time data and less exact until NASA replaces them.

---

## What each part is built with

| Part | Tools |
|---|---|
| Language | Python 3.10 or newer |
| Store | PostgreSQL 16 or newer, read with psycopg |
| Sums and packing | NumPy, and H3 for the honeycomb |
| Views in use | Redis, optional |
| Web API | FastAPI, uvicorn |
| Pages | React 18, TypeScript, CSS, Vite 7 |
| Region report | ReportLab |
| Charts and map | Apache ECharts 6, MapLibre GL JS 5, H3 |
| Street map | OpenStreetMap through OpenFreeMap |
| Satellite pictures | NASA Blue Marble, Sentinel-2 cloudless by EOX, and MapTiler close by |
| Answers of the flame | an open language model at Groq, optional |
| Country outlines | Natural Earth 1:10m, simplified |
| Data server | Ubuntu on Azure, Caddy, systemd |
| Website | Vercel |
| Tests and checks | pytest, Ruff, GitHub Actions |

## Architecture of the live website

```mermaid
flowchart LR
    V["Visitors"] -- "pages" --> X["Vercel"]
    V -- "questions" --> C["Caddy, https"]
    subgraph S["One small Ubuntu server on Azure"]
      C --> W["Website<br/>may only read"]
      C --> O["Weather, news and the flame<br/>may only go out"]
      W --> P[("PostgreSQL")]
      W --> R[("Redis")]
      I["Import<br/>every three hours"] --> P
    end
    N["NASA FIRMS"] --> I
```

- The **pages** stand on Vercel, and one small server holds the data and answers their questions.
- It takes every push to `main` by itself, and goes back to the version before if the new one does not start.
- [The public server](docs/server.md) describes how it is set up and looked after.

### Many visitors at once

The server is small, so it works on a few questions at a time and lets the others wait a moment. When the same question comes from many visitors, it is worked out once. A full line gets the answer "busy" with a time to come back, and the page then asks again by itself. On a copy of the website with made-up fires, 150 visitors who all came in the same second got all of their 1,800 answers, half of them in a tenth of a second.

## Folder structure

```
fire-atlas/
├── backend/
│   ├── fireatlas/
│   │   ├── config.py             settings from .env
│   │   ├── database.py           the PostgreSQL store and its tables
│   │   ├── spots.py              how hot spots are packed
│   │   ├── areas.py              study areas: country, rectangle or drawn shape
│   │   ├── states.py, places.py  states of a country, and the country of a hot spot
│   │   ├── demo.py               the made-up data set with a known answer
│   │   ├── main.py, cli.py       the web app, and the commands for the terminal
│   │   ├── reading.py, kept.py   connections that only read, and views in Redis
│   │   ├── crowd.py              many visitors at once
│   │   ├── security.py, roles.py what protects the public website and its database
│   │   ├── outside.py, asking.py weather of a place on a day, and questions to free services
│   │   ├── news.py, about.py     news of a place on a day, and whether a story is about a large fire there
│   │   ├── agencies.py           large fires listed by NASA and Copernicus
│   │   ├── shelf.py              news that was found before, kept on the disk
│   │   ├── summaries.py          a publisher's own headline and short description
│   │   ├── translate.py          headlines in English
│   │   ├── chat.py, greeting.py  the answers of the flame, by a model at Groq, and its hello and goodbye
│   │   ├── ingest/               read FIRMS files, download them, import the whole world
│   │   ├── harmonization/        the common scale, its tests, and silent satellites
│   │   ├── analysis/             counts, days, seasons, the usual month, pieces of the map
│   │   ├── report/               the region report as a PDF
│   │   ├── routes/               the web API
│   │   ├── pages/                the page that shows how far the import is
│   │   ├── web/                  the finished pages, made from frontend/
│   │   └── reference/            outlines of countries and states, and names of towns
│   ├── tests/                    automatic tests, no internet needed
│   ├── pyproject.toml            project, test and lint settings
│   ├── requirements.txt          the Python packages
│   └── requirements-server.txt   the same with exact versions, for the server
├── server/                       sets up the public server
├── frontend/
│   ├── src/
│   │   ├── App.tsx, address.ts   the frame of the pages, and links that open the same view
│   │   ├── api.ts, loading.ts    questions to the web API
│   │   ├── memory.ts, needs.ts   answers that are remembered, and what a page will ask for
│   │   ├── picture.ts            saves a chart as a picture
│   │   ├── map/                  the globe in pieces, fire, streets and satellite pictures
│   │   ├── home/                 the opening page and its scenes
│   │   ├── pages/                one file for each page
│   │   └── components/           charts, calendars and controls
│   └── tests/                    tests for numbers, links and the pieces of the map
├── docs/
│   ├── method.md                 the method in full, with formulas and limits
│   ├── data.md                   how the data is fetched and kept
│   ├── api.md                    the web API
│   ├── server.md                 the public server and what protects it
│   └── images/                   the pictures of this README
├── Report/                       the Fire Atlas Encyclopedia, a guidebook of the whole project
├── scripts/
│   ├── build_reference.py        makes the outlines and the names of towns
│   └── circle_calendar.mjs       takes the pictures of the two calendars again
├── .github/
│   └── workflows/                automatic checks on every push, and the daily pictures of the two calendars
├── start.bat, start.sh           start everything, on Windows or on macOS and Linux
└── LICENSE
```

## Run it locally

You need [Python 3.10 or newer](https://www.python.org/downloads/) and [PostgreSQL](https://www.postgresql.org/download/). The commands are for PowerShell.

```powershell
git clone https://github.com/SAYANDEEP-2003/Fire-Atlas.git
cd Fire-Atlas
```

Then double-click **start.bat**, or run `sh start.sh` on macOS and Linux. The first time it

1. installs the Python packages into the folder `.venv`,
2. asks for the password that you chose for PostgreSQL's own user `postgres`, which it does not keep,
3. makes the database, with a password of its own in the file `.env`, which Git ignores,
4. opens <http://localhost:8000>.

### Fill it

The commands run in the `backend` folder.

```powershell
cd backend
..\.venv\Scripts\python -m fireatlas.cli import India   # the whole history of a country, no key needed
..\.venv\Scripts\python -m fireatlas.cli accuracy       # how accurate the common scale is on it, by size of area
..\.venv\Scripts\python -m fireatlas.cli demo           # made-up numbers instead, to look around
..\.venv\Scripts\python -m fireatlas.cli keep-up        # or the whole world, which takes days and needs the key
```

While Fire Atlas runs, <http://localhost:8000/docs> lists the web API and lets you try it.

### The NASA key

The history of a country needs no key. The latest months, VIIRS on Suomi NPP and the whole world do.

1. Ask for a free key at <https://firms.modaps.eosdis.nasa.gov/api/map_key/>.
2. Add this line to the file `.env` in the project folder: `FIRMS_API_KEY=your-key`. Git ignores the file, so the key is not published.
3. Check it. The answer never shows the key.

```powershell
cd backend
..\.venv\Scripts\python -m fireatlas.cli key
```

### Sharper satellite pictures, optional

Without a key, Satellite uses free pictures at every zoom. With one, MapTiler's pictures lie over them close by. When its free 100,000 requests a month are used up, the free pictures stay.

1. Make a free account at [MapTiler](https://www.maptiler.com/) and a key. No card is needed.
2. Every visitor's browser gets this key, so allow it only for your website's address.
3. Add it to the file `.env`: `MAPTILER_KEY=your-key`.

### Headlines from other languages, optional

Without a key, the news shows stories in English. With a key for [the flame](#the-flame-optional), its model also translates headlines and summaries. With a key of [Azure Translator](https://azure.microsoft.com/products/ai-services/ai-translator) in its free tier F0, Azure does it. Add it to the file `.env`: `TRANSLATOR_KEY=your-key`.

### The flame, optional

With a key of [Groq](https://console.groq.com/keys), [the flame](#the-flame-that-answers-questions) sits on the page of a day. Groq's free tier needs no card and allows a few questions a minute. Without a key there is no flame.

1. Make a free account at Groq and a key.
2. Add it to the file `.env`: `GROQ_API_KEY=your-key`. It stays on the server. The browser never gets it.

### Change the pages

The finished pages are in the repository, so you need [Node.js](https://nodejs.org/) 20.19 or newer only to change them.

```powershell
cd frontend
npm ci
npm run dev      # the pages while you work on them, with the web API of the running app
npm test
npm run build    # puts the finished pages into backend/fireatlas/web
```

On the internet the pages stand on Vercel, and `vercel.json` says how it builds them and which server they ask.

## API

All addresses start with `/api/v1`. [The API in full](docs/api.md) has every address, with the errors and how to choose a place.

| Address | What it gives |
|---|---|
| `/status`, `/progress`, `/countries`, `/shapes` | what is stored, how far the import is, countries and states |
| `/series`, `/compare`, `/days`, `/seasons` | counts, a month against its history, every day against other years, fire seasons |
| `/sensors`, `/satellites`, `/harmonization` | the sensors as reported, and the common scale with its test |
| `/map/piece/...`, `/map/brightest` | one piece of the globe: density, honeycomb or single hot spots |
| `/map/grid`, `/map/months`, `/map/difference`, `/map/hotspots`, `/map/steady` | whole areas for the map |
| `/day`, `/day/.../weather`, `/day/.../news`, `/day/.../chat` | one day in detail, its weather, its news, and questions to the flame |
| `/summary`, `/imagery`, `/reports/...` | the selection in sentences, NASA pictures of a day, CSV files and a PDF |

On your own computer there are also addresses to import and to make demo data. The public website does not have them.

## Tests

```powershell
cd backend
..\.venv\Scripts\python -m pip install -e ".[dev]"
..\.venv\Scripts\python -m pytest
..\.venv\Scripts\python -m ruff check .
```

The tests start a small PostgreSQL server of their own in a temporary folder and never touch your data.

| What is tested | How |
|---|---|
| The scale | A made-up world with a known answer. The tests check that the scale finds it |
| The website | Every address, with right and with wrong questions |
| The protection | The tests attack a private copy of the website the way a stranger would |
| Crowds | Many visitors at once, and a server that is busy, slow or starting again |
| News | Headlines of real papers, most of them, that must pass or must be left out |
| The pages | Numbers, links, the pieces of the map, the tour, the calendar, and all texts below a dash |

GitHub runs all of them on every push, on Python 3.10 and 3.13.

## Security

The pages hold no secret, and the server behind them can only read. The database and Redis have no network address, there is no database password to steal, and the NASA key is known to the import alone. [The public server](docs/server.md) lists what protects it, and the tests attack a private copy of the website.

---

## Questions and answers

**Does more hot spots mean more fire?** Not when the satellites differ. VIIRS reports the same fire several times as often as MODIS. Compare years on one scale.

**Why does the record start in November 2000?** That is where NASA's fire record of MODIS on Terra begins in FIRMS, although Terra was launched in December 1999.

**Why does MODIS sometimes show far more than one scale after 2022?** Its satellites pass later in the day now. Where fires are lit in the late afternoon, as in Punjab, MODIS catches some that VIIRS misses. See [Limitations](#limitations).

**Why is there no data of Suomi NPP after 1 November 2026?** NASA [ended it](https://www.earthdata.nasa.gov/news/blog/transitioning-from-suomi-npp-viirs-omps-what-firms-users-need-know) the next day. NOAA-20 carries the same camera and goes on.

**How new is the newest data?** NASA publishes hot spots within hours. Fire Atlas looks for them every three hours and shows whole days.

**Can I use the numbers?** Yes. Name NASA FIRMS as the source of the hot spots, and Fire Atlas for the common scale.

**Does it cost anything?** No. There are no ads, no accounts and no tracking.

**Does it say who lit a fire?** No. Satellites see heat, not its cause.

## What comes next

- NOAA-21, when its record can be tied to the common scale through NOAA-20
- Burned area beside the hot spots, to say how much land burned
- More languages for the pages themselves

## The guidebook

**[The Fire Atlas Encyclopedia](Report/Fire%20Atlas%20Encyclopedia.pdf)** explains the whole project in plain words, one topic to a page: fire seen from space, every language and tool and why it was used, the data, the common scale step by step, fire around the world, every page of the website, the server and its safety, and how to run it yourself. It has 166 pages, with a table of contents, 66 figures, a glossary, references and an index.

## Changes by date

The newest day comes first.

### January 2, 2027

- **Added:** a conclusion, which says that the project is complete, and [Suggestions](#suggestions), with a button to write about a problem or an idea
- **Changed:** in this README, the tablet and the phone have headings of their own, and the tablet has a sixth picture: Home with the globe
- **Added:** this README shows the pages on a tablet too, beside the phone, with both calendars on each
- **Added:** the circle calendar and the burning calendar on a tablet and on a phone renew themselves as well, in the same run as the large ones
- **Added:** the picture of the burning calendar in this README renews itself as well. When a new day has joined, GitHub takes it together with the circle calendar, and each picture has its own last day beside it
- **Changed:** GitHub takes the pictures at 8:07 UTC, which is 1:37 in the afternoon in India, and looks again at 18:07 UTC. It often starts timed work late, so there are more tries in between, and one that starts a little early waits for 8:07

### January 1, 2027

- **Fixed:** when two visitors asked for news right after the server started, one could throw away the answer that was just kept for the other, and the archive was asked again. This could also make one of the checks on GitHub fail now and then

### December 31, 2026

- **Added:** the picture of the circle calendar in this README renews itself. Once a day GitHub opens the live website, and when a new day has joined the ring it takes the picture again, with its date
- **Changed:** the tech stack at the top of this README is a set of logos, each with its name below, for a light and a dark page. HTML and JavaScript are named too
- **Changed:** the words beside the flame are "Ask me anything", without an emoji. When its window opens, its greeting fits the hour
- **Changed:** the flame puts no emoji behind its answers any more. Only when a visitor says hello or goodbye it uses one, and it fits what was said and is not always a smile
- **Added:** the [Fire Atlas Encyclopedia](Report/Fire%20Atlas%20Encyclopedia.pdf), a guidebook of 166 pages with a glossary, references and an index
- **Added:** the tech stack as badges with icons at the top of this README
- **Changed:** the picture of the flame shows an answer with its estimates told as estimates
- **Added:** pictures of the live website, with NASA's data
- **Changed:** this README is written anew around the pages: what each one shows, the flame, the tour, what makes Fire Atlas different, and questions with answers
- **Fixed:** the flame gives every figure on one scale as an estimate with "about", also for the days before and after and for other years, and never says that it was counted
- **Fixed:** the flame no longer tells a likely cause as certain, and no longer calls the count on one scale hot spots. It gets both in clearer words, and an answer that still says it is put right
- **Fixed:** on a phone, the word Loading and the hint for drawing no longer lie over the dates, the choices or the scale bar of the map
- **Fixed:** a turned fire rating is now also put right when the flame writes it with narrow spaces or as a percentage
- **Fixed:** on a phone, the hint to zoom in has a line of its own below the map and covers nothing any more
- **Fixed:** on a phone, the hint while you draw an area fits on the screen, with its Cancel button
- **Fixed:** NASA's Terra took its last fire data on 1 December 2026. The site says so now on Overview, One scale and the page of a day, and its silence since then no longer hides the figures of MODIS
- **Fixed:** a past month is compared with all other years, not only with the years before it. So "the most on record" is true for the whole record
- **Added:** a note where MODIS counts far more fire than one scale since 2023. There, many fires may burn after VIIRS has passed, so a low count does not prove less fire. It stands on Overview, in Compare, on the page of a day and in the region report
- **Added:** the trend over the full years, below the chart of the years on Overview: how much the count changes in a year, and whether that is more than chance (Theil-Sen slope and Mann-Kendall test)
- **Added:** Compare says how sure a difference between two sides is, from the known error of one scale
- **Fixed:** what you chose in Compare is still there when you come back from another page
- **Fixed:** the microphone of the flame says Connecting first, and Listening only when the browser takes in sound. An end without a word is tried once more and then explained, and a short pause no longer cuts off a question on a computer
- **Fixed:** on a phone, the choices of Compare no longer lie over each other, both dates fit on the screen, and the two buttons of the map in Overview keep apart
- **Fixed:** the number beside the dates on the map is of the chosen place. It was of the whole world while the globe showed all fire
- **Changed:** who chooses ten years or more on Overview reads the trend beside the answer for the last month
- **Changed:** plainer words where a number could mislead: how many VIIRS hot spots go with one of MODIS, which month the summary judges, what VIIRS alone can say, and why the hours of a day can add up to a little more than its count
- **Changed:** a map says that it is loading until it is drawn, and asks again by itself when the server is busy
- **Added:** a sixth file on Downloads with the meaning and the unit of every column, the error, the limits, and how to cite NASA's data and Fire Atlas
- **Changed:** the names of the downloaded files hold the place and the dates, and the table by day says how many days each satellite saw
- **Added:** a note that the mean fire power mixes both sensors, and a link from One scale to the full method
- **Fixed:** the flame turned the fire rating around and spoke of "fire on 99 of every 100 days". It now says that a day had more fire than 99 of every 100 days, and the other comparisons reach it in full sentences too
- **Added:** a limit of the common scale, in this README: fires that are lit after the satellites have passed, as in Punjab since about 2022
- **Added:** every list can be typed into as well as picked from, and dates can be typed
- **Added:** the area of your study goes with you to Calendar, Compare and Downloads, also one that you drew. In Compare, each side chooses its own region and dates
- **Added:** Hot spots on the map shows every hot spot in an area that you draw, for MODIS, VIIRS or both, month by month. A card then lets you study the area or remove it
- **Added:** the tools of the map fold to their pictures, full screen has a way back, and a small "i" says where the map comes from
- **Added:** questions to the flame can be spoken
- **Added:** a tour in nine parts that explains every page, every button and the flame
- **Added:** headlines in other languages are translated by the model of the flame when there is no translator
- **Added:** a waiting line for many visitors at once. The same question is worked out once, and a page asks again by itself when the server is busy
- **Added:** the import stops before the disk is full, and says so
- **Changed:** the button with three lines on the map says Expand when the side bar is closed, and Collapse when it is open
- **Changed:** the ring on Home is drawn anew: each day is a small tile, and strong fire glows
- **Changed:** the page of a day is for reading only. The flame greets by the time of day and no longer has a pause button
- **Added:** large fires that NASA (EONET) and Copernicus list for the chosen place and date, beside the newspapers
- **Changed:** the ring of days on Home always shows the whole world, from the first day of the record to the newest, whatever place is chosen on the other pages
- **Changed:** news is only about large fires: on the land, or in buildings with at least ten deaths. Politics, crime, heat and drought are out, and so is every fire in another place
- **Changed:** one short line under the chat box. What happens to your words is on One scale, under Where the rest comes from
- **Changed:** the region report is drawn in half the time, is half as large, and is prepared while Downloads is open. The last ones are kept
- **Changed:** the note that the record is still loading goes by itself once the whole record is there and on one scale
- **Changed:** the server answers pages at this website's own address on Vercel, and no longer at every address there that begins with `fire-atlas`
- **Fixed:** news that was there but did not show: the archive is asked again in the background, packed pages can be read, a story stays when its paper cannot be opened, and what was found is kept after a restart
- **Added:** on One scale, the reason below every missing figure of a satellite: not measuring yet, stopped, not loaded yet, no fire there, or too few shared days
- **Removed:** the button Copy link and its part of the tour. The address in the browser still holds the place and the dates
- **Fixed:** fires in Scotland, America and Australia passed as news from India, because a district of Sikkim is called South and a town in Karnataka is called Hassan
- **Changed:** the rule for news is stricter: no small fire, no fire that went down, no lack of gas, no cooking with wood, no money. Burning landfills, harmed wildlife, smoke of wildfires and their link to the climate are in, and large fires that harm nature come first
- **Fixed:** a headline made from an address no longer shows a number that lost its decimal point
- **Changed:** on Downloads, one line beside Files says that the files are being prepared, and then that they are ready. Until then all the files stay closed, and after it each shows its size. A new place or new dates prepare them again
- **Changed:** on One scale, a figure that is on its way says Loading and comes by itself, also after a break in the connection. Where nothing is stored, it says No data available
- **Fixed:** the counts of each satellite for the whole world are added up about sixteen times faster, so One scale no longer runs out of time. With a state or a drawn area it shows the whole country, where it had failed
- **Fixed:** a very large drawn area shows an even part of its hot spots, where it showed an error
- **Fixed:** the waiting line for many visitors also keeps its limit on Python 3.10 and 3.11
- **Added:** a button that saves a chart, or the calendar of all days, as a picture with its title, place, colours and source
- **Added:** a latitude and a longitude choose the area around that point on the map
- **Added:** the flame also answers general questions about itself, about Fire Atlas and about NASA's fire data
- **Added:** what the challenge asks for, and where to find it, in this README
- **Fixed:** the axis of a chart with very little fire showed the same number several times
- **Fixed:** One scale says that its first figures are for all places together
- **Fixed:** the API and server documents named an address that no longer exists and left out two that do
- **Removed:** two charts that no page used any more, with their styles

### December 30, 2026

<details>
<summary>42 changes</summary>

- **Added:** the pages: Overview, Map, Calendar, a page for every day, One scale and Downloads
- **Added:** a globe that loads only the side you see, and more of a region as you zoom in. Requests for a view that you left are cancelled
- **Added:** fire as a soft glow, then a honeycomb, then single hot spots
- **Added:** streets, buildings, rivers and parks from OpenStreetMap, and satellite pictures from Sentinel-2
- **Added:** every side of the globe in Satellite, and MapTiler's sharper pictures close by, for a server that has a key
- **Added:** likely reasons for the fire of a day, from its place and season
- **Added:** the weather and the news of the chosen place, date and hour, anywhere on Earth, with short summaries, links and translated headlines
- **Added:** new days arrive while the import is still loading the old years
- **Added:** the pages can stand on Vercel and read from the data server
- **Added:** when each satellite was launched, when its camera took its first picture, and when its fire record begins
- **Added:** automatic checks of the pages on every push
- **Added:** Home, which tells how two sensors become one record in scenes that move as you scroll, and asks for a country and a month at its end
- **Added:** a guided tour through all pages
- **Added:** Compare: two months, years, date ranges or places side by side, or a month against its usual
- **Added:** the region report, an illustrated PDF for any country, state or drawn area
- **Added:** one double-click to install, set up and start everything
- **Changed:** Vite 7 and ECharts 6, without known weaknesses
- **Changed:** maps that list every cell are for one place, so that no single question can tire the server
- **Changed:** the set-up makes up its own database password
- **Fixed:** the second weather source is asked only for values that it lists, and the news page says whether there is no story or no answer
- **Fixed:** the grid of countries is made once, however many visitors ask for it at the same moment
- **Fixed:** the ring of years on Home keeps its thin rings while only a few years are loaded, and shows since when each satellite has recorded fire
- **Fixed:** a year that is still loading no longer looks like a year without fire
- **Fixed:** the names of new satellites above the yearly bars show only in the year in which the satellite really started, and never lie over each other
- **Fixed:** nothing is called usual until five other years are complete
- **Fixed:** a news story is shown only if its headline or its own description is about fire and names the chosen place or a place inside it. When there is none, the page says so plainly
- **Added:** a second free source of news, GDELT's daily files, for when its search does not answer. They reach back to April 2013
- **Added:** the page of a day asks for the news again by itself until the archive has answered
- **Fixed:** the likely reason for the fire of a day is given for every country, and for the whole world by its countries. It was only known for India
- **Changed:** answers stay in Redis for a day, and new data no longer empties it: an older answer comes at once and is renewed right after
- **Changed:** the figures of a place and date are asked for as soon as they are chosen, and the browser remembers them, so pages that were open before open at once
- **Changed:** one day of the whole world is read about a third faster
- **Added:** an assistant on the page of a day that explains its figures in the language of the question, for a server that has a Groq key
- **Removed:** the question box on Downloads. Questions have their place on the page of a day now
- **Added:** a note under Suomi NPP on One scale, that it stopped sending data after November 1, 2026
- **Added:** the same date on Home, wherever it names Suomi NPP, and beside its launch on One scale
- **Changed:** a figure of One scale that needs years which are not loaded yet says so
- **Fixed:** on small phones, the words on Home no longer lie over the ring of years
- **Added:** a flame at the bottom right of the page of a day that answers questions in a small window. It waves, sleeps, works on a laptop while it looks for an answer, and moves its mouth while the words appear
- **Changed:** the assistant keeps to what the page shows, and goes through it part by part when asked for details
- **Removed:** the box for questions inside the page of a day. The flame has taken its place
- **Changed:** Satellite shows the same roads, railways, rivers, borders, buildings and names as Normal, from the same zoom on and in lighter colours. The fire looks as before and stays on top

</details>

### December 29, 2026

<details>
<summary>17 changes</summary>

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
- **Changed:** the store is now PostgreSQL, with a table for MODIS and one for VIIRS, because one file was too small for the whole world
- **Added:** the import of the whole world, newest first, which goes on after a stop and then adds new NASA data by itself
- **Added:** the map in pieces: only the side of the globe in view, and more detail for a region as you zoom in
- **Added:** Redis for the views in use, optional
- **Added:** the states and provinces of 245 countries, one day in detail, and its weather and news
- **Added:** the public server: a website that only reads, limits for each visitor, and tests that attack it

</details>

### December 28, 2026

<details>
<summary>6 changes</summary>

- **Added:** counts per day, month and year on the common scale
- **Added:** the usual month: any month against its median over the earlier years
- **Added:** counts per map cell, unusual places, and single hot spots with their weight
- **Added:** a selection described in plain sentences
- **Added:** CSV files and a one-page PDF
- **Added:** imports in the background, and the first part of the web API

</details>

### December 27, 2026

<details>
<summary>7 changes</summary>

- **Added:** the common scale: how many MODIS detections one VIIRS detection stands for, per zone, month, and day or night
- **Added:** one merged record of both sensors, in MODIS-equivalent detections
- **Added:** the test of the scale on years that it was not made from
- **Added:** a made-up data set with a known answer, always marked as made up, and tests that check the scale against it
- **Added:** imports: a file that was downloaded by hand, a country's whole history, which carries on after a stop, and the latest months
- **Added:** [the method in full](docs/method.md)
- **Changed:** this README: a fuller form, with this list of changes by date

</details>

### December 26, 2026

<details>
<summary>10 changes</summary>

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

</details>

### November 15, 2026

<details>
<summary>1 change</summary>

- **Added:** the first version: a regional dashboard with Docker and a PostGIS database, replaced in December

</details>

## Conclusion

Fire Atlas began with one question: was this month's fire really unusual, or did only the satellite change? It now answers that question for 245 countries, their states and any area that you draw, with one continuous record of MODIS and VIIRS since 1 November 2000. How exact that record is was measured on [years that were left out](#how-exact-it-is), and its [limits](#limitations) are written down.

**This project is complete.** Everything that [the challenge asks for](#what-the-challenge-asks) is built, and the website is live. From here on it keeps itself up to date: new NASA data arrives every few hours, and the two calendars in this README renew themselves. The points under [What comes next](#what-comes-next) are ideas for later, not missing parts.

## Suggestions

Did you find a problem, or do you have an idea? Please write it on the Issues page of this repository. The button opens a new one. You need a free GitHub account for it.

<a href="https://github.com/SAYANDEEP-2003/Fire-Atlas/issues/new"><img src="docs/images/suggest.svg" alt="Write a suggestion" width="230"></a>

This helps to understand it quickly:

- **Where:** the page, such as Map or Calendar, or the part of this README
- **What you chose:** the place and the dates
- **What you saw,** and what you expected instead. A picture of the screen helps
- **With what:** a laptop, a tablet or a phone, and which browser

Everyone can read an issue, so please leave out anything private. You can also read [what others have written](https://github.com/SAYANDEEP-2003/Fire-Atlas/issues).

## Credits

- **Fire data:** [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/), part of NASA's Earth Science Data and Information System. NASA does not endorse this project.
- **Weather:** [NASA POWER](https://power.larc.nasa.gov/), and [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) as the second source.
- **News:** [NASA EONET](https://eonet.gsfc.nasa.gov/), [Copernicus Emergency Management Service](https://mapping.emergency.copernicus.eu/) (© European Union), and [the GDELT Project](https://www.gdeltproject.org/). Fire Atlas shows the headline, the publisher's own short description and the link. Headlines in other languages are translated with Azure Translator, or by the model of the flame.
- **Likely reasons outside India:** van der Werf and others, [Global fire emissions estimates during 1997-2016](https://doi.org/10.5194/essd-9-697-2017). The sources for India and for gas burned at oil fields are named in `frontend/src/reasons.ts`.
- **Answers of the flame:** open models by OpenAI, run by [Groq](https://groq.com/). They can be wrong. The flame itself is our own drawing.
- **Honeycomb:** [H3](https://h3geo.org/), Apache License 2.0.
- **Street map:** © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, through [OpenFreeMap](https://openfreemap.org/) and [OpenMapTiles](https://openmaptiles.org/).
- **Satellite map:** [Sentinel-2 cloudless 2016](https://s2maps.eu) by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2016 and 2017), CC BY 4.0, and NASA's Blue Marble from far away. Close by, © [MapTiler](https://www.maptiler.com/copyright/) © OpenStreetMap contributors.
- **Charts and maps:** [Apache ECharts](https://echarts.apache.org/), Apache License 2.0, and [MapLibre GL JS](https://maplibre.org/), BSD licence.
- **Region report:** [ReportLab](https://www.reportlab.com/opensource/), BSD licence.
- **Logos of the tech stack:** the shapes come from [Simple Icons](https://simpleicons.org/) (CC0), [Devicon](https://devicon.dev/) (MIT, © 2015 konpa) and [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT, © LobeHub). The sign for ReportLab is a plain drawing of our own. The names and logos belong to their owners. The letters below them are [Inter](https://github.com/rsms/inter), SIL Open Font License 1.1.
- **Letters:** [Archivo](https://github.com/Omnibus-Type/Archivo) and [Caladea](https://github.com/huertatipografica/Caladea), SIL Open Font License 1.1.
- **Names of towns and districts,** to tell where a news story is about: [GeoNames](https://www.geonames.org/) (CC BY 4.0), and [DataMeet](https://datameet.org/) (CC BY 2.5 India) for the districts of India.
- **Outlines of countries and states:** [Natural Earth](https://www.naturalearthdata.com/), public domain, India's point of view.
- **Satellite pictures:** [NASA GIBS](https://nasa-gibs.github.io/gibs-api-docs/) and Worldview.
- **Ideas from research and from other teams:** the sources are listed in [the method](docs/method.md).

Made by **Sayandeep Biswas**, Team Beyond Gravity, at the NASA Space Apps Challenge 2026.

<img src="frontend/public/beyond-gravity.svg" alt="Beyond Gravity" width="72">

## License

MIT License. See [LICENSE](LICENSE).
