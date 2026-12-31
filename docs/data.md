# Data

## Where it comes from

All fire data is from [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/). There are two ways to fill the store.

| | One country | The whole world |
|---|---|---|
| Command | `import India` | `keep-up` |
| Source | Yearly country files, and the FIRMS Area API for the latest months and Suomi NPP | FIRMS Area API |
| NASA key | Only for the latest months and Suomi NPP | Yes |
| Takes | Minutes to an hour | One to a few days, newest first |
| Space | Some hundred MB | About 10 GB, estimated from made-up hot spots |

## Commands

Run them in the `backend` folder. On Windows write `..\.venv\Scripts\python` where it says `python`.

```powershell
python -m fireatlas.cli setup                               # make the database, once
python -m fireatlas.cli import India                        # all years of a country, no key
python -m fireatlas.cli import India --recent --suomi       # also the latest months and VIIRS from 2012
python -m fireatlas.cli keep-up                             # the whole world, and then every new day by itself
python -m fireatlas.cli key                                 # does NASA accept my key?
python -m fireatlas.cli accuracy India                      # measure the scale on 2018 to 2022, no key
```

A file that you downloaded yourself can be imported too. Say which country, source and days it covers, because days without a hot spot are not in the file:

```powershell
python -m fireatlas.cli import-file fire_archive.csv India NOAA20 2024-01-01 2024-12-31
```

## The import of the whole world

- **Newest first.** The last 90 days come first, then one year after the other back to November 2000. After each step the common scale is brought up to date, so the site is useful early.
- **It leaves room.** It looks at the disk before each month and stops while 3 GB are still free. The website goes on with what is stored.
- **It says when it is done.** The record counts as whole after a round has gone through to its end and put everything on one scale. Until then the pages say how much is there.
- **It can stop at any time.** What is stored is written down day by day in `coverage`. After a restart the import looks at what is missing and goes on there.
- **It stays inside NASA's limit** of 5,000 transactions in ten minutes. It asks NASA how much is used, and waits when it has to.
- **A request that fails** is asked again day by day. What still fails is tried again in the next round.
- **New days do not wait.** While the old years load, the import looks every three hours, between two months, for days that NASA has completed since it began. It fetches them and shows them at once, and then goes on where it was.
- **After that it keeps up.** Every three hours it looks for new days. Near-real-time data of the last week is read again, because NASA still adds to it. When the final data of a day appears, it takes the place of the early data, and only the years that changed are merged again.

Every hot spot gets its country from the outlines in `reference/`, on a grid of about 1 km. Hot spots at sea or in no country are kept too.

## How a day is counted once

The early and the final version of a fire differ slightly, so they cannot be matched row by row, and adding both would count it twice. In Fire Atlas each import owns its days:

- final data replaces everything stored for its days;
- early data is only added on days without final data;
- importing the same days again replaces them.

Each step is one transaction. If it is interrupted, nothing of it is stored.

**Zero and unknown.** A day that was imported and has no hot spot is zero. A day that was not imported is unknown, and is never drawn or counted as zero. A year that is being loaded for the first time stays unknown until it is merged.

**What is left out.** Detections with low confidence: under 30% for MODIS and `l` for VIIRS. Rows without a valid place, time or satellite are dropped and counted in the import log.

## The store

PostgreSQL holds everything, in one database. MODIS and VIIRS have a table each.

| Table | One row holds |
|---|---|
| `modis_spots`, `viirs_spots` | All hot spots of one 1° square, month and satellite, packed. Nothing that FIRMS reports about place, time, power and confidence is lost |
| `region`, `region_tile` | A country, and the squares in which it has hot spots |
| `coverage`, `seen` | Which days are known for which source, with and without the days on which a satellite was silent |
| `day_count` | A country's hot spots and fire power for one day, satellite and pass |
| `shared` | What MODIS and a VIIRS satellite counted on the days that both saw, for the factors and their test |
| `factor`, `model` | The common scale and its test |
| `merged_day`, `merged_month` | A day, month or year of a 15° block of the world on the common scale, for maps |
| `merged_cell`, `merged_total` | A 0.25° cell's year, and a country's day, for counts over time |
| `import_log`, `import_state`, `changed_year` | Each import with its checksum, how far it is, and the years that wait to be merged |

