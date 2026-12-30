"""Build the small outline files that the app ships with: countries, and the states or provinces of each.

Input is the Natural Earth 1:10m "countries, India point of view" GeoJSON
(public domain). Rings are simplified so that the result is small enough to
load in a browser and accurate enough to decide which country a hot spot is in.

    python scripts/build_reference.py ne_10m_admin_0_countries_ind.geojson ne_10m_admin_1_states_provinces.geojson

The names of the towns inside each state, for the news, come from GeoNames ("cities15000", CC BY 4.0) and
the districts of India from DataMeet (CC BY 2.5 India), as lines of "district,state". The last file is a list
of English words, one per line: a town that is called like an ordinary word is left out.

    python scripts/build_reference.py - - cities15000.txt districts.csv words.txt
"""
import csv
import itertools
import json
import sys
import unicodedata
from pathlib import Path

TOLERANCE = 0.02      # degrees, about 2 km
MIN_RING_AREA = 0.002  # square degrees; smaller islands are dropped unless it is all a country has
STATE_TOLERANCE = 0.05
OUT = Path(__file__).resolve().parents[1] / "backend" / "fireatlas" / "reference" / "countries.geojson"


def simplify(points, tolerance):
    """Ramer-Douglas-Peucker without recursion."""
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length = dx * dx + dy * dy
        worst, index = tolerance * tolerance, None
        for i in range(first + 1, last):
            x, y = points[i]
            t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / length)) if length else 0
            distance = (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2
            if distance > worst:
                worst, index = distance, i
        if index is not None:
            keep[index] = True
            stack += [(first, index), (index, last)]
    return [p for p, flag in zip(points, keep) if flag]


def ring_area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2


def simplify_ring(ring, tolerance=TOLERANCE):
    ring = [(p[0], p[1]) for p in ring]
    if len(ring) < 5:
        return ring
    half = len(ring) // 2  # a closed ring has equal end points, so split it once
    line = simplify(ring[:half + 1], tolerance) + simplify(ring[half:], tolerance)[1:]
    return line if len(line) >= 4 else ring


def main(source):
    features = []
    for feature in json.loads(Path(source).read_text(encoding="utf-8"))["features"]:
        props, geometry = feature["properties"], feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        biggest = max(ring_area(p[0]) for p in polygons)
        kept = [[[[round(x, 3), round(y, 3)] for x, y in simplify_ring(ring)]
                 for i, ring in enumerate(polygon) if i == 0 or ring_area(ring) > MIN_RING_AREA]
                for polygon in polygons
                if ring_area(polygon[0]) > MIN_RING_AREA or ring_area(polygon[0]) == biggest]
        xs = [x for p in kept for x, _ in p[0]]
        ys = [y for p in kept for _, y in p[0]]
        features.append({"type": "Feature", "properties": {
            "code": props["ADM0_A3"], "name": props["NAME_LONG"], "continent": props["CONTINENT"],
            "bbox": [min(xs), min(ys), max(xs), max(ys)],
        }, "geometry": {"type": "MultiPolygon", "coordinates": kept}})
    features.sort(key=lambda f: f["properties"]["name"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(features)} countries, {OUT.stat().st_size / 1e6:.2f} MB -> {OUT}")


def states(source):
    """The first level below a country: states, provinces, regions. Each with its name and its outer rings."""
    known = {f["properties"]["code"] for f in json.loads(OUT.read_text(encoding="utf-8"))["features"]}
    found = {}
    for feature in json.loads(Path(source).read_text(encoding="utf-8"))["features"]:
        props, geometry = feature["properties"], feature["geometry"]
        if not geometry or props["adm0_a3"] not in known or not props.get("name"):
            continue
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        biggest = max(ring_area(p[0]) for p in polygons)
        rings = [[[round(x, 2), round(y, 2)] for x, y in simplify_ring(p[0], STATE_TOLERANCE)]
                 for p in polygons if ring_area(p[0]) > 0.01 or ring_area(p[0]) == biggest]
        found.setdefault(props["adm0_a3"], {}).setdefault(props["name"], []).extend(rings)
    out = OUT.with_name("states.json")
    out.write_text(json.dumps({code: dict(sorted(names.items())) for code, names in sorted(found.items())},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"states of {len(found)} countries, {out.stat().st_size / 1e6:.2f} MB -> {out}")


def plain(name):
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().strip()


def names(towns_file, districts_file, words_file):
    """The towns and districts inside each state: {country: {state: [names]}}. A name goes to the largest place that has it."""
    sys.path.insert(0, str(OUT.parents[2]))
    import numpy as np

    from fireatlas.areas import countries
    from fireatlas.places import country_numbers
    from fireatlas.states import layout, outlines
    lands = list(countries().values())
    words = {line.strip() for line in Path(words_file).read_text(encoding="utf-8").splitlines()}
    words = {word for word in words if word.islower()}
    towns = [line.split("\t") for line in Path(towns_file).read_text(encoding="utf-8").splitlines()]
    towns.sort(key=lambda town: -int(town[14]))
    lon, lat = (np.array([float(town[i]) for town in towns]) for i in (5, 4))
    land = country_numbers(lon, lat)
    found = {item["name"]: {state: [] for state in outlines(item["code"])} for item in lands}
    taken = {plain(name).casefold() for item in lands for name in (item["name"], *outlines(item["code"]))}
    keep = []
    for i, town in enumerate(towns):
        name = plain(town[1])
        long_enough = len(name) > 4 or (len(name) == 4 and int(town[14]) >= 200_000)     # short names are often names of people
        if land[i] and long_enough and name.casefold() not in taken and name.casefold() not in words:
            taken.add(name.casefold())
            keep.append((int(land[i]), i, name))
    for number, group in itertools.groupby(sorted(keep), key=lambda item: item[0]):
        item, group = lands[number - 1], list(group)
        squares, at = layout(item["code"]), [i for _, i, _ in group]
        where = squares.at(lon[at], lat[at]).tolist() if squares else [255] * len(at)
        for state, (_, _, name) in zip(where, group):
            found[item["name"]].setdefault(squares.names[state] if state != 255 else "", []).append(name)
    india = found["India"]
    listed = [row for row in csv.reader(Path(districts_file).read_text(encoding="utf-8").splitlines())]
    for name, state in listed:
        if len(name) > 4 and name.casefold() not in taken and sum(other == name for other, _ in listed) == 1:
            india[state].append(plain(name))
    out = OUT.with_name("names.json")
    out.write_text(json.dumps(found, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{sum(len(t) for s in found.values() for t in s.values())} names, {out.stat().st_size / 1e6:.2f} MB -> {out}")


if __name__ == "__main__":
    if sys.argv[1] != "-":
        main(sys.argv[1])
    if len(sys.argv) > 2 and sys.argv[2] != "-":
        states(sys.argv[2])
    if len(sys.argv) > 5:
        names(*sys.argv[3:6])
