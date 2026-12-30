"""Whether a news story is about fire, and about the place that somebody asked for.

A news archive finds words anywhere in a page: in a menu, in a list of other stories, in an
advertisement. So a search for fires in Odisha also brings a landslide in Kashmir. Here a story
is judged by what its publisher says of it, the headline and the short description, and by nothing
else. It has to speak of fire, and it has to name the place or a place inside it.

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
_LAND = r"(?:wild|forest|bush|brush|grass(?:land)?|vegetation|crop|farm|field|stubble|peat(?:land)?|jungle|wood(?:land)?|hill|land|scrub|moor(?:land)?|heath|straw|residue|agricultural|pasture|savannah?|orchard|mountain)"
WILD = re.compile(rf"\b(?:{_LAND}[\s-]?(?:fires?|blazes?|infernos?)|(?:stubble|crop|residue|straw|paddy|farm|field|sugarcane|agricultural)(?:\s\w+)?[\s-]burning|burning\s(?:of\s)?(?:\w+\s)?(?:stubble|straw|crops?|paddy|residues?|forests?)"
                  r"|slash[\s-]and[\s-]burn|fire\s(?:season|danger|weather|alerts?|points?|hot\s?spots?|incidents?)|forests?\s(?:\w+\s){0,3}(?:on fire|ablaze|gutted|burn(?:s|t|ed|ing)?)|firebreaks?)\b", re.I)
_IDIOMS = re.compile(r"""\b(?:cease[\s-]?fires?|gun[\s-]?fire|cross[\s-]?fire|hell[\s-]?fire|camp[\s-]?fires?|friendly\sfire|free\sfire|amazon\sfire|fire\s(?:tv|hd|stick|emblem)|ring\sof\sfire
    |(?:open(?:s|ed|ing)?|return(?:s|ed|ing)?|exchang(?:e|es|ed|ing)(?:\sof)?|hold(?:s|ing)?|held|trad(?:e|es|ed|ing)|under|artillery|rocket|mortar|tank|sniper|police|enemy|heavy|drone|missile)\sfire
    |(?:come|comes|came|coming|draws?|drew)\s(?:under\s)?fire|line\sof\sfire|baptism\s(?:of|by)\sfire|playing\swith\sfire|fire\s(?:at|on|upon)\s(?:troops|police|soldiers|protesters|civilians|crowds?)
    |(?:to|will|would|could|can|may|might|must|should|not|they|he|she|who)\sfire(?!s?\s(?:risk|danger|service|department|crews?|brigade|engines?))
    |fires?\s(?:coach|manager|ceo|chief|staff|employees?|workers?|missiles?|rockets?|shots?|warning\sshots?|back|salvos?|\d+\s\w+))\b""", re.I | re.X)
FIRE = re.compile(r"\b(?:fires?|blazes?|ablaze|infernos?|fire[\s-]?fighters?|fire[\s-]?fighting|arson\w*|gutted|burn(?:ed|t|ing)\sdown|goes\sup\sin\sflames|in\sflames|flames)\b", re.I)


def plain(text: str) -> str:
    """The same without accents, so that São Paulo and Sao Paulo are one."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", text.replace("’", "'")).encode("ascii", "ignore").decode()).strip()


def fire_in(text: str) -> int:
    """2 for a fire on the land, 1 for any fire, and 0 for none. A ceasefire and a fired manager are none."""
    text = plain(text)
    if WILD.search(text):
        return 2
    return 1 if FIRE.search(_IDIOMS.sub(" ", text)) else 0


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


@once(200)
def place_of(name: str, within: str | None = None) -> Place:
    lands = _names()
    if within in lands and name in lands[within]:
        home, towns = within, lands[within][name]
    elif name in lands:
        home, towns = None, [inner for state, inner_towns in lands[name].items() for inner in (*([state] if _tells(state, name) else []), *inner_towns)]
        towns = [other for inner in towns for other in news_names(inner)]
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
    people = [PEOPLE[name]] if name in PEOPLE else [f"{re.escape(plain(name))}ns?"] if name in ENDING_N else []
    return Place(name, words, _any(towns, "|".join(people + ([SHORT[name]] if name in SHORT else []))), _any(longer), _any(news_names(home), SHORT.get(home, "")) if home else None,
                 _any([other for land in rivals for other in news_names(land) if land != name] + [town for towns_there in rivals.values() for town in towns_there]) if rivals else None,
                 frozenset(rivals), bool(set(re.split(r"[\s.]+", plain(name).casefold())) <= GENERAL | {""}))


def _tells(state: str, land: str) -> bool:
    """Whether the name of a state is enough to know the country."""
    words = set(re.split(r"[\s.]+", plain(state).casefold()))
    return len(plain(state)) > 3 and not words <= GENERAL | {""} and state not in _names() and sum(state in states for states in _names().values()) == 1
