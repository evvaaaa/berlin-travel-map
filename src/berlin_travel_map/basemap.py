"""Build the local MapLibre source from the same extract as pedestrian routing."""

import gzip
import json
from pathlib import Path
from typing import TextIO

import osmium
from osmium.geom import GeoJSONFactory
from osmium.osm import Area, Node, Way


class Basemap(osmium.SimpleHandler):
    def __init__(self, output: TextIO):
        super().__init__()
        self.output = output
        self.factory = GeoJSONFactory()
        self.first = True

    def emit(self, kind: str, geometry: str, name: str | None = None):
        properties = {"kind": kind}
        if name:
            properties["name"] = name
        if not self.first:
            self.output.write(",")
        self.first = False
        self.output.write('{"type":"Feature","properties":')
        self.output.write(json.dumps(properties, ensure_ascii=False))
        self.output.write(',"geometry":' + geometry + "}")

    def node(self, node: Node):
        place = node.tags.get("place")
        if place in {"suburb", "town", "village", "neighbourhood", "quarter"}:
            if name := node.tags.get("name"):
                self.emit(place, self.factory.create_point(node), name)

    def way(self, way: Way):
        road = way.tags.get("highway")
        if road in {"motorway", "trunk", "primary", "secondary", "tertiary"}:
            kind = "major"
        elif road in {"residential", "living_street", "unclassified"}:
            kind = "street"
        elif way.tags.get("railway") == "rail" and not way.tags.get("service"):
            kind = "rail"
        elif way.tags.get("waterway") in {"river", "canal"}:
            kind = "river"
        else:
            return
        try:
            self.emit(
                kind,
                self.factory.create_linestring(way),
                way.tags.get("name") if road else None,
            )
        except osmium.InvalidLocationError:
            pass  # A way crossing the extract boundary can lack nodes.

    def area(self, area: Area):
        tags = area.tags
        if tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
            kind = "water"
        elif (
            tags.get("natural") == "wood"
            or tags.get("leisure") == "park"
            or tags.get("landuse") in {"forest", "cemetery", "recreation_ground"}
        ):
            kind = "green"
        else:
            return
        try:
            geometry = self.factory.create_multipolygon(area)
        except RuntimeError as error:
            if "invalid area" not in str(error):
                raise
            print(f"Skipping {error}")
            return
        self.emit(kind, geometry)


if __name__ == "__main__":
    target = Path("data/berlin.geojson.gz")
    temp = target.with_suffix(".part")
    with gzip.open(temp, "wt", encoding="utf8", compresslevel=4) as out:
        out.write('{"type":"FeatureCollection","features":[')
        Basemap(out).apply_file("data/berlin.osm.pbf", locations=True, idx="flex_mem")
        out.write("]}")
    temp.replace(target)
