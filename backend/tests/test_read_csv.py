from datetime import date

import pytest

from fireatlas.database import from_day
from fireatlas.ingest.firms_csv import confident, read_csv

HEAD = "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_t31,frp,daynight,type"


def rows(*lines):
    counter = {}
    return list(read_csv([HEAD, *lines], counter)), counter


def test_reads_modis_and_viirs_rows():
    found, counter = rows("20.5,78.25,320,1,1,2019-03-04,0512,Terra,MODIS,55,6.1,290,12.5,D,0",
                          "20.5,78.25,320,1,1,2019-03-04,830,N20,VIIRS,n,2.0,290,3.1,D,0",
                          "20.5,78.25,320,1,1,2019-03-04,2010,N,VIIRS,h,2.0,290,3.1,N,0")
    assert [row.satellite for row in found] == ["T", "N20", "NPP"]
    assert from_day(found[0].day) == date(2019, 3, 4)
    assert [row.minute for row in found] == [312, 510, 1210]
    assert counter == {"read": 3, "low_confidence": 0, "invalid": 0}


def test_drops_low_confidence_and_broken_rows():
    found, counter = rows("20.5,78.25,320,1,1,2019-03-04,0512,Aqua,MODIS,29,6.1,290,1,D,0",
                          "20.5,78.25,320,1,1,2019-03-04,0512,N20,VIIRS,l,2.0,290,1,D,0",
                          "95,78.25,320,1,1,2019-03-04,0512,Terra,MODIS,80,6.1,290,1,D,0",
                          "20,78.25,320,1,1,not-a-day,0512,Terra,MODIS,80,6.1,290,1,D,0")
    assert found == []
    assert counter == {"read": 4, "low_confidence": 2, "invalid": 2}


def test_missing_power_is_unknown_not_zero():
    found, _ = rows("20.5,78.25,320,1,1,2019-03-04,0512,Terra,MODIS,55,6.1,290,,D,0")
    assert found[0].frp is None


def test_a_number_is_no_viirs_confidence():
    assert confident("T", "30") and not confident("T", "29")
    assert not confident("N20", "80") and not confident("NPP", "l")


def test_refuses_another_kind_of_file():
    with pytest.raises(ValueError, match="Missing columns"):
        list(read_csv(["a,b", "1,2"]))
