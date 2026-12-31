"""Fires that space agencies list, with entries as the two lists really gave them on 31 December 2026."""
from datetime import date

import pytest

from fireatlas import agencies, asking
from fireatlas.about import place_of


def event(number, title, begun, spot, closed=None, size=None, unit="hectares", links=()):
    return {"id": f"EONET_{number}", "title": title, "closed": closed and f"{closed}T00:00:00Z", "sources": [{"id": "X", "url": link} for link in links],
            "geometry": [{"magnitudeValue": size, "magnitudeUnit": size and unit, "date": f"{begun}T19:00:00Z", "type": "Point" if isinstance(spot[0], float) else "Polygon", "coordinates": spot}]}


GDACS = "https://www.gdacs.org/report.aspx?eventtype=WF&eventid="
EVENTS = [event(26597, "Wildfire in India 1033959", "2026-11-12", [78.890458467196, 25.724655276045], "2026-11-19", 14188, links=[f"{GDACS}1033959"]),
          event(26562, "Wildfire in India 1033944", "2026-11-12", [78.898870254906, 25.728171531348], "2026-11-18", 5669, links=[f"{GDACS}1033944"]),
          event(25857, "Wildfire in Pakistan 1033275", "2026-11-12", [70.645781886444, 30.274143319301], "2026-11-27", 5179, links=[f"{GDACS}1033275"]),
          event(25829, "Prescribed Fire Walker Hill 3 Piles RX, Coconino, Arizona", "2026-11-12", [-111.835978, 35.259781], None, 784, "acres"),
          event(387, "Fort McMurray Fire, Alberta, Canada", "2016-05-02", [[[-111.68, 56.54], [-111.08, 56.54], [-111.08, 56.91], [-111.68, 56.91], [-111.68, 56.54]]], "2016-06-10",
                links=["http://earthobservatory.nasa.gov/NaturalHazards/event.php?id=87986"]),
          event(4532, "Wildfires - Victoria, Australia", "2019-12-20", [147.36368, -37.53495], "2020-01-25", links=["http://emops.pdc.org/emops/?hazard_id=99659"])]
MAPPED = [{"code": "EMSR660", "name": "Forest fire in Ulricehamn region, Sweden", "category": "Wildfire", "countries": ["Sweden"], "centroid": "POINT (13.273636 57.828461)", "eventTime": "2023-05-10T16:30:00"},
          {"code": "EMSR657", "name": "Flood in Daugava River valley, Latvia", "category": "Flood", "countries": ["Latvia"], "centroid": "POINT (26.361694 56.011946)", "eventTime": "2023-05-10T00:00:00"}]


@pytest.fixture
def lists(monkeypatch):
    asked = []

    def ask(address, values, seconds=0):
        asked.append((address, values))
        if not asked.answers:
            raise asking.NoAnswer("down")
        if address == agencies.COPERNICUS:
            return {"results": MAPPED}
        return {"events": [one for one in EVENTS if str(values["start"]) <= one["geometry"][0]["date"][:10] <= str(values["end"])]}

    class Asked(list):
        answers = True
    asked = Asked()
    monkeypatch.setattr(agencies, "ask", ask)
    monkeypatch.setattr(agencies, "_lists", asking.Remembered(50, 1))
    return asked


def find(name, within, *day):
    return agencies.reports(place_of(name, within), within, date(*day))


def test_a_fire_counts_where_its_spot_is(lists):
    found, missing = find("India", None, 2026, 11, 13)
    assert missing is None and [(one.title, one.hectares, one.url) for one in found] == [("Wildfire in India", 14188, f"{GDACS}1033959"), ("Wildfire in India", 5669, f"{GDACS}1033944")]
    assert found[0].source == "NASA EONET, with GDACS" and found[0].summary == "About 14,188 hectares burned. The fire is in the list from 12 Nov 2026 to 19 Nov 2026."
    west, north, east, south = map(float, lists[0][1]["bbox"].split(","))
    assert 60 < west < 70 and 34 < north < 38 and 96 < east < 98 and 6 < south < 9 and lists[0][1]["status"] == "all"
    assert find("Odisha", "India", 2026, 11, 13) == ([], None) and len(find("Madhya Pradesh", "India", 2026, 11, 13)[0]) + len(find("Uttar Pradesh", "India", 2026, 11, 13)[0]) == 2
    assert find("Arizona", "United States", 2026, 11, 13) == ([], None)                               # a planned burn
    assert find("a place that nobody knows", None, 2026, 11, 13) == ([], None)


def test_known_large_fires_of_other_years(lists):
    fire = find("Alberta", "Canada", 2016, 5, 10)[0][0]                                                # it began on 2 May and was still open
    assert fire.title == "Fort McMurray Fire, Alberta, Canada" and fire.url.startswith("https://earthobservatory.nasa.gov/") and fire.source == "NASA EONET and Earth Observatory"
    assert find("Alberta", "Canada", 2016, 4, 20)[0] == [] and find("India", None, 2016, 4, 21) == ([], None)
    fire = find("Australia", None, 2020, 1, 4)[0][0]
    assert (fire.title, fire.url) == ("Wildfires in Victoria, Australia", "https://eonet.gsfc.nasa.gov/api/v3/events/EONET_4532")       # another address is not passed on
    fire = find("Sweden", None, 2023, 5, 11)[0][0]
    assert (fire.title, fire.url) == ("Forest fire in Ulricehamn region, Sweden", "https://mapping.emergency.copernicus.eu/activations/EMSR660") and find("Latvia", None, 2023, 5, 11)[0] == []


def test_a_silent_list_is_not_taken_for_no_fire(lists):
    lists.answers = False
    assert find("India", None, 2026, 11, 13) == ([], "down") and find("India", None, 1999, 1, 1) == ([], None)


def test_a_broken_entry_is_left_out(lists, monkeypatch):
    broken = [{"title": None}, {}, 5, {**EVENTS[0], "id": "../x"}, {**EVENTS[0], "geometry": []}, {**EVENTS[0], "sources": [{"url": "javascript:alert(1)"}, 7, {"url": "https://www.gdacs.org.example/"}]}]
    monkeypatch.setattr(agencies, "ask", lambda *_: {"events": broken, "results": [{}, 3, {**MAPPED[0], "code": "EMSR1/../x", "eventTime": "2026-11-12T00:00:00"}]})
    assert [one.url for one in find("India", None, 2026, 11, 13)[0]] == ["https://eonet.gsfc.nasa.gov/api/v3/events/EONET_26597"]
    monkeypatch.setattr(agencies, "ask", lambda *_: {"events": "no"})
    monkeypatch.setattr(agencies, "_lists", asking.Remembered(50, 1))
    assert find("India", None, 2026, 11, 13)[1] == "unclear"
