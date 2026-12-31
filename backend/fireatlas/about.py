"""Whether a news story is about a large fire, in the place that somebody asked for.

A news archive finds words anywhere in a page: in a menu, in a list of other stories, in an
advertisement. So a search for fires in Odisha also brings a landslide in Kashmir. Here a story
is judged by what its publisher says of it, the headline and the short description, and by nothing
else. These pass:

- A large fire on the land: a forest, bush, grass, crop or peat fire, or a burning landfill. When the story gives the burned
  area, that decides: at least 100 hectares, which is one square kilometre, the size of one MODIS pixel. When it gives none,
  the story has to count many fires, or say that the fire was massive, spread, drove people out, killed, or needed the army.
- A fire in buildings in which at least ten people died, by the number in the story.
- What such fires on the land do to the climate, the air or wildlife, and what the climate does to them: "Wildfire smoke
  worsens air quality". Large fires of this kind come first on the page.

What does not pass: smaller fires, fires that became fewer, heat, drought or smoke without a fire, a lack of gas and cooking
with wood, money and schemes, politics, crime, war, film and sport. The fire also has to be in the place: its name, or that of
a place inside it, has to stand closer to the fire than the name of any other place.

The names inside each state come from GeoNames and, for the districts of India, from DataMeet.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from fireatlas.once import once

FILE = Path(__file__).parent / "reference" / "names.json"
# What the news calls some places, where the map has a short, an official or a new name for them.
NEWS_NAMES = {"Dem. Rep. Korea": ["North Korea"], "Republic of Korea": ["South Korea"], "Democratic Republic of the Congo": ["Democratic Republic of Congo", "DR Congo"],
              "Republic of the Congo": ["Republic of Congo", "Congo-Brazzaville"], "Central African Rep.": ["Central African Republic"], "S. Sudan": ["South Sudan"],
              "Bosnia and Herz.": ["Bosnia"], "Dominican Rep.": ["Dominican Republic"], "Eq. Guinea": ["Equatorial Guinea"], "Côte d'Ivoire": ["Ivory Coast", "Cote d'Ivoire"],
              "Cabo Verde": ["Cape Verde"], "Czechia": ["Czech Republic", "Czechia"], "eSwatini": ["Eswatini", "Swaziland"], "Timor-Leste": ["East Timor", "Timor-Leste"],
              "Turkey": ["Turkey", "Turkiye"], "Solomon Is.": ["Solomon Islands"], "Antigua and Barb.": ["Antigua"], "Fr. Polynesia": ["French Polynesia"],
              "Odisha": ["Odisha", "Orissa"], "Uttarakhand": ["Uttarakhand", "Uttaranchal"], "Puducherry": ["Puducherry", "Pondicherry"],
              "Jammu and Kashmir": ["Kashmir", "Jammu"], "K.P.": ["Khyber Pakhtunkhwa"], "Sind": ["Sindh"], "Baluchistan": ["Balochistan"]}
SHORT = {"United States": r"U\.?S\.?A?", "United Kingdom": r"U\.?K\.?", "United Arab Emirates": r"U\.?A\.?E\.?"}
# "Indian forest fires" are fires in India. Not every name can take an ending: a Nigerian is not from Niger.
PEOPLE = {"France": "French", "Spain": "Spanish", "Greece": "Greek", "Portugal": "Portuguese", "Italy": "Italian", "Canada": "Canadian", "Brazil": "Brazilian", "Turkey": "Turkish",
          "Argentina": "Argentine", "Chile": "Chilean", "Peru": "Peruvian", "Sweden": "Swedish", "Thailand": "Thai", "China": "Chinese", "Germany": "German", "Mexico": "Mexican",
          "Philippines": "Philippine", "Ukraine": "Ukrainian", "Norway": "Norwegian", "Croatia": "Croatian", "Bangladesh": "Bangladeshi", "Pakistan": "Pakistani",
          "Israel": "Israeli", "Iran": "Iranian", "Lebanon": "Lebanese", "Vietnam": "Vietnamese", "Japan": "Japanese", "Nepal": "Nepal(?:i|ese)", "Laos": "Lao(?:tian)?"}
ENDING_N = {"India", "Australia", "Russia", "Indonesia", "Malaysia", "Bolivia", "Colombia", "Venezuela", "Algeria", "Tunisia", "Morocco", "Albania", "Bulgaria", "Romania", "Serbia",
            "Austria", "Mongolia", "Nigeria", "Zambia", "Tanzania", "Kenya", "Ethiopia", "Cuba", "Syria", "Armenia", "Costa Rica", "Sri Lanka", "Cambodia", "South Africa", "Angola", "Uganda"}
# Names of states that say nothing without their country, such as the Northern Region of Ghana.
GENERAL = set("""north south east west central northern southern eastern western centre center capital coast coastal upper lower
region province district island islands lake lakes river valley mountain mountains bay city metro national federal midlands littoral
northeast northwest southeast southwest northeastern northwestern southeastern southwestern north-east north-west south-east south-west""".split())
# What burns. Some words mean a fire on the land only for several fires: a farm fire is a barn, and farm fires are burning fields.
_LAND = r"(?:wild|forest|bush|brush|grass(?:land)?|vegetation|crop|stubble|peat(?:land)?|jungle|woodland|scrub|moor(?:land)?|heath(?:land)?|straw|residue|agricultural|pasture|savannah?|gorse|rainforest|mangrove)"
_LANDS = r"(?:farm|field|(?<!oil )(?<!gas )(?<!coal )land|hill|mountain|orchard|rural)"
_MANY = rf"{_LAND}[\s-]?(?:fires|blazes|infernos)|{_LANDS}[\s-]?(?:fires|blazes)"
WILD = re.compile(rf"(?<!like )(?<!like a )\b(?:{_LAND}[\s-]?(?:fires?|blazes?|infernos?)(?!\s(?:lines?|guards?|watchers?)\b)|{_LANDS}[\s-]?(?:fires|blazes)|{_LANDS}[\s-]fire\s(?:cases|incidents|count|tally|season)|(?:stubble|crop|residue|straw|paddy|farm|field|sugarcane|agricultural)(?:\s\w+)?[\s-]burning"
                  r"|burning\s(?:of\s)?(?:\w+\s)?(?:stubble|straw|crops?|paddy|residues?|forests?)|slash[\s-]and[\s-]burn|fire\s(?:points|hot\s?spots)"
                  r"|(?:forests?|jungles?|crops?|(?:wheat|paddy|maize|corn|sugarcane|cane)(?:\sfields?|\scrops?)?|grasslands?|bushland|peatlands?|woodlands?)\s(?!(?:\w+\s)?(?:villag|dwell|people|offic|guard|depart|work|famil|farm|trib|communit|resident))(?:\w+\s){0,3}(?:on fire|ablaze|gutted|burn(?:s|t|ed|ing)?|in flames)"
                  r"|(?:fires?|blazes?|flames)\s(?:[\w'-]+\s){0,4}(?:forests?|jungles?|crops?|wheat|paddy|cane|grasslands?|bushland|peatlands?|woodlands?|national park|tiger reserve|wildlife sanctuary))\b", re.I)
LANDFILL = re.compile(r"\b(?:landfills?|(?:garbage|waste|trash|rubbish|municipal)\s(?:\w+\s)?(?:dumps?|mountains?|hills?|heaps?|plants?|sites?|yards?)|dump(?:ing)?[\s-]?(?:yards?|grounds?|sites?)|dumpsites?)\b", re.I)
SEVERAL = re.compile(rf"\b(?:{_MANY}|(?:stubble|crop|residue|straw|paddy|farm|field)(?:\s\w+)?[\s-]burning|fire\s(?:points|hot\s?spots))\b", re.I)
_IDIOMS = re.compile(r"""\b(?:cease[\s-]?fires?|gun[\s-]?fire|cross[\s-]?fire|hell[\s-]?fire|camp[\s-]?fires?|friendly\sfire|free\sfire|amazon\sfire|fire\s(?:tv|hd|stick|emblem)|ring\sof\sfire
    |(?:open(?:s|ed|ing)?|return(?:s|ed|ing)?|exchang(?:e|es|ed|ing)(?:\sof)?|hold(?:s|ing)?|held|trad(?:e|es|ed|ing)|under|artillery|rocket|mortar|tank|sniper|police|enemy|heavy|drone|missile)\sfire
    |(?:come|comes|came|coming|draws?|drew)\s(?:under\s)?fire|line\sof\sfire|baptism\s(?:of|by)\sfire|playing\swith\sfire|fire\s(?:at|on|upon)\s(?:troops|police|soldiers|protesters|civilians|crowds?)
    |(?:to|will|would|could|can|may|might|must|should|not|they|he|she|who)\sfire(?!s?\s(?:risk|danger|service|department|crews?|brigade|engines?))
    |fires?\s(?:coach|manager|ceo|chief|staff|employees?|workers?|missiles?|rockets?|shots?|warning\sshots?|back|salvos?|\d+\s\w+))\b""", re.I | re.X)
FIRE = re.compile(r"\b(?:(?:landfills?|(?:garbage|trash|waste)\s(?:mountains?|hills?|dumps?)|dump\s?yards?)\s(?:\w+\s){0,4}(?:burns?|burning|smou?lder\w*)|burning\s(?:\w+\s)?(?:landfills?|(?:garbage|trash|waste)\s\w+)|fires?|blazes?|ablaze|infernos?|fire[\s-]?fighters?|fire[\s-]?fighting|arson\w*|gutted|burn(?:ed|t|ing)\sdown|goes\sup\sin\sflames|in\sflames|flames)\b", re.I)

# --- How large a fire is ---
ENOUGH = 100                        # hectares
_UNITS = {"acre": 0.404686, "hectare": 1.0, "ha": 1.0, "sq km": 100.0, "square kilomet": 100.0, "km2": 100.0, "sq mile": 258.999, "square mile": 258.999}
_AREA = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?|(?:tens\sof\s|hundreds\sof\s)?thousands|hundreds|millions?)[\s-]*(hundred|thousand|lakh|million|k)?[\s-]*(?:of\s)?(?:\w+\s)?"
                   r"(acres?|hectares?|ha|sq\.?\s?km|square\skilomet(?:er|re)s?|km2|sq\.?\smiles?|square\smiles?)\b", re.I)
_COUNT = re.compile(rf"\b(\d[\d,]*|hundreds|thousands|dozens|scores)\s(?:of\s)?(?:\w+\s){{0,2}}(?:{_MANY}|fires|blazes|(?:{_LAND}|{_LANDS})[\s-]fire\s(?:incidents|points|cases|hot\s?spots)|(?:stubble|crop|residue|farm)[\s-]burning\s(?:incidents|cases|events)|fire\s(?:incidents|points|hot\s?spots))\b"
                    rf"|(?:{_MANY}|(?:stubble|crop|residue)[\s-]burning|fire\s(?:incidents|points))\s(?:\w+\s){{0,3}}(?:cross(?:es)?|touch(?:es)?|reach(?:es)?|to|top|tops|exceed|exceeds|past|at)\s(?:over\s)?(\d[\d,]*)", re.I)
_BURNS = rf"(?:{_LAND}|{_LANDS}|fires?|blazes?|infernos?|flames|wild\w+|bush\w+|landfills?|areas?|tracts?|swathes?|acres|hectares)"
_LARGE = re.compile(rf"""\b(?:(?:massive|huge|giant|major|vast|enormous|monster|gigantic|big(?:gest)?|large(?:st)?|worst|deadl(?:y|iest)|catastrophic|devastating|unprecedented|record|raging|fierce|intense|severe)[\s-](?:[\w'-]+\s){{0,2}}{_BURNS}
    |(?:fires?|blazes?|\w+fires?|burning)\s(?:\w+\s){{0,4}}(?:massive|huge|largest|biggest|worst|deadliest|catastrophic|devastating|unprecedented)|mega[\s-]?fires?|rag(?:es?|ed|ing)|ravag\w+|sweeps?|swept|sweeping|tears?\sthrough|roars?|explodes?
    |engulf\w*|out\sof\scontrol|uncontrol\w+|spread(?:s|ing)?|widespread|grow(?:s|ing)|expands?|destroy\w*|devastat(?:es?|ed)|scorch(?:es|ed|ing)|char(?:s|red)|swath(?:es?|s)|large[\s-]scale|surg\w+|soar\w*|spik\w+|highest|skyrocket\w*|(?:sharp|steep|big|huge|\d+[\s-]fold)\s(?:rise|jump|increase|surge)|doubl(?:es?|ed)|tripl(?:es?|ed)|perish\w*|(?:toxic|thick|dense)\s(?:smoke|fumes)|smoke\s(?:\w+\s){0,6}(?:blankets?|chok\w+|covers?|shrouds?)|chokes?
    |evacuat\w*|flee(?:s|ing)?|fled|forced\sfrom|state\sof\semergency|emergency\sdeclared|declares?\s(?:an?\s)?(?:state\sof\s)?emergency|threaten(?:s|ed|ing)|toll
    |army|air\sforce|iaf|ndrf|helicopters?|choppers?|water\sbombers?|for\s(?:days|weeks)|(?:second|third|fourth|fifth|sixth|seventh|\d+(?:th|rd|nd|st))\s(?:straight\s|consecutive\s)?day|(?:for|in)\s(?:\w+|\d+)\sdays|villages|homes\s(?:lost|burn\w*|destroyed))\b""", re.I | re.X)
_SMALL = re.compile(r"\b(?:small|minor|tiny|brief|little|doused?|put\sout|extinguish\w*|quickly|contained\swithin|nearly\sout)\b", re.I)
# A story that talks about fires and not of one that burns.
_TALK = re.compile(r"""\b(?:mock|drills?|awareness|training|trained|workshop|seminar|prevent\w*|precautions?|preparedness|prepares?|preparing|guidelines?|policy|scheme|tenders?|budget|funds?|funding|donat\w*|fundrais\w*|insur\w+|premiums?
    |risks?|danger|warnings?(?!\ssigns)|warned|warns?|alerts?|forecast\w*|advisor(?:y|ies)|season\s(?:begins|opens|starts|ends)|bans?|banned|anniversary|remember\w*|memorial|lessons?|stud(?:y|ies)|research\w*|scientists?|report\ssays|how\sto|why|what\sto|explained|opinion|editorial|review
    |recover\w*|rebuil\w+|reopen\w*|planned\sburns?|prescribed|controlled\sburns?|hazard\sreduction|awards?|honou?r\w*|exhibition|museum|book|novel|app|years?\s(?:on|later|after|ago))\b""", re.I | re.X)
# Fires that became fewer, money, and a lack of fuel: none of these is a large fire that burned.
_FELL = re.compile(r"""\b(?:\d[\d.]*\s?(?:%|per\s?cent|percent|times)\s(?:\w+\s){0,2}(?:drops?|dips?|falls?|declines?|decreases?|reductions?|cuts?|fewer|less|lower|down)
    |(?:drop(?:s|ped)?|dip(?:s|ped)?|f[ae]lls?|declin(?:es?|ed)|decreas(?:es?|ed)|reduc(?:es?|ed|tion)|plung(?:es?|ed)|slump(?:s|ed)?|down|cut(?:s)?|slashed|halved)\s(?:(?:of|by|in|to|from|over|nearly|about|around|almost|more\sthan|a|sharply|significantly|marginally)\s){0,3}(?:\d[\d.,]*(?!\S)(?!\s(?:\w+\s)?lit(?:re|er)s)|half|(?:\w+\s){0,2}(?:fires|burning|incidents|cases))
    |(?:fires|burning|incidents|cases|count)\s(?:\w+\s){0,4}(?:drop(?:s|ped)?|dip(?:s|ped)?|f[ae]lls?|declin\w+|decreas\w+|reduc\w+|down|plung\w+|slump\w*|halved|lowest|fewer)|(?:drop|dip|fall|decline|decrease|reduction)\sin|lowest|fewer|curb(?:s|ed|ing)?|no\s(?:fresh|new|major)\s(?:\w+\s)?(?:fires?|incidents?))\b
    |\d\s?%\s(?:drop|dip|fall|decline|reduction|less|fewer)""", re.I | re.X)
_MONEY = re.compile(r"(?:₹|\brs\.?\s?\d|\b(?:crores?|rupees|subsid(?:y|ies)|compensation|allocat\w+|grants?|loans?|budget|funds?|funding|fined?|fines|penalt(?:y|ies)|tenders?|prices?|market\sshare)\b)", re.I)
_FUEL = re.compile(r"""\b(?:(?:lpg|lng|gas|fuel|energy|oil|power|diesel|petrol|coal|kerosene)\s(?:\w+\s)?(?:crisis|crunch|shortages?|shortfall|suppl(?:y|ies)|prices?|refills?|stoves?|queues?)|fire\s?wood|wood[\s-](?:fires?|stoves?|fired)|cook(?:ing|s)?|cook\s?stoves?|stoves?|chulh?as?
    |bio\s?gas|bio\s?mass|barbecues?|bonfires?|fireplaces?|energy\scrisis|clean\scooking)\b""", re.I | re.X)
# A story that says how fires on the land and the climate, the weather or the air belong together.
_CLIMATE = re.compile(r"""\b(?:climate|global\swarming|warming|heat[\s-]?waves?|(?:extreme|record)\sheat|el\sni[nñ]o|smoke|smog|haze|air\s(?:quality|pollution)|pollution|aqi|emissions?|carbon|(?:million|lakh|crore)\s(?:people|indians|americans|residents))\b""", re.I | re.X)
_BEASTS = r"(?:wildlife|wild\sanimals?|animals?|birds?|elephants?|tigers?|leopards?|rhinos?|deer|koalas?|kangaroos?|jaguars?|orangutans?|monkeys?|bears?|species|habitats?|biodiversity|flora|fauna|livestock)"
_HARM = r"(?:kill\w*|dead|die[ds]?|perish\w*|harm\w*|hurt|injur\w*|threat\w*|endanger\w*|danger|extinct\w*|flee\w*|fled|los[est]\w*|destroy\w*|wip\w+|burn\w*|charred|toll|hit|affect\w*|suffer\w*|displac\w*|crisis|risk)"
_WILDLIFE = re.compile(rf"\b(?:{_BEASTS}\b(?!\s(?:sanctuary|reserve))(?:\s[\w'-]+){{0,6}}\s{_HARM}|{_HARM}(?:\s[\w'-]+){{0,6}}\s{_BEASTS}(?!\s(?:sanctuary|reserve)))\b", re.I)
_NO_CLIMATE = re.compile(r"\b(?:smoke[\s-](?:free|bombs?|screens?|detectors?|alarms?)|smoke\sand\smirrors|political\sclimate|business\sclimate|not\s(?:to\sblame|behind|responsible)|\w+(?:'s)?\sshare)\b", re.I)
# What burns when it is no fire on the land.
_BUILT = re.compile(r"""\b(?:houses?|homes?|huts?|shant(?:y|ies)|slums?|colony|flats?|apartments?|buildings?|towers?|high-?rise|hotels?|restaurants?|shops?|showrooms?|markets?|bazaars?|malls?|stores?|godowns?|warehouses?|factor(?:y|ies)|mills?|plants?
    |refiner(?:y|ies)|chemical|pipelines?|tankers?|trucks?|bus(?:es)?|cars?|vehicles?|trains?|coach|boats?|ships?|planes?|aircraft|hospitals?|schools?|colleges?|temples?|church(?:es)?|mosques?|offices?|barns?|garages?|kitchens?|cylinders?|short[\s-]circuit
    |fireworks?|crackers?|scrap|tyres?|burnt\salive|burned\salive|incident)\b""", re.I | re.X)

# What no headline may be about, whatever else it says: party politics, crime, war, films and shows, sport, social media.
OFF = re.compile(r"""\b(?:elections?|by-?polls?|polls?|polling|ballots?|voters?|votes?|campaign\s(?:trail|rally)|rall(?:y|ies)|manifestos?|lok\ssabha|rajya\ssabha|opposition|impeach\w*|parliament(?:ary)?|senat(?:e|ors?)|assembly|coalition|mlas?|mps?|mlcs?|legislators?|lawmakers?|councillors?
    |bjp|aap|congress(?:m[ae]n)?|republicans?|democrats?|labour\sparty|tor(?:y|ies)|hits?\sout|lash(?:es|ed)?\sout|no-confidence|resign(?:s|ed|ation)?|sworn\sin|political\w*|politic(?:s|ians?)|constituenc(?:y|ies)|slams?|slammed|blames?|blamed|accus\w+
    |arrest\w*|arson\w*|jail\w*|prison\w*|sentenc\w+|charged|court(?!\s(?:colony|area|road))|trial|lawsuits?|sue[sd]?|murder\w*|suspects?|quiz(?:zes|zed)?|probe|fir\slodged|accused|convict\w*|robber\w*|rape\w*|lynch\w*|suicide|self-immolat\w*
    |missiles?|air\s?strikes?|shelling|militants?|terror(?:ists?|ism)?|maoists?|naxals?|gunmen|bomb(?:ing|ings|s)?|blasts?|rebels|warplanes?|drone\s(?:attack|strike)s?|war|riots?
    |movies?|films?|box\soffice|teasers?|trailers?\s(?:out|released?|launch)|bollywood|tollywood|kollywood|hollywood|netflix|web\sseries|tv\s(?:show|series)|actors?|actress(?:es)?|celebrit(?:y|ies)|singers?|albums?|songs?|concerts?|oscars?|grammys?|big\sboss|finale|episode
    |viral|instagram|tik\s?tok|facebook|twitter|tweets?|tweeted|youtubers?|influencers?|netizens|memes?|trolled|hashtags?|social\smedia
    |cricket(?:ers?)?|ipl|football(?:ers?)?|soccer|tennis|nba|nfl|nhl|olympics?|world\scup|grand\sprix|quarterback|goalkeeper|tournaments?|innings|wickets?
    |stocks?|shares|ipo|smartphones?|fashion|dating|bitcoin|crypto\w*|horoscopes?|recipes?|lotter(?:y|ies)|video\sgames?|gamers?|gaming)\b""", re.I | re.X)
# People in office. What they say or visit is politics here, also when a fire is the reason.
_OFFICE = re.compile(r"\b(?:ministers?|cm|pm|governors?|gov|govt|government|mayor|president|premier|chancellor|secretary|commissioner|visits?|visited|toured|meets?|chairs|modi|trump|biden|obama|rahul|gandhi|kejriwal|yogi)\b", re.I)
# Words that leave a story out unless its headline speaks of a large fire on the land: "Police evacuate town as wildfire spreads".
_AWAY = re.compile(r"\b(?:police|cops?|troops|protests?|protesters?|(?<!lightning )strikes?|shoot(?:ing|out)s?|coach(?:es)?|tv|trailers?|labour)\b", re.I)
_BURNT_ALIVE = re.compile(r"\b(?:burn(?:t|ed)\s(?:alive|to\sdeath)|charred\sto\sdeath)\b", re.I)
# A fire in which many people died. A crash that ends in flames is another kind of story.
MANY_DEAD = 10
SOME_DEAD = 3                       # in a fire on the land: one with fewer deaths has to be large by another word
_NUMBERS = {name: 10 + n for n, name in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())} | {"dozens": 24, "scores": 40, "hundreds": 200}
_N = rf"(\d{{1,3}}(?:,\d{{3}})*|{'|'.join(_NUMBERS)})"
_WHO = r"(?:\s(?:(?:of|more|other|young|elderly|migrant|factory|hotel|newborn)\s)*(?:people|persons?|workers?|labourers?|patients?|students?|pupils?|children|kids|babies|newborns|infants|women|men|girls|boys|guests?|tourists?|residents?|villagers?|family\smembers|members|devotees|pilgrims|prisoners|inmates|migrants|passengers|firefighters?|others))?"
_DEATHS = re.compile(rf"\b(?:{_N}{_WHO}\s(?:(?:are|were|have|has|been|feared|reported|confirmed|now)\s){{0,3}}(?:killed|dead|die[ds]?|perish(?:ed)?|burn(?:t|ed)\s(?:alive|to\sdeath)|charred|lose\stheir\slives|lost\stheir\slives|deaths|bodies)"
                     rf"|(?:kill(?:s|ed|ing)?|claim(?:s|ed|ing)?|leaves?|left|dead\D{{1,12}})\s(?:(?:at\sleast|over|more\sthan|nearly|about|around|as\smany\sas|some|the\slives\sof)\s)?{_N}\b(?!\s(?:hurt|injured|wounded|homeless|houses|homes|huts|shops|acres|hectares|animals|cattle|goats|sheep|cows))"
                     rf"|toll\s(?:(?:\w+\s){{0,8}}?(?:to|at|hits|reaches|touches|crosses|now)\s)?{_N})\b", re.I)
_CRASH = re.compile(r"\b(?:bus(?:es)?|cars?|trucks?|tankers?|trains?|planes?|aircraft|jets?|helicopters?|boats?|ferry|ships?|vans?|crash\w*|collision|collides?|accident|volcan\w*|quake|earthquake|explosions?|blasts?|firing)\b", re.I)


def plain(text: str) -> str:
    """The same without accents, so that São Paulo and Sao Paulo are one."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", text.replace("’", "'")).encode("ascii", "ignore").decode()).strip()


