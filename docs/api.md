# API

The app's pages use this API, and you can too. All addresses start with `/api/v1`. While the app runs on your computer, <http://localhost:8000/docs> lists every address and lets you try it.

## What is stored

| Address | Gives |
|---|---|
| `GET /status` | The countries, days and satellites that are stored |
| `GET /progress` | How far the import of the whole world is. `whole` is true once every day is there and on one scale |
| `GET /health` | Whether the app answers |
| `GET /countries`, `/shapes?region=IND` | Country codes and names, and the outlines of a country's states |

## Counts and comparisons

| Address | Gives |
|---|---|
| `GET /series` | Counts per day, month or year |
| `GET /compare` | A month against its history |
| `GET /days`, `/seasons` | Every day against other years, and the fire seasons |
| `GET /sensors`, `/satellites` | Both sensors side by side, and each satellite month by month |
| `GET /harmonization` | The scale's settings, its test, and the error per size of area |
| `GET /summary` | The selection in a few sentences |
| `GET /imagery?day=2020-11-05` | Links to NASA's satellite pictures of a place on that day |

## The map

The map asks only for the part that is in view, in the detail that its size on the screen allows.

| Address | Gives | Piece |
|---|---|---|
| `GET /map/piece/far/{row}/{column}` | Soft density, a point per 0.5° | 30° × 30° |
| `GET /map/piece/near/{row}/{column}` | A honeycomb of [H3](https://h3geo.org/) cells, about 45 km across | 10° × 10° |
| `GET /map/piece/spots/{row}/{column}` | Single hot spots, thinned evenly when there are more than can be seen | 2° × 2° |
| `GET /map/brightest` | What the brightest colour stands for, the same for all pieces | |
| `GET /map/grid`, `/map/months`, `/map/difference`, `/map/steady` | One country or a smaller area, cell by cell: sums, the months of a year, unusual places, places that burn all year | |
| `GET /map/hotspots` | Single hot spots of an area, thinned evenly when there are many. `shown_of` says from how many. For a very large area only an even part is read, and `exact` is false |

Rows are counted from 90° S and columns from 180° W, both from 0.

Measured on a made-up year with as many hot spots as 2025: one side of the globe loads 257 KB, a zoomed region of 40° × 40° loads 114 KB, and a close view of 8° × 6° loads 280 KB. The same year for the whole world at once would be 1.6 MB.

## One day

| Address | Gives |
|---|---|
| `GET /day?day=2020-11-05` | Where it burned, by state or country and by 0.25° cell, at what hours, and the strongest hot spot |
| `GET /day/2020-11-05/weather?latitude=30.9&longitude=75.8` | Temperature, rain, moisture and wind of any place on Earth, from NASA POWER or Open-Meteo. With `&at=2020-11-05T08`, an hour in UTC, also the figures of that hour |
| `GET /day/2020-11-05/news?place=Punjab&within=India` | Large fires in the place, from the day before until five days after. `kind` is `Space agency` (NASA EONET, Copernicus) or `News` (newspapers, by GDELT, with the publisher's short description). `within` says in which country it lies. When there are none, `why` says whether the archive has no story, only stories about something else, or gave no answer. While `unfinished` is true, a source is still being asked, and the same question a little later may bring more |
| `POST /day/2020-11-05/chat` | A question about the day, about Fire Atlas or about its data, as JSON: `question`, `facts` (what the page shows, in sentences) and `before` (up to three earlier questions with their answers). It answers in plain sentences, or with `why`: `busy` or `down`. `GET` on the same address says whether there is an assistant |

## Downloads

`GET /reports/hotspots.csv`, `/reports/series.csv` and `/reports/climatology.csv` give tables. `/reports/hotspots.csv?check=true` tells a page whether the list of hot spots is ready: up to 20,000 come as they are, and for more there is only the size, in the header `X-File-Size`. The name of each file holds its place and dates, such as `fire-atlas-ind-odisha-per-month-2021-02-01-2021-05-31.csv`.

`GET /reports/about.txt` explains the columns of these tables, their units, how exact the common scale is for a place of that size, and how to name NASA as the source.

`GET /reports/summary.pdf` gives the region report. It covers up to twelve months and takes the last twelve of a longer period. The whole world, or a place without any fire, gets one plain page. The last reports are kept for half an hour.

## Only on your own computer

`POST /import`, `/import/stop` and `/demo`, and `GET /key`. The public website does not have these addresses.

## Choosing a place and dates

- `region=IND` is a country, by its code. `state=Punjab` beside it is one of its states or provinces.
- `west`, `south`, `east` and `north` make a rectangle, in degrees. West may be larger than east, across the 180° line.
- `polygon=lon,lat;lon,lat;lon,lat` is an area of your own, with up to 500 points.
- `start` and `end` are dates such as `2024-10-01`. Both days are included.

```powershell
curl "http://localhost:8000/api/v1/series?region=IND&period=month&start=2024-01-01&end=2024-12-31"
```

In the answer, `harmonized` is in MODIS-equivalent detections, and `modis` and `viirs` are as reported. `null` means that the sensor did not see the period. `synthetic: true` means that the numbers are made up.

Areas are answered per 0.25° cell in counts, and exactly for single hot spots.

## Errors

| Code | Meaning |
|---|---|
| 403 | The request came from another website |
| 405 | The public website only answers questions |
| 411, 413, 415 | A question to the assistant without its length, too long, or not as JSON |
| 409 | An import is running, or the NASA key is missing |
| 422 | Something in the request cannot be used, or it asks for too much at once. `detail` says what |
| 429 | Too many requests at once. `Retry-After` says how many seconds to wait |
| 503 | The database cannot be read right now, or too many people are asking. `Retry-After` says how many seconds to wait |
