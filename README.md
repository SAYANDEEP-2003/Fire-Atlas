# Fire Atlas

Fire Atlas is about one question: how do you compare 26 years of NASA fire hot spots when the sensor changed halfway?

MODIS has reported fires from space since November 2000, and VIIRS since January 2012. VIIRS sees smaller fires, so it reports several times as many hot spots for the same burning. Put the two records together and fire seems to explode in 2012, when only the sensor changed.

It is made for the [NASA Space Apps Challenge 2026](https://www.spaceappschallenge.org/) topic "Harmonization of MODIS and VIIRS Hot Spots".

## Where the project stands

This is a fresh build that needs Python alone, with no Docker and no database server. In place so far:

- **Data:** NASA's hot spots since November 2000, downloaded per country, with each day counted once.
- **One scale:** both sensors in one record, tested on years that the scale was not made from.
- **Made-up data:** an invented world with a known answer, used by the tests. It is always marked as made up.

There is nothing to look at yet. The counts and the pages follow.

## The NASA key

The history needs no key. The latest months and VIIRS on Suomi NPP do.

1. Ask for a free key at <https://firms.modaps.eosdis.nasa.gov/api/map_key/>.
2. Make a file named `.env` in this folder with this one line: `FIRMS_API_KEY=your-key`. Git ignores the file, so the key is not published.
3. Check it. The answer never shows the key.

```powershell
cd backend
python -m fireatlas.key
```

## Where each record begins

| Satellite | Sensor | First day | Needs the key |
|---|---|---|---|
| Terra | MODIS | 1 November 2000 | No |
| Aqua | MODIS | 4 July 2002 | No |
| Suomi NPP | VIIRS | 20 January 2012 | Yes |
| NOAA-20 | VIIRS | 1 April 2018 | No |

## How the sensors are put on one scale

The common unit is a *MODIS-equivalent detection*: what Terra and Aqua together would have reported.

1. Where MODIS and a VIIRS satellite flew together, Fire Atlas works out their ratio for each 2° zone, calendar month, and day or night pass.
2. Zones with few detections lean on wider averages, so that chance does not decide their ratio.
3. A day seen by several satellites gives one best estimate. One more satellite adds certainty, not fires.
4. The Terra-only years before July 2002 are scaled up. After 2022 VIIRS leads, because the MODIS satellites are drifting from their orbits.

Every year is then left out in turn and worked out from VIIRS alone, and the result is compared with what MODIS really reported. Two simpler methods get the same test for comparison. [The method in full](docs/method.md) explains the formulas and the limits.

## Good to know

- A hot spot is one satellite observation, not one fire. A big fire gives many, and clouds hide some.
- The newest months are near-real-time data. Standard data replaces them when NASA publishes it.

## Credits

- Fire data: [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/), part of NASA's Earth Science Data and Information System. NASA does not endorse this project.
- Country outlines: [Natural Earth](https://www.naturalearthdata.com/), public domain, India's point of view.

Fire Atlas is released under the [MIT licence](LICENSE).
