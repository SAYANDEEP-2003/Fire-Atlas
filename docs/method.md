# How Fire Atlas puts MODIS and VIIRS on one scale

## The problem

MODIS has 1 km pixels and VIIRS 375 m pixels. For the same burning, VIIRS reports several times as many detections. The number is not fixed: it depends on how large the fires are, so it changes with the place, the season and the time of day. Adding the two sensors, or switching from one to the other, creates a jump that looks like more fire.

## The unit

All results are in **MODIS-equivalent detections**: the number that Terra and Aqua together would have reported. MODIS is the reference because its record is the longest.

## Step 1: a factor for each VIIRS satellite

Suomi NPP and NOAA-20 are treated separately. On days that both MODIS and the satellite saw, up to the end of 2022,

```
k = MODIS detections / VIIRS detections
```

is worked out per 2° × 2° zone, calendar month, and day or night pass. The sums are divided, not the daily ratios averaged, so that a day with three detections does not weigh as much as a day with three thousand.

A zone and month with few detections would give a ratio made of chance. Each ratio is therefore blended with an expected one, as if 50 extra VIIRS detections had been seen at the expected ratio:

```
k = (MODIS + 50 × expected) / (VIIRS + 50)
expected = (zone average × month average) / overall average
```

The averages are blended in the same way with the level above them.

## Step 2: one estimate per day

A day seen by several sources has several measurements of the same thing. If detections are counted as Poisson events, the most likely number is

```
harmonised = sum(n) / sum(1 / k)        with k = 1 for MODIS
```

With VIIRS alone this is `n × k`. With MODIS alone it is the MODIS count. A second satellite makes the estimate steadier and does not raise it.

## Step 3: both ends of the record

- **Before 4 July 2002** only Terra was in the record. Those days are scaled up with factors made the same way, from how Terra compared with Terra and Aqua together in 2003 to 2007.
- **After 2022** Terra and Aqua no longer hold their orbits, so they pass at changing times of day. On days that VIIRS saw, MODIS is no longer used. If the store has no shared days before 2023, later ones are used and the app says so.

VIIRS on NOAA-21 (from 2023) is not used. It overlaps with stable MODIS years on no day.

## The test

Each year is left out in turn. The factors are made from the other years and turn the left-out year's VIIRS detections into MODIS-equivalent ones, without looking at that year's MODIS. The result is compared with what MODIS reported. Two simpler methods get the same test: one ratio for every place and month, and no conversion.

The same test runs for squares of 2°, 1°, 0.5° and 0.25°, because a country's total hides errors that a small area shows. A second test makes the factors from the first years only and tries them on the later years, which is what happens when the record goes on after MODIS has ended. Beside both stands the ratio of the pixel areas (1 km against 375 m), which needs no data at all.

Part of every error is luck: small counts scatter, so even a perfect scale could not say exactly how many detections MODIS reports in a small square. The app shows this floor as **chance alone**. It is the mean distance between a Poisson count and its expected value. Fires come in clusters, so the real floor is higher.

The app reports, per month and per zone and month:

| Measure | Meaning |
|---|---|
| Typical error | The sum of all misses divided by the total. Lower is better. |
| Bias | Whether the estimates are too high or too low overall. 0% is best. |
| KGE | Kling-Gupta efficiency (2012 form), which joins correlation, bias and spread. 1 is best. |

Read them on the **One scale** page or with `python -m fireatlas.cli accuracy`. They belong to the country and years that you imported. To measure them for a country from NASA's own files, without a key, and save them as a page:

```powershell
python -m fireatlas.cli accuracy India --write ..\docs\accuracy.md
```

## What "usual" means

A month is compared with the same month in all other years, by the median and the middle half (25th to 75th percentile). Only complete months count. When the month is still running, its first days are compared with the same first days of the other years. With fewer than five other years the app says that it needs more history.

A difference is called clear when it is more than twice the typical error of the scale for an area of that size. This is a rule of thumb and not a statistical test. A small area needs a larger difference than a country.

In the day-by-day calendar, the 15 days around a day are placed among the same 15 days of all other years, from 0 (all others had more) to 100 (all others had less).

