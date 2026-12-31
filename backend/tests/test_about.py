"""Which stories are about fire in a place. Every text here is an example, except the landslide in Poonch, which the archive really gave for Odisha."""
import pytest

from fireatlas.about import deaths_in, fire_in, hectares_in, large_fire_in, may_be_large, news_names, place_of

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
    assert fits("Bushfire near Perth", "Western Australia", "Australia") == 2 and fits("Sao Paulo cane fields on fire", "São Paulo", "Brazil") == 2
    assert place_of("a place that nobody knows").named_in("Fire in A Place That Nobody Knows")


def test_places_with_the_same_name_are_kept_apart():
    assert fits("Grass fires in Wales", "Wales", "United Kingdom") == 2 and fits("Bushfires in New South Wales", "Wales", "United Kingdom") == 0
    assert fits("West Virginia forest fire", "Virginia", "United States") == 0 and fits("Forest fires in Papua New Guinea", "Guinea") == 0
    assert fits("Nigerian forest fire", "Niger") == 0
    smog = "Farm fires spread in Punjab"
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


LARGE = [
    "Uttarakhand forest fires: 1,900 hectares destroyed, army and NDRF deployed", "Massive forest fire rages in Similipal",
    "Forest fires in Uttarakhand spread to 13 districts", "Similipal forest fire: 350 fire points detected", "Over 1,200 forest fires reported in Odisha",
    "Wildfires tear through northern California", "Dixie Fire grows to 500,000 acres", "Fort McMurray wildfire forces evacuation of city",
    "Black Saturday bushfires kill 173", "Bushfires ravage East Gippsland", "Farm fires in Punjab cross 1,000",
    "Portugal forest fires kill 62", "Fire destroys wheat crop on 300 acres in Bathinda", "Peatland fires spread in Riau", "Amazon rainforest fires surge",
    "Bandipur forest fire: thousands of acres gutted", "Jungle fire engulfs hills of Nainital", "Fires rage across Siberia: 2 million hectares of forest burnt"]
LEFT_OUT = [
    "Firefighters extinguish South Lanarkshire wildfire", "Sunlight colony fire incident delhi police quizzes woman", "Hassan visits 190 acre stoddard brush fire",
    "Digvijay Singh to Karnataka MLAs: Stay in your constituency, fight drought", "Heat wave grips Odisha", "Drought worsens in Maharashtra", "Smog chokes Delhi",
    "Fire guts market in Cuttack", "Massive fire in plastic factory", "House gutted in fire", "Man arrested for starting wildfire", "News spreads like wildfire",
    "Small grass fire doused near Pune", "Forest department holds mock drill on forest fires", "Forest fire alert issued in Odisha", "Ceasefire violations",
    "Bus catches fire on highway, 20 dead", "Massive oil field fire in Assam", "Opposition slams government over forest fires", "Forest fire near temple",
    "Fire breaks out in Lodhi Road flat", "Chief minister reviews forest fire situation", "Minister blames farmers for stubble burning", "Barn destroyed in farm fire",
    "Capitol Hill fire kills two", "Bihar fire: 100 houses gutted in village", "Wildfire movie trailer out", "Prime minister visits Uttarakhand as forest fires kill 7"]


@pytest.mark.parametrize("headline", LARGE)
def test_large_fires_on_the_land_are_news(headline):
    assert large_fire_in(headline) >= 2 and may_be_large(headline)


@pytest.mark.parametrize("headline", LEFT_OUT)
def test_small_fires_politics_crime_and_weather_are_not(headline):
    assert large_fire_in(headline) == 0


def test_a_description_can_say_how_large_a_fire_is():
    assert large_fire_in("Forest fire near the lake") == 0 and large_fire_in("Forest fire near the lake", "It has burned 250 acres.") == 3
    assert large_fire_in("Massive forest fire near the lake", "It has burned 90 acres.") == 0                         # the number decides
    assert large_fire_in("Dixie Fire grows", "The wildfire has burned 500,000 acres.") == 3 and large_fire_in("New phone goes on sale", "Massive wildfires rage.") == 0
    assert (hectares_in("190 acres"), hectares_in("3 sq km"), hectares_in("1.5 million hectares"), hectares_in("thousands of acres"), hectares_in("no size")) == (
        pytest.approx(76.9, abs=.1), 300, 1_500_000, pytest.approx(809, abs=1), None)