def fire_in(text: str) -> int:
    """2 for a fire on the land, 1 for any fire, and 0 for none. A ceasefire and a fired manager are none."""
    text = plain(text)
    if WILD.search(text):
        return 2
    return 1 if FIRE.search(_IDIOMS.sub(" ", text)) else 0


def hectares_in(text: str) -> float | None:
    """The largest area that a text gives, in hectares. "Thousands of acres" counts as two thousand."""
    found = []
    for amount, times, unit in _AREA.findall(plain(text)):
        word = amount.lower()
        value = float(amount.replace(",", "")) if word[0].isdigit() else 2e6 if "million" in word else 2e5 if word.startswith("hundreds of") else 2e4 if word.startswith("tens") else 2e3 if "thousand" in word else 200
        value *= {"hundred": 1e2, "thousand": 1e3, "k": 1e3, "lakh": 1e5, "million": 1e6}.get(times.lower(), 1)
        unit = re.sub(r"\s+", " ", unit.lower().replace(".", "")).replace("sqkm", "sq km")
        found.append(value * next(size for name, size in _UNITS.items() if unit.startswith(name)))
    return max(found, default=None)


def _many(text: str) -> bool:
    """Whether a text counts at least ten fires."""
    counts = [number for groups in _COUNT.findall(text) for number in groups if number and not re.fullmatch(r"(?:19|20)\d\d", number)]
    return any(not number[0].isdigit() or int(number.replace(",", "") or 0) >= 10 for number in counts)


