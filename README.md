# Fire Atlas

Fire Atlas is about one question: how do you compare 26 years of NASA fire hot spots when the sensor changed halfway?

MODIS has reported fires from space since November 2000, and VIIRS since January 2012. VIIRS sees smaller fires, so it reports several times as many hot spots for the same burning. Put the two records together and fire seems to explode in 2012, when only the sensor changed.

It is made for the [NASA Space Apps Challenge 2026](https://www.spaceappschallenge.org/) topic "Harmonization of MODIS and VIIRS Hot Spots".

## Where the project stands

This is a fresh build that needs Python alone, with no Docker and no database server. The data part is in place:

- reads FIRMS hot spot files from MODIS and VIIRS, and leaves out low confidence;
- downloads NASA's yearly country files from November 2000 on, without a key;
- downloads the latest months, and VIIRS on Suomi NPP from 2012, with a free NASA key;
- keeps everything in one SQLite file and counts each day once, also when it is imported again;
- picks a study area by country, rectangle or drawn shape.

There is nothing to look at yet. Putting the sensors on one scale is the next step, and the pages follow.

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

## Good to know

- A hot spot is one satellite observation, not one fire. A big fire gives many, and clouds hide some.
- The newest months are near-real-time data. Standard data replaces them when NASA publishes it.

## Credits

- Fire data: [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/), part of NASA's Earth Science Data and Information System. NASA does not endorse this project.
- Country outlines: [Natural Earth](https://www.naturalearthdata.com/), public domain, India's point of view.

Fire Atlas is released under the [MIT licence](LICENSE).
