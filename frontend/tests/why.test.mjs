import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { gapsOf, storedDays, whyNoCount, whyNoMonth, whyNoPair, whyNoScale, whyNoYear } from '../src/why.ts';

const record = (source, satellite, first, last = null) => ({ source, satellite, sensor: source === 'MODIS' ? 'MODIS' : 'VIIRS', first, last });
const TERRA = record('MODIS', 'Terra', '2000-11-01'), AQUA = record('MODIS', 'Aqua', '2002-07-04'), SNPP = record('SNPP', 'Suomi NPP', '2012-01-20', '2026-11-01'), NOAA = record('NOAA20', 'NOAA-20', '2018-04-01');
const days = (first, last, n = 100) => ({ first, last, days: n, near_real_time_days: 0 });
const known = (of, stored, more = {}) => ({ satellite: of.satellite, place: 'India', record: of, stored, ...more });

test('each satellite says why it has no figure', () => {
  for (const of of [TERRA, AQUA, SNPP, NOAA]) {
    assert.equal(whyNoCount(known(of)), 'No data available.');
    assert.match(whyNoCount(known(of, days('2019-01-01', '2020-12-31'))), new RegExp(`^${of.satellite} saw no fire in India on the loaded days, 1 Jan 2019 to 31 Dec 2020`));
    assert.match(whyNoCount(known(of, undefined, { loading: true })), /^Loading$/);
    assert.equal(whyNoCount(known(of, days('2019-01-01', '2020-12-31'), { failed: true })), 'No data available.');
  }
  assert.equal(whyNoCount(known(AQUA, days('2000-11-01', '2001-12-31'))), 'Aqua was not measuring yet: its record begins on 4 Jul 2002, and the loaded days end on 31 Dec 2001.');
  assert.equal(whyNoCount(known(SNPP, days('2026-11-05', '2026-12-29'))), 'Suomi NPP had stopped: its record ends on 1 Nov 2026, and the loaded days begin on 5 Nov 2026.');
  assert.match(whyNoCount(known(AQUA, days('2000-11-01', '2026-12-29'))), /4 Jul 2002 to 29 Dec 2026/);
});

test('a comparison names the satellite that is missing', () => {
  const both = days('2000-11-01', '2026-12-29'), early = days('2000-11-01', '2001-12-31');
  assert.match(whyNoPair(known(TERRA, early), known(AQUA, early), { terra: true, aqua: false }), /^Aqua was not measuring yet/);
  assert.match(whyNoPair(known(TERRA, both), known(AQUA, both), { terra: false, aqua: true }), /^Terra saw no fire/);
  assert.match(whyNoPair(known(TERRA, both), known(AQUA, both), { terra: true, aqua: true }), /did both Terra and Aqua see fire/);
  assert.match(whyNoPair(known(TERRA), known(AQUA), { terra: false, aqua: false }), /^No data available\.$/);
});

test('the scale says what is still missing for it', () => {
  const none = { overlap_days: 0, calibrated: false, calibration_years: [], viirs_per_modis: null, validation: null }, some = days('2018-04-01', '2026-12-29');
  assert.equal(whyNoScale('Suomi NPP', none, undefined, some), 'No data available.');
  assert.match(whyNoScale('NOAA-20', none, some, some), /No day is loaded yet that both NOAA-20 and MODIS saw/);
  assert.match(whyNoScale('NOAA-20', { ...none, overlap_days: 200, viirs_per_modis: 4 }, some, some), /^Only 200 loaded days were seen by both .* at least 330/);
  assert.match(whyNoScale('NOAA-20', { ...none, overlap_days: 365, viirs_per_modis: 4, calibration_years: [2019] }, some, some), /Only 2019 is loaded/);
  assert.match(whyNoScale('NOAA-20', { ...none, overlap_days: 900 }, some, some), /not compared yet/);
  assert.match(readFileSync(new URL('../../backend/fireatlas/harmonization/model.py', import.meta.url), 'utf8'), /MIN_OVERLAP_DAYS = 330\b/);
});

test('months and years without a figure have their reason', () => {
  const why = month => whyNoMonth(month, '2012-01-20', null, days('2016-01-01', '2026-12-29'));
  assert.deepEqual([why('2011-12-01'), why('2015-05-01'), why('2027-01-01'), why('2017-03-01')], ['not measuring yet', 'not loaded yet', 'not loaded yet', 'no data that month']);
  assert.equal(whyNoMonth('2026-12-01', '2012-01-20', '2026-11-01', undefined), 'has stopped');
  assert.deepEqual(gapsOf(['2011-11-01', '2011-12-01', '2012-02-01', '2016-02-01'].map((month, i) => ({ month, missing: i < 3 })), why), ['Nov 2011 to Dec 2011: not measuring yet', 'Feb 2012: not loaded yet']);
  assert.match(whyNoYear(known(NOAA, days('2026-03-01', '2026-12-29')), 300), /^NOAA-20 has no full year .* 1 Mar 2026 to 29 Dec 2026\.$/);
  assert.equal(whyNoYear(known(NOAA), 0), 'No data available.');
  assert.doesNotMatch(readFileSync(new URL('../src/why.ts', import.meta.url), 'utf8'), /server/i);
});

test('the stored days of the world reach over all countries', () => {
  const status = { regions: [{ code: 'IND', sensors: { MODIS: days('2010-01-01', '2020-01-01') } }, { code: 'PER', sensors: { MODIS: days('2005-01-01', '2015-01-01', 200) } }] };
  assert.deepEqual([storedDays(status, 'MODIS', null).first, storedDays(status, 'MODIS', null).last, storedDays(status, 'MODIS', 'IND').first, storedDays(status, 'SNPP', 'IND')], ['2005-01-01', '2020-01-01', '2010-01-01', undefined]);
});