def deaths_in(text: str) -> int:
    """How many people died, by the largest number that a text gives."""
    words = [number.lower() for groups in _DEATHS.findall(plain(text)) for number in groups if number]
    return max((_NUMBERS.get(word) or int(word.replace(",", "")) for word in words), default=0)


def large_fire_in(headline: str, text: str = "") -> int:
    """0 for what is left out, 1 for a fire in buildings that killed many, 2 for fires on the land and the climate, nature or the
    air, 3 for a large fire on the land, and 4 for a large one that did harm to the climate, nature or the air."""
    headline, text = plain(headline), plain(text)
    whole, dead = f"{headline}. {text}", deaths_in(f"{headline}. {text}")
    burnt = fire_in(headline) or bool(_BURNT_ALIVE.search(headline))
    if not burnt or OFF.search(headline) or _OFFICE.search(headline) or _MONEY.search(headline) or _FUEL.search(headline):
        return 0
    area, dump = hectares_in(whole), bool(LANDFILL.search(headline))
    wild = dump or bool(WILD.search(headline))
    # Large fires in America have names, such as the Dixie Fire, and then the description says what burns.
    if wild or (not _BUILT.search(headline) and dead < MANY_DEAD and (WILD.search(text) or LANDFILL.search(text) or (area or 0) >= ENOUGH)):
        said = _many(headline) or bool(_LARGE.search(headline)) or deaths_in(headline) >= SOME_DEAD
        if (_AWAY.search(headline) and not (wild and said)) or _FELL.search(headline) or (not said and _FUEL.search(text)):
            return 0
        linked = _WILDLIFE.search(headline) or (_CLIMATE.search(headline) and not _NO_CLIMATE.search(headline))
        linked = linked and not _SMALL.search(headline) and not re.search(r"\b(?:no|not|without)\b", headline, re.I)
        if area is not None and (area < ENOUGH or not _TALK.search(headline)):
            return (4 if linked else 3) if area >= ENOUGH else 0
        if _TALK.search(headline) or not (said or _many(whole) or (_LARGE.search(text) and not _SMALL.search(headline))):
            return 2 if linked and wild and not dump else 0
        return 4 if linked else 3
    if _CRASH.search(headline) or _TALK.search(headline):
        return 0
    return 1 if dead >= MANY_DEAD else 0