As one row per hot spot, the 549 million hot spots since November 2000 would need about 55 GB. Packed by month they need a fraction of that, and many years of one place are a few rows. Maps and charts read only the ready-made sums; single hot spots are unpacked only for the small squares that someone looks at.

## Redis

Redis is optional. With `REDIS_URL` in `.env`, the finished answers that people are looking at are kept for a day after their last use and shared by all visitors. When Redis is full, it drops those that nobody asked for the longest. PostgreSQL always holds the whole record.

New data arrives often while old years load, so it does not empty Redis:

1. After a merge, every kept answer counts as older.
2. An older answer is given at once, with the header `X-Older: 1`, and worked out again right after that. The page asks once more a few seconds later and shows the new figures.
3. The eighty views that people asked for last are renewed before anybody asks again.

Redis or not, the same question from several visitors at the same moment is worked out once.

The pages help too. As soon as a country, a month or a day is chosen, the figures of the next page are asked for, before it opens. The browser remembers answers for ten minutes, so a page that was open before opens at once.

## News of a day

The news of a day is only about large fires in the chosen place and what they do to the climate, the air and wildlife, from the day before until five days after. It comes from space agencies and from newspapers. All of the sources are free and need no key.

### Space agencies

| List | What it holds | Since |
|---|---|---|
| [NASA EONET](https://eonet.gsfc.nasa.gov/) | Wildfires all over the world with the day, the spot, often the burned area, and the report behind each: NASA's Earth Observatory, GDACS (United Nations and European Commission), or the fire services of the United States | 2015, with a few fires before. Until 2024 it has few fires outside North America |
| [Copernicus rapid mapping](https://mapping.emergency.copernicus.eu/) | Fires that the satellites of the European Union's Earth observation programme mapped for fire services, mostly in Europe | March 2023 |

A fire counts when its spot lies inside the borders of the place. A fire that began up to thirty days before still counts while the list has it as open. Planned burns are left out, and so is a fire with less than 100 hectares. At most three are shown, the largest first. NASA describes its list as a general reference and not as an exact record. No open list of fires by date was found from ISRO, so it is not a source here.

### Newspapers

The stories come from the [GDELT Project](https://www.gdeltproject.org/), which allows any use of its data if it is named and linked. Fire Atlas asks two sources of it:

- **Its search**, for stories since 2017 in 65 languages. It takes one question every few seconds and does not answer every time, so the question goes on in the background, up to eight times, also when nobody waits for it.
- **Its daily files**, since April 2013. Each lists the events of one day with their place and the address of a story. Fire Atlas keeps only the stories that may be about a large fire by the words of their address, and reads the headline from the page. When a page cannot be opened, the words of its address stand for the headline, and the page of the day says so. A number that lost its decimal point in the address is left out.

A search finds words anywhere in a page, also in its menu. So every story is judged by its headline and its publisher's short description, after translation if it is in another language. Three kinds of story pass:

1. **A large fire on the land:** a forest, bush, grass, crop or peat fire, or a burning landfill. When the story gives the burned area, that decides: at least 100 hectares, which is one square kilometre, the size of one MODIS pixel. When it gives none, the story has to speak of many fires, or say that the fire was massive, spread, drove people out, killed at least three, or needed the army.
2. **A fire in buildings in which at least ten people died,** by the number in the story.
3. **Fires on the land together with the climate, the air or wildlife:** smoke that worsens the air, animals that lose their home, or a warmer climate that brings more wildfires.

A large fire that also harmed the climate, the air or wildlife comes first.

These never pass: small fires, fires that became fewer, a lack of gas or fuel, cooking with wood, money and schemes, politics, crime, war, films and sport. Heat, drought and smoke do not pass without a fire.

The fire also has to be in the place. The place, or a state, district or town inside it, has to be named, and it has to stand closer to the fire than any other country or state in the headline. A town counts only where the words around it speak of a place, because many towns are also names of people. Places with the same name are kept apart: a story about Lahore is not about India's Punjab.

What does not pass is left out. When nothing is left, the page says that no news was reported for this place and date regarding fires. It shows no story from another place. When a source gave no answer, the page says that instead.

What was found stays in a small file on the server, so a restart forgets nothing. When the rule changes, everything kept before is thrown away.