When MODIS reports at least twice what the common scale says for a month after 2022, the app says so beside the comparison. See [the hour of burning](#the-hour-of-burning).

## The hour of burning

Since 2023 the common scale follows VIIRS, which passes in the early afternoon and at night. That is a good time to see most fires, but not all. In Punjab, farmers have come to burn after 4 PM in recent years, when VIIRS has passed and the late MODIS satellites still look ([Jethva 2026](https://www.mdpi.com/2072-4292/18/10/1506), [NASA](https://science.nasa.gov/earth/earth-observatory/aqua-satellite-eyes-punjab-fires/)). There the common scale is too low, and its fall is no proof that less burned. Fire Atlas does not correct for this, because no satellite in this record sees that hour steadily in all years. It marks the months and places where the two disagree by a factor of two or more.

## Fire seasons

The usual year is the average share of a year's fire on each date, smoothed over three weeks. Shares are used so that one extreme year does not decide it. A season is a run of dates on which more burns than the year's average pace, 1/365 a day. Runs two weeks or less apart are joined, and runs with less than a tenth of the year's fire are left out. A place can have several seasons, or none.

Within those dates, widened by a month on both sides, a year's season starts when 10% of that fire has happened and ends when 90% has. The peak is the middle of the busiest seven days. Years with an unknown day or fewer than 20 detections in that time are left out.

## Silent satellites

NASA's files say what a satellite detected, not whether it was working. A satellite that paused for a week looks like a week without fire, and would pull down the merged count. Fire Atlas works out from the other satellites how many detections it should have had. When it should have had at least 15 and had none, twice in a row, the days from the first to the last of them are treated as not seen by it. MODIS is left out for such days only when VIIRS can stand in. Partly working days are not found this way.

Suomi NPP [ended on 2 November 2026](https://www.earthdata.nasa.gov/news/blog/transitioning-from-suomi-npp-viirs-omps-what-firms-users-need-know). That day is not whole, so the record uses it up to 1 November, and NOAA-20 leads from then on.

Terra [stopped on 1 December 2026](https://mcst.gsfc.nasa.gov/news/terra-modis-end-science), in the middle of the day. From then on MODIS means Aqua alone, so the counts of MODIS as reported are lower. Terra's end is not taken for silence. The common scale does not change there, because it has followed VIIRS since 2023.

## Places that burn all year

Factories, gas flares and volcanoes are hot in every season. FIRMS labels them only in its standard files, and [the MODIS label changed in 2018](https://github.com/onerrbaris/burncal), as the BurnCal project found. Fire Atlas does not filter on that label, so the change makes no step here. It marks a map cell as burning all year when at least ten of the twelve months had a detection in most of the last five complete years. This is a hint. Nothing is removed from the counts.

## Limits

- The satellites look a few times a day. Where the hour of burning has moved, the count moves too, although the same amount burns.
- A detection is a satellite observation, not a separate fire, and it does not measure the burned area.
- Clouds and thick smoke hide fires from both sensors. Days without a satellite pass are not corrected.
- Fires too small for MODIS and seen only by VIIRS are part of the ratio, not a separate class. Where small fires became more or less common over the years, the scale carries that change into the MODIS-equivalent count.
- Steady heat sources such as gas flares and steel works are marked on the map and are not removed. VIIRS detections with low confidence and MODIS detections under 30% confidence are left out.
- Fire radiative power is shown as reported and is not harmonised.
- The error of the scale grows as areas shrink. In single map cells most of it is chance.
- Near-real-time detections are less exact than standard ones until NASA replaces them.

## Sources

- Giglio, L., Schroeder, W., Justice, C. O. (2016). The collection 6 MODIS active fire detection algorithm and fire products. *Remote Sensing of Environment*, 178, 31–41.
- Schroeder, W., Oliva, P., Giglio, L., Csiszar, I. A. (2014). The New VIIRS 375 m active fire detection data product: Algorithm description and initial assessment. *Remote Sensing of Environment*, 143, 85–96.
- Chaturbedi, S., Singh, S., Ghimire, B. D. Calember MEH: a MODIS-equivalent global active-fire record from VIIRS, 2000–2026. *Earth System Science Data Discussions*, preprint, under review, [doi:10.5194/essd-2026-1011](https://doi.org/10.5194/essd-2026-1011), CC BY 4.0. Fire Atlas took two ideas from it: scaling the Terra-only years, and not relying on MODIS after 2022. No code or data was taken.
- Kling, H., Fuchs, M., Paulin, M. (2012). Runoff conditions in the upper Danube basin under an ensemble of climate change scenarios. *Journal of Hydrology*, 424–425, 264–277.

Ideas from other teams of the same challenge, built here from scratch: the error per size of area is also shown by [BurnCal](https://github.com/onerrbaris/burncal), and factors that are frozen before the test years by [BARA](https://github.com/harithnabilf/bara).