def may_be_large(words: str) -> bool:
    """Whether the page behind an address is worth opening, by the words of the address: its headline often says more."""
    words = plain(words)
    if not (fire_in(words) or _BURNT_ALIVE.search(words)) or any(rule.search(words) for rule in (OFF, _OFFICE, _MONEY, _FUEL, _FELL)):
        return False
    return bool(WILD.search(words) or LANDFILL.search(words)) or not _BUILT.search(words) or bool(re.search(r"\b(?:kill\w*|dead|die[ds]?|deaths?|toll|charred|alive|perish\w*|lives|massive|huge|major|deadly|tragedy|horror)\b", words, re.I))


@once(1)
def _names() -> dict[str, dict[str, list[str]]]:
    return json.loads(FILE.read_text(encoding="utf-8"))


def news_names(place: str) -> list[str]:
    """A place under each of the names that papers use, with and without accents."""
    names = [re.sub(r"[^\w\s.\-']", " ", name).replace("_", " ").strip() for name in NEWS_NAMES.get(place, [place])]
    return list(dict.fromkeys([*names, *(name for name in map(plain, names) if len(name) > 2)]))


def _any(names, also: str = "") -> re.Pattern | None:
    """Finds one of the names as whole words that begin with a capital letter."""
    names = sorted({plain(name) for name in names} - {""}, key=len, reverse=True)
    parts = [re.escape(name).replace(r"\ ", r"[\s-]") for name in names] + ([also] if also else [])
    return re.compile(rf"(?<!\w)(?:{'|'.join(parts)})(?![A-Za-z0-9])", re.I) if parts else None


