set -eu
if [ "$#" -gt 0 ]; then exec berlin-travel-map "$@"; fi
mkdir -p data
download() {
  if [ ! -s "$2" ]; then
    curl --retry 3 -fL "$1" -o "$2.part"
    mv "$2.part" "$2"
  fi
}
download https://www.vbb.de/vbbgtfs data/vbb.zip
download https://download.geofabrik.de/europe/germany/berlin-latest.osm.pbf data/berlin.osm.pbf
if [ ! -f data/ready ] || [ data/vbb.zip -nt data/ready ] || [ data/berlin.osm.pbf -nt data/ready ]; then
  python -m berlin_travel_map.prepare
  touch data/ready
fi
if [ ! -s data/berlin.geojson.gz ] || [ data/berlin.osm.pbf -nt data/berlin.geojson.gz ]; then
  echo "Building local Berlin basemap…"
  python -m berlin_travel_map.basemap
fi
exec uvicorn berlin_travel_map.api:app --host 0.0.0.0 --port 8080