@pytest.mark.parametrize(("headline", "text", "dead"), [
    ("Fire kills 43 in Delhi factory", "", 43), ("10 burnt alive in Bihar fire", "", 10), ("Death toll in Kerala temple fire rises to 110", "", 110), ("Fire at hospital", "At least ten people died.", 10),
    ("Hotel fire claims 17 lives", "", 17), ("Dozens killed in nightclub fire", "", 24), ("Twelve workers charred to death", "", 12), ("Fire leaves 20 injured", "", 0), ("Fire kills 30 goats", "", 0), ("Fire of 2016", "", 0)])
def test_how_many_people_died(headline, text, dead):
    assert deaths_in(f"{headline}. {text}") == dead


def test_a_fire_in_buildings_counts_when_many_people_died():
    assert large_fire_in("Fire kills 43 in Delhi factory") == 1 and large_fire_in("Hospital fire in Rajkot", "Ten people died in the fire.") == 1 and large_fire_in("Fire kills 4 in Delhi house") == 0
    assert large_fire_in("Plane crash and fire kill 60") == 0 and large_fire_in("Factory fire kills 43, owner arrested") == 0 and large_fire_in("Opposition blames mayor as fire kills 43") == 0


def test_the_fire_has_to_be_in_the_place():
    india, odisha = place_of("India"), place_of("Odisha", "India")
    assert not any(india.burns_in(text) for text in (
        "Firefighters extinguish South Lanarkshire wildfire", "Victoria bushfires under control after threatening communities in south west", "Indian firefighters help as Australia bushfires rage"))
    assert not india.burns_in("Hassan Visits Stoddard Brush Fire Of 1900 Acres", near=("Hassan",)) and india.burns_in("Forest fire near Hassan", near=("Hassan",))
    assert not india.burns_in("Bushfires in Victoria kill 9", "An Indian man is among the dead.") and not place_of("United Kingdom").burns_in("Massive bushfire near Perth")
    assert india.burns_in("Massive forest fire near Nainital", land="India") and india.burns_in("Indian forest fires spread") and not india.burns_in("Massive forest fire near Nainital")
    assert odisha.burns_in("Forest fires engulf Odisha-Jharkhand border") and not odisha.burns_in("Kerala forest fire kills 9", near=("Koraput",))
    assert place_of("Australia").burns_in("Bushfires ravage Victoria's East Gippsland", land="Australia") and not place_of("Malta").burns_in("Bushfires ravage Victoria's East Gippsland", land="Australia")