# A town is only believed where the words around it speak of a place: Hassan is a town and also a name of people.
_BEFORE = re.compile(r"(?:\b(?:in|near|at|of|from|around|across|outside|over|through|for|to|into|towards?|between|hits?|rocks?|grips?|ravages?|ravaged|engulfs?|threatens?|sweeps?|and)\s(?:the\s|parts\sof\s)?|[,/(-]\s?)$", re.I)
_AFTER = re.compile(r"(?:'s?)?(?:\s?[:,)(/-]|\s(?:districts?|regions?|provinces?|county|state|city|towns?|villages?|areas?|valley|hills?|mountains?|national|tiger|reserve|sanctuary|range|coast|and"
                    r"|wild\w*|bush\w*|brush|grass\w*|forests?|jungles?|crops?|farms?|fields?|stubble|peat\w*|fires?|blazes?|inferno|burns?|burning|battles?|ablaze|on\sfire)\b|(?:\s\w+){1,2}\sfires?\b)", re.I)


_BURNING = re.compile(r"\b(?:fires?|blazes?|ablaze|infernos?|flames|burn(?:t|ed|s|ing)?)\b", re.I)


def _spots(pattern: re.Pattern | None, text: str, as_place: bool = False) -> list[tuple[int, int]]:
    """Where a name stands in a text, and with ``as_place`` only where it is used like the name of a place."""
    found = [match.span() for match in pattern.finditer(text) if match[0][0].isupper()] if pattern else []
    return [(begin, end) for begin, end in found if not as_place or _BEFORE.search(text[:begin]) or _AFTER.match(text[end:])]


