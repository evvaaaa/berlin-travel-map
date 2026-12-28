# Berlin Travel Map technical notes

## Local data

The bind-mounted data directory persists. To refresh, stop, rename data to a backup, then start again. Use only trusted local data; the native engine assumes valid generated indexes.

After the initial build and downloads, the map, search and routing run locally without network access. On first start or when the OSM extract changes, [basemap.py](../src/berlin_travel_map/basemap.py) builds a compressed GeoJSON layer from the same extract used for walking. MapLibre renders roads, rail, green space, water and labels locally; coverage ends at the extract boundary. This is a simplified map, not a complete street atlas. Search and journey requests can appear in local server logs. Map © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL); schedules VBB, see [provider terms and data](https://www.vbb.de/vbb-services/api-open-data/datensaetze/).

## Reading the map

Drag the pin, pick on map or search local OSM addresses and Berlin stations. Default: travel **to** Alexanderplatz, on the next Wednesday (including today), a representative weekday, not an average of different dates. Holidays and timetable exceptions apply. Each sample is the arithmetic mean of three separately optimized journeys arriving by 08:15, 08:30 and 08:45 Europe/Berlin. Changing the time moves the window ±15 minutes; depart mode instead starts at those instants. Valid centres 00:15–23:44. Time includes access, walks, transfers, waits and any early-arrival slack. Times are rounded for display. Toggle all transit off for walking only.

The translucent gradient blends nearby sample times with distance weighting. Hover and click use the nearest calculated sample, not the interpolated colour. Legend values are inclusive upper bounds in minutes; click one to filter. Blank areas can indicate filtering, no nearby street or a sample beyond the two-hour search horizon. Calculations sample nearby street nodes on a roughly 550 m grid (maximum displacement 210 m), not continuous coverage or exact door-to-door estimates. Colours encode time only.

## Method and checks

FastAPI uses a [Cython extension](../src/berlin_travel_map/_router.pyx) built at package installation. [Routing indexes](../src/berlin_travel_map/routing.py) store walking edges and transit calls in contiguous NumPy arrays. A bucket per second queues vertices within the two-hour horizon. The search releases the GIL and keeps bounds checking enabled. Unlike repeated point-to-point planning, one traversal per instant covers all samples. Forward search boards feasible scheduled trips and relaxes downstream stops; reverse search uses incoming trips and upstream departures. The first feasible scan of a trip segment fixes its timetable times. Each change goes back through the pedestrian graph. VBB service calendar, date exceptions, pickup/drop-off and route type filters apply. Replacement buses follow the feed's mode.

For local development, install a C compiler and Python headers, then run `uv sync`. After changing the Cython source, use `uv sync --reinstall-package berlin-travel-map` to recompile. Docker handles compilation in a separate build stage.

Run `docker compose exec map python -m unittest discover -s tests -p test_routes.py` with current imported data. This loads another graph; alternatively stop the service and use `docker compose run --rm --entrypoint python map -m unittest discover -s tests -p test_routes.py`. Tests replay a reverse journey forward at the latest departure and one second after, check walking-only, transfer accounting and map/inspection agreement. On this machine a warm 2026-12-30 Alexanderplatz query returned 3,353 points in 1.80 s in one integration run (three searches; excludes startup, HTTP and rendering). Not a latency guarantee. Requests serialize; an inspection reruns searches. Frontend check from the frontend directory: `npm ci && npm run build`.

### Accuracy limits

- Prototype, not validated against an independent journey planner. OSM highway subset, bidirectional walking at 1.35 m/s, largest connected component only. Nearest-node pin snap up to 300 m without extra walking. Stop connections use straight-line distance up to 250 m plus 30 seconds per end. Barriers, entrances, levels, detailed access rules, GTFS pathways and transfer restrictions/minima are not fully modelled. Some changes can be infeasible.
- Single service date only, including its own 24+ hour trips; adjacent service days and DST transitions not combined. VBB-specific importer expects the current column order, numeric service IDs and grouped, ordered trips. No frequency expansion. Refresh expired feeds. Address coverage and building positions depend on OSM; boundary points may lie outside Berlin.
- Scheduled only. No bike routing, scoring, multi-destination weighting or historical adjustments.

## Historical feasibility (28 Dec 2026)

VBB's [catalogue](https://www.vbb.de/vbb-services/api-open-data/datensaetze/) explicitly describes its GTFS archive as **Sollfahrpläne** (planned schedules). It also links [production GTFS-RT](https://production.gtfsrt.vbb.de) and a staging feed. The production landing page responded; this is not verification of payload coverage or a year of observations. No year-long observed delay/closure archive was verified. Request historical actual stop events and disruption records from VBB/operators before promising retrospective coverage.

Prospective collection is plausible, not enabled. Confirm endpoint, licence, retention and polling limits first. Pilot timestamped compressed snapshots with feed timestamp, retrieval time, static feed version and content hash; track outages, duplicate snapshots, entity deletions and trip/stop match rates. Measure storage before choosing retention. Preserve prediction revisions and lead time separately from confirmed actual arrivals/departures. A last prediction is not an observation. Keep cancellations, skipped stops and alerts separate; a missing update is neither punctuality nor closure. Validate alert validity periods and affected segments before aggregation. Publish coverage and missingness alongside any future time-of-day statistics.
