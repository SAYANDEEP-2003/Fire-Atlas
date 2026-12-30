"""Which stories are about fire in a place. Every text here is an example, except the landslide in Poonch, which the archive really gave for Odisha."""
import pytest

from fireatlas.about import fire_in, news_names, place_of

POONCH = ("Hundreds of vehicles stranded due to massive landslide in Poonch district ; BRO restores NH - 144 after 5 - hour halt. More than 200 small and heavy vehicles were stranded "
          "for several hours due to the road blockage in Poonch district on Saturday after intense weather conditions caused a landslide near Lasana, obstructing the vital NH-144.")


def fits(text, name, within=None, **more):
    return fire_in(text) if place_of(name, within).named_in(text, **more) else 0


def test_the_landslide_is_neither_about_fire_nor_about_odisha():
    assert fire_in(POONCH) == 0 and not place_of("Odisha", "India").named_in(POONCH)
    assert fits(POONCH, "Odisha", "India") == 0 and fits(POONCH, "Jammu and Kashmir", "India", near=("Poonch",)) == 0 and fits(POONCH, "India") == 0


@pytest.mark.parametrize(("text", "kind"), [
    ("Forest fire spreads in the hills", 2), ("Wildfires rage", 2), ("Farmers go on with stubble burning", 2), ("Burning of paddy straw banned", 2), ("Bushfire threatens town", 2),
    ("Forest near the lake gutted", 2), ("Fire guts market", 1), ("Shops ablaze after short circuit", 1), ("Firefighters save a family", 1), ("House in flames", 1),
    ("Ceasefire holds along the border", 0), ("Troops open fire on crowd", 0), ("Coach fired after defeat", 0), ("Club to fire manager", 0), ("Minister comes under fire", 0),
    ("Police exchange of fire with rebels", 0), ("North fires missiles", 0), ("Heavy gunfire heard", 0), ("Free Fire tournament", 0), ("Campfire songs", 0), ("Rain and floods", 0)])
def test_words_that_mean_a_fire(text, kind):
    assert fire_in(text) == kind


def test_a_place_and_the_places_inside_it():
    for text in ("Forest fire in Odisha's Similipal", "Forest fires in Orissa", "ODISHA FOREST FIRES RISE", "Forest fire near Sambalpur", "Mayurbhanj forest fire", "Odisha-Jharkhand border forest fire"):
        assert fits(text, "Odisha", "India") == 2, text
    assert fits("Forest fire in Similipal", "Odisha", "India") == 0
    assert fits("Forest fire in Similipal", "Odisha", "India", near=("Similipal",)) == 2         # the daily file says that it is in Odisha
    for text in ("Forest fires in India", "Indian forest fires", "Forest fire in Odisha", "Kashmir forest fire", "Forest fire near Nainital"):
        assert fits(text, "India") == 2, text
    assert fits("U.S. wildfires", "United States") == 2 and fits("give us wildfires", "United States") == 0
    assert fits("Bushfire near Perth", "Western Australia", "Australia") == 2 and fits("Sao Paulo cane fields on fire", "São Paulo", "Brazil") == 1
    assert place_of("a place that nobody knows").named_in("Fire in A Place That Nobody Knows")


def test_places_with_the_same_name_are_kept_apart():
    assert fits("Grass fires in Wales", "Wales", "United Kingdom") == 2 and fits("Bushfires in New South Wales", "Wales", "United Kingdom") == 0
    assert fits("West Virginia forest fire", "Virginia", "United States") == 0 and fits("Forest fires in Papua New Guinea", "Guinea") == 0
    assert fits("Nigerian forest fire", "Niger") == 0
    smog = "Stubble burning goes on in Punjab"
    assert fits(smog, "Punjab", "India") == 2 and fits(f"{smog}, smog in Lahore", "Punjab", "India") == 0 and fits(f"{smog}, smog in Lahore", "Punjab", "Pakistan") == 2
    assert fits(smog, "Punjab", "India", land="Pakistan") == 0 and fits(f"{smog} and India's Haryana", "Punjab", "India", land="Pakistan") == 2
    assert fits("Wildfire near Atlanta, Georgia", "Georgia", "United States") == 2 and fits("Wildfire near Atlanta, Georgia", "Georgia") == 0
    assert fits("Forest fire in Georgia's Borjomi", "Georgia") == 2
    assert fits("Northern lights over a wildfire", "Northern", "Ghana") == 0 and fits("Bush fire in the Northern Region of Ghana", "Northern", "Ghana") == 2


def test_the_places_of_the_daily_file():
    odisha, india = place_of("Odisha", "India"), place_of("India")
    assert odisha.near(("Similipal, Orissa, India", "Delhi, Delhi, India")) == ("Similipal",) and odisha.near(("Orissa, India",)) == ()
    assert odisha.near(("Poonch, Jammu And Kashmir, India", "India")) is None
    assert india.near(("India",)) == () and india.near(("Similipal, Orissa, India",)) == ("Similipal", "Orissa") and india.near(("Lahore, Punjab, Pakistan",)) is None
    assert place_of("California", "United States").near(("Paradise, California, United States",)) == ("Paradise",)


def test_the_names_that_papers_use():
    assert news_names("São Paulo") == ["São Paulo", "Sao Paulo"] and news_names("Dem. Rep. Korea") == ["North Korea"] and news_names("Москва") == ["Москва"]
    assert news_names("Côte d'Ivoire") == ["Ivory Coast", "Cote d'Ivoire"] and news_names('Punjab" sourcelang:other (a OR b)') == ["Punjab  sourcelang other  a OR b", "Punjab sourcelang other a OR b"]