@once(1)
def _everywhere() -> re.Pattern:
    """Every country, its people and every state whose name is more than a direction."""
    lands = _names()
    return _any([other for land, states in lands.items() for name in (land, *(state for state in states if len(state) > 3 and not set(re.split(r"[\s.]+", plain(state).casefold())) <= GENERAL | {""})) for other in news_names(name)],
                "|".join([*PEOPLE.values(), *(f"{re.escape(name)}ns?" for name in ENDING_N), *SHORT.values()]))


def _found(pattern: re.Pattern | None, text: str) -> bool:
    return bool(pattern) and any(match[0][0].isupper() for match in pattern.finditer(text))


@dataclass(frozen=True)
class Place:
    """How to tell from a text that it is about a place."""
    name: str
    itself: re.Pattern | None       # its own names
    inside: re.Pattern | None       # states, districts and towns in it
    longer: re.Pattern | None       # other places whose name has this one in it, like New South Wales for Wales
    home: re.Pattern | None         # the country around it
    others: re.Pattern | None       # other countries that have a place of this name, and towns in those places
    other_lands: frozenset[str]
    general: bool                   # its name says nothing without its country
    towns: re.Pattern | None        # of the places inside, those that are no state
    states: re.Pattern | None       # and those that are
    shared: re.Pattern | None       # states whose name alone does not tell the country, such as Victoria
    people: re.Pattern | None       # its people and its short name, as in "Indian forest fires"
    mine: frozenset[str]            # every name that is this place, is inside it or is the country around it
    land: str                       # the country that it is or lies in

    def near(self, places: tuple[str, ...]) -> tuple[str, ...] | None:
        """Of places such as "Cuttack, Orissa, India", the names of those that are inside. None when no place is."""
        found = None
        for one in places:
            *inner, land = [part.strip() for part in one.split(",")]
            state = inner[-1] if inner else ""
            if _found(self.home, land) and _found(self.itself, state) if self.home else _found(self.itself, land):
                found = (found or ()) + tuple(name for name in (inner[:-1] if self.home else inner) if len(name) > 3)
        return found

    def named_in(self, text: str, land: str = "", near: tuple[str, ...] = ()) -> bool:
        """``land`` is the country that the paper is from, if that is known, and ``near`` are more names inside the place."""
        text = plain(text)
        if near and _found(_any(near), text):
            return True
        if self.longer:
            text = self.longer.sub(" ", text)
        inside, home = _found(self.inside, text), _found(self.home, text)
        if self.general:
            return inside or (home and _found(self.itself, text))
        if not (inside or _found(self.itself, text)):
            return False
        if self.others and not home and not inside:
            return not _found(self.others, text) and land not in self.other_lands
        return True


    def burns_in(self, headline: str, text: str = "", land: str = "", near: tuple[str, ...] = ()) -> bool:
        """Whether the fire of a story is in this place, and not only somebody or something from it."""
        head = plain(headline)
        whole = f"{head}. {plain(text)}"
        local = land == self.land and _spots(self.shared, whole, True)          # a paper of the country need not say which Victoria it means
        if not local and not self.named_in(whole, land, near):
            return False
        sure = _spots(self.states, whole) or _spots(self.itself, whole) or _spots(self.people, whole, True) or (self.general and _found(self.home, whole))
        towns = _spots(self.towns, whole, True) if land == self.land else []
        if not (local or sure or towns or _spots(_any(near) if near else None, whole, True)):
            return False
        # Another country or state in the headline takes the fire, when it stands closer to it.
        text = self.longer.sub(lambda match: " " * len(match[0]), head) if self.longer else head
        here = _spots(self.itself, text) + _spots(self.inside, text) + (_spots(self.shared, text) if local else []) + (_spots(_any(near), text) if near else [])
        there = [(begin, end) for begin, end in _spots(_everywhere(), head, True) if plain(head[begin:end]).casefold() not in self.mine and not any(first < end and begin < last for first, last in here)]
        if not there:
            return True
        fires = [match.span() for pattern in (WILD, _BURNING) for match in pattern.finditer(head)]

        def away(spots: list[tuple[int, int]]) -> int:
            return min((max(begin - last, first - end, 0) for begin, end in spots for first, last in fires), default=0)
        return bool(here) and away(here) <= away(there) + 3


