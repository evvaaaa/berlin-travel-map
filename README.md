[![CI](https://github.com/evvaaaa/berlin-travel-map/actions/workflows/ci.yml/badge.svg)](https://github.com/evvaaaa/berlin-travel-map/actions/workflows/ci.yml)

# Berlin Travel Map

Explore how long it takes to travel to or from a point in Berlin by public transport and on foot. The map uses scheduled travel times, not live delays. No account or API key is required.

## Run locally

With Docker Compose v2 installed, run:

```sh
docker compose up --build
```

Open [Berlin Travel Map](http://127.0.0.1:8080). The first start takes several minutes to download and prepare the data. After that, the map works offline.

## Credits

- [VBB](https://www.vbb.de/vbb-services/api-open-data/datensaetze/) provides the public transport timetables.
- Map, addresses and walking routes use data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL), via [Geofabrik](https://download.geofabrik.de/europe/germany/berlin.html).