# Headlines of real papers, most of them, and a few made up for a gap in the rule.
MORE_LARGE = [
    "Forest fires sweep across Uttarakhand, Himachal and J&K; Army, IAF launch massive dousing operation",
    "Uttarakhand Forest Fires: IAF Brings In Helicopters As Dousing Operations Enters Day 2",
    "Over 140 hectares gutted in Uttarakhand forest reserve",
    "Army steps in as flames ravage U'khand's forests",
    "India: Army mobilised as massive forest fire engulfs Nainital's High Court colony",
    "Army called in as Uttarakhand forest fires spread to Nainital",
    "Odisha Records Over 73,000 Forest Fire Incidents, More Than 11,700 Ha Affected",
    "Uttarakhand, Himachal Pradesh record sharp rise in forest fires: ISFR",
    "1,038 forest fires reported this summer in Himachal, 38 FIRs registered",
    "Green cover shrinks in Odisha: Over 4,609 hectares of forest lost to wildfires in 17 months",
    "Wildfires spark mass evacuations in Canada, Greece and Canary Islands",
    "Dixie Fire explodes to largest single fire in CA history; wildfires continue to ravage Greece",
    "Wildfires rage across over 1 million acres in U.S. West and Canada",
    "Punjab sees season's highest daily spike in farm fires at 147",
    "With 587 cases, Punjab reports highest single-day spike in farm fires",
    "Punjab records 283 stubble burning cases, highest single-day spike",
    "Punjab: 122 stubble burning incidents on Sunday mark highest single-day spike this season",
    "Punjab reports season's highest farm fire cases at 1,251, total touches 9,655",
    "Punjab reports 1,251 farm fires in a day",
    "Farm fires cross 4,000 mark in Punjab after 216 fresh cases",
    "Stubble Burning Cases Cross 500 Mark in Punjab: PPCB Data",
    "21 farm fires across Punjab in one day, tally reaches 119",
    "IAF helicopters help contain forest fire in Arunachal's East Siang, drop 1.62 lakh litres of water",
    "IAF conducts 54 sorties, drops 1.62 lakh litres of water to fight Arunachal forest fire in four days",
    "IAF deploys Mi-17 V5 to douse massive forest fire in Arunachal's Pasighat",
    "IAF Drops 12,000 Litres of Water To Battle Forest Fires in Arunachal Pradesh's Lohit Valley",
    "Massive landfill continues to burn in Delhi as heatwave hits India",
    "India: Fire rages at Delhi landfill site amid heatwave",
    "Delhi: Efforts to tame Bhalswa landfill fire continue for third day",
    "New Delhi chokes as trash mountain fire spreads hazardous fumes",
    "Huge fire at Bhalswa landfill in Delhi, smoke covers city",
    "Ghazipur landfill fire: massive blaze continues for second day",
    "Climate change making wildfires worse in India, study finds",
    "Wildfire smoke worsens air quality across north India",
    "10-fold rise in intense forest fires in India from 2000 to 2019, study points to climate change",
    "Wildfires rage amid dry weather and heat waves",
    "Heatwave fuels forest fires across Odisha",
    "Massive forest fire destroys 500 hectares in Uttarakhand",
    "Forest fires rage across Uttarakhand, five dead",
    "Major Fire Breaks Out in Similipal Tiger Reserve, Wild Animals Killed",
    "Bandipur Forest Fire Rages On, Activist Says Warning Signs Ignored",
    "Wildfire ravages Similipal, Asia's second largest biosphere reserve",
    "Toxic smoke from burning garbage mountain blankets India's capital",
    "Elephants flee as forest fire spreads in Bandipur",
    "Bushfires kill or displace 3 billion animals in Australia",
    "Wildfires threaten jaguar habitat in Brazil's Pantanal",
    "Forest fires in Uttarakhand kill wildlife, burn 1,000 hectares",
    "Wildfires in 2024-25 season affected 15 million Indians: study",
    "Thick smoke over Indian capital after landfill site catches fire",
    "Forest fires and climate change: Himalayas are burning more often",
    "Wildfires pumped record carbon emissions into the air: study",
    "Smoke from Canadian wildfires blankets New York",
    "Stubble burning smoke chokes Delhi as AQI turns severe",
    "Bushfires push koalas to brink of extinction",
]
MORE_LEFT_OUT = [
    "Stubble burning goes on in Punjab",
    "Forest fires continue in Kodagu",
    "Wood fires are replacing gas stoves in Indian restaurants due to the LPG crisis. But how conducive is it?",
    "2 forest fire incidents reported in Pune hills; authorities suspect man-made fire in Bopdev",
    "Maharashtra Environment Crisis | SGNP Forest Fire, Thane Metro Tree Cutting & Tadoba Protest | Environmental blaze: Authorities' indifference",
    "Govt released Rs 4,237 crore to curb stubble burning; Punjab, Haryana record over 90% drop in farm fires: Union MoS Kirti Vardhan tells LS",
    "Govt Funds Cut Stubble Burning 90 % in Punjab , Haryana",
    "Farm fires drop 90% in Punjab",
    "India's gas crisis: massive queue as forest villagers burn wood",
    "LPG supply shock exposes fragility of India's clean cooking strategy",
    "Gas shortages push India's poor back to wood and coal",
    "India's LPG crisis deepens as Middle East conflict continues to disrupt supply",
    "Fuelling the kitchen, burning the climate",
    "LPG shortage pushes up firewood demand and prices in Hyderabad",
    "State reports 54% drop in stubble burning, Tarn Taran overtakes Sangrur",
    "Farm fires down to 50 as season nears end",
    "Punjab saw 415 farm fires from Sep 15-Oct 21, down from 1,510 during same period last year: Data",
    "66% drop in stubble burning FIRs registered in a year: RTI",
    "Punjab, Haryana saw marked decline in stubble burning cases this year: Data",
    "Fatehgarh Sahib leads districts with 77% drop in stubble burning cases",
    "In Punjab And Haryana, Tech Is Curbing Stubble Burning, But Battle Is Far From Over",
    "Farm fires in Punjab, Haryana lowest in 5 years: CAQM",
    "Amritsar records major drop in farm fires, AQI stays within safe limits",
    "Data: Farm fires in Pb, Hry down by half from '24",
    "State to get NDMA funds to tackle wildfires",
    "Himachal forest fires under control despite 232 incidents, rising heat",
    "Uttarakhand Fire: The Burning Forest",
    "Wildfires damage 4,609 hectares of forest in Odisha this year: Minister",
    "Over 30 per cent Indian districts vulnerable to extreme forest fires: Study",
    "6 dead in hospital fire in India's Tamil Nadu",
    "Hotel blaze in India's West Bengal kills 9",
    "Fire breaks out at Ghazipur landfill site",
    "Small fire at Bhalswa landfill doused",
    "BJP, AAP trade charges over Ghazipur landfill fire",
    "Heatwave grips north India",
    "Air quality in Delhi very poor",
    "Climate change to cut India's rice yield",
    "Compensation for farmers who lost crop in fire",
    "Farmers fined for stubble burning",
    "Stubble burning not behind Delhi smog, says study",
    "Bonfires light up Lohri in Punjab",
    "Smoke from crackers worsens Delhi air",
    "Stubble burning's share in Delhi pollution falls to 5%",
    "Forest guard recruitment: massive queue in Odisha",
    "No major forest fire in Uttarakhand this year",
    "Petrol prices massive rise burns hole in pocket of forest department",
    "Landfill to be cleared by 2027",
    "Sparks fly as massive crowd gathers for forest festival",
    "Forest fire doused, no harm to wildlife",
    "2 forest fire incidents reported in Pune hills; no loss to wildlife",
    "Forest guard killed while dousing fire at Bandipur National Park",
    "Bandipur Forest Fire: Tribals may have started it, but officials call for co-operation",
    "Forest fires cry for attention",
    "Most forest fires this year were in and around national parks, sanctuaries",
    "Elephant dies in Odisha forest",
    "Fire in house kills 2, livestock lost",
    "Forest fire kills woman in Almora",
    "Minor fire in Similipal wildlife sanctuary",
    "Climate change threatens tigers in Sundarbans",
]


@pytest.mark.parametrize("headline", MORE_LARGE)
def test_large_fires_landfills_smoke_and_harmed_wildlife_are_news(headline):
    assert large_fire_in(headline) >= 2 and may_be_large(headline)


@pytest.mark.parametrize("headline", MORE_LEFT_OUT)
def test_gas_cooking_money_and_fires_that_fell_are_not(headline):
    assert large_fire_in(headline) == 0


def test_large_fires_that_harm_nature_come_first():
    first = ["Massive wildfire destroys habitat of elephants", "Massive wildfire near the lake", "Climate change making wildfires worse, study finds", "Fire kills 43 in Delhi factory"]
    assert [large_fire_in(headline) for headline in first] == [4, 3, 2, 1]