@once(200)
def place_of(name: str, within: str | None = None) -> Place:
    lands = _names()
    states: list[str] = []
    shared: list[str] = []
    if within in lands and name in lands[within]:
        home, towns = within, lands[within][name]
    elif name in lands:
        home, towns = None, [inner for state, inner_towns in lands[name].items() for inner in (*([state] if _tells(state, name) else []), *inner_towns)]
        towns = [other for inner in towns for other in news_names(inner)]
        states = [other for state in lands[name] if _tells(state, name) for other in news_names(state)]
        shared = [state for state in lands[name] if len(state) > 3 and state not in states and not set(re.split(r"[\s.]+", plain(state).casefold())) <= GENERAL | {""}]
    else:
        owners = [land for land, states in lands.items() if name in states]
        home, towns = within or (owners[0] if len(owners) == 1 else None), lands[owners[0]][name] if len(owners) == 1 else []
    own = {plain(other).casefold() for other in news_names(name)}
    words = _any(own)
    longer = {other for land, states in lands.items() for other in (land, *states, *(town for inner in states.values() for town in inner))
              if plain(other).casefold() not in own and words and words.search(plain(other))} - set(towns) - {home}
    rivals = {land: states[name] for land, states in lands.items() if name in states and land not in (home, name)}
    if home and name in lands:                                  # a state that is called like a country, such as Georgia
        rivals[name] = [town for inner in lands[name].values() for town in inner]
    # "South" is a district of Sikkim, and half of the world's names begin with it.
    towns = [town for town in towns if not set(re.split(r"[\s.]+", plain(town).casefold())) <= GENERAL | {""}]
    people = [PEOPLE[name]] if name in PEOPLE else [f"{re.escape(plain(name))}ns?"] if name in ENDING_N else []
    also = "|".join(people + ([SHORT[name]] if name in SHORT else []))
    around = [home, *([PEOPLE[home]] if home in PEOPLE else [f"{home}n", f"{home}ns"])] if home else []
    return Place(name, words, _any(towns, also), _any(longer), _any(news_names(home), SHORT.get(home, "")) if home else None,
                 _any([other for land in rivals for other in news_names(land) if land != name] + [town for towns_there in rivals.values() for town in towns_there]) if rivals else None,
                 frozenset(rivals), bool(set(re.split(r"[\s.]+", plain(name).casefold())) <= GENERAL | {""}),
                 _any(set(towns) - set(states)), _any(states), _any(shared), _any([], also), frozenset(plain(one).casefold() for one in (*own, *towns, *states, *around, *news_names(home or name))), home or name)


def _tells(state: str, land: str) -> bool:
    """Whether the name of a state is enough to know the country."""
    words = set(re.split(r"[\s.]+", plain(state).casefold()))
    return len(plain(state)) > 3 and not words <= GENERAL | {""} and state not in _names() and sum(state in states for states in _names().values()) == 1
