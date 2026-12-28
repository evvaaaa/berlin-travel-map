import { berlinStyle } from "./basemap";
import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import * as maplibre from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import "./style.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
maplibre.setWorkerUrl(workerUrl);

type Place = [string, number, number];
import { surface, corners, limits, colors, type Cell } from "./surface";
type Leg =
  | { walk: number }
  | { wait: number }
  | { line: string; start: string; end: string; dep: number; arr: number };
type Sample = { time: number; seconds: number; legs: Leg[] };
const modes = ["U-Bahn", "S-Bahn", "Tram", "Bus", "Regional", "Ferry"];
const clock = (s: number) =>
  [Math.floor(s / 3600), Math.floor(s / 60) % 60]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
const mins = (s: number) => Math.round(s / 60) + " min";
async function get(url: string, signal?: AbortSignal) {
  const res = await fetch("/api/" + url, { signal });
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the date and time.",
    );
  return data;
}
function App() {
  const map = useRef<maplibre.Map | null>(null);
  const [place, setPlace] = useState<Place>(["Alexanderplatz", 13.413, 52.521]);
  const [q, query] = useState(""),
    [results, found] = useState<Place[]>([]);
  const [day, date] = useState(""),
    [time, when] = useState("08:30"),
    [reverse, direction] = useState(true),
    [mask, toggle] = useState(63);
  const [limit, threshold] = useState(60),
    [cells, paint] = useState<Cell[]>([]),
    [status, report] = useState("Loading…");
  const [pick, select] = useState(false),
    [point, inspect] = useState<number | null>(null),
    [samples, detail] = useState<Sample[]>([]);
  const [ready, loaded] = useState(false);
  const [h, m] = time.split(":").map(Number),
    minute = h * 60 + m;
  const url =
    "map?" +
    new URLSearchParams({
      x: String(place[1]),
      y: String(place[2]),
      minute: String(minute),
      day,
      reverse: String(reverse),
      modes: String(mask),
    });
  function choose(p: Place) {
    setPlace(p);
    query("");
    select(false);
    inspect(null);
    map.current?.easeTo({ center: [p[1], p[2]] });
  }
  useEffect(() => {
    get("default")
      .then(date)
      .catch((e) => report(e.message));
    const instance = new maplibre.Map({
      container: "map",
      center: [13.375, 52.51],
      zoom: 10.6,
      minZoom: 9,
      maxZoom: 15,
      style: berlinStyle,
      maxBounds: [
        [12.92, 52.21],
        [13.91, 52.81],
      ],
    });
    map.current = instance;
    instance.addControl(new maplibre.NavigationControl({ showCompass: false }));
    instance.on("load", () => {
      loaded(true);
    });
    return () => {
      instance.remove();
    };
  }, []);
  useEffect(() => {
    const abort = new AbortController();
    found([]);
    const timer = setTimeout(() => {
      if (q.trim().length >= 3)
        get("search?q=" + encodeURIComponent(q), abort.signal)
          .then(found)
          .catch(() => found([]));
    }, 200);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [q]);
  useEffect(() => {
    if (!day || !time) return;
    const abort = new AbortController();
    report("Calculating…");
    paint([]);
    inspect(null);
    const timer = setTimeout(
      () =>
        get(url, abort.signal)
          .then((data) => {
            paint(data);
            report(data.length ? "" : "No reachable samples");
          })
          .catch((e) => {
            if (!abort.signal.aborted) report(e.message);
          }),
      250,
    );
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [url]);
  useEffect(() => {
    detail([]);
    if (point === null) return;
    const abort = new AbortController();
    get(url + "&point=" + point, abort.signal)
      .then(detail)
      .catch((e) => {
        if (!abort.signal.aborted) report(e.message);
      });
    return () => abort.abort();
  }, [point, url]);
  useEffect(() => {
    const instance = map.current!;
    const marker = new maplibre.Marker({ color: "#162e43", draggable: true })
      .setLngLat([place[1], place[2]])
      .addTo(instance);
    marker.on("dragend", () => {
      const p = marker.getLngLat();
      choose(["Map point", p.lng, p.lat]);
    });
    return () => {
      marker.remove();
    };
  }, [place]);
  useEffect(() => {
    if (!ready) return;
    const instance = map.current!;
    const field = surface(cells, limit);
    instance.addSource("times", {
      type: "canvas",
      canvas: field.canvas,
      animate: false,
      coordinates: [...corners],
    });
    instance.addLayer(
      {
        id: "gradient",
        source: "times",
        type: "raster",
        paint: { "raster-opacity": 0.47, "raster-fade-duration": 0 },
      },
      "road-names",
    );
    const popup = new maplibre.Popup({
      closeButton: false,
      closeOnClick: false,
      offset: 12,
    });
    function hit(e: maplibre.MapMouseEvent) {
      const cell = field.hit(e.lngLat.lng, e.lngLat.lat);
      return cell && { id: cell[3], s: cell[2] };
    }
    function move(e: maplibre.MapMouseEvent) {
      const cell = hit(e);
      instance.getCanvas().style.cursor = pick
        ? "crosshair"
        : cell
          ? "pointer"
          : "";
      if (!cell || pick) popup.remove();
      else
        popup
          .setLngLat(e.lngLat)
          .setText(mins(cell.s) + " nearby")
          .addTo(instance);
    }
    function click(e: maplibre.MapMouseEvent) {
      if (pick) choose(["Map point", e.lngLat.lng, e.lngLat.lat]);
      else if (hit(e)) inspect(hit(e)!.id);
    }
    instance.on("mousemove", move);
    instance.on("click", click);
    return () => {
      instance.removeLayer("gradient");
      instance.removeSource("times");
      popup.remove();
      instance.off("mousemove", move);
      instance.off("click", click);
    };
  }, [ready, cells, limit, pick]);
  return (
    <>
      <div id="map" />
      <main>
        <header>
          <b>Berlin</b> Travel time
        </header>
        <div className="row">
          <button
            className={reverse ? "on" : ""}
            onClick={() => direction(true)}
          >
            Arrive by
          </button>
          <button
            className={!reverse ? "on" : ""}
            onClick={() => direction(false)}
          >
            Depart at
          </button>
        </div>
        <label>
          {reverse ? "Destination" : "Origin"} · {place[0]}
        </label>
        <div className="row">
          <input
            aria-label="Search"
            placeholder="Search address or station"
            value={q}
            onChange={(e) => query(e.target.value)}
          />
          <button className={pick ? "on" : ""} onClick={() => select(!pick)}>
            {pick ? "Cancel" : "Pick on map"}
          </button>
        </div>
        {results.map((p) => (
          <button className="result" key={p[0]} onClick={() => choose(p)}>
            {p[0]}
          </button>
        ))}
        <div className="row">
          <input
            aria-label="Date"
            type="date"
            value={day}
            onChange={(e) => date(e.target.value)}
          />
          <input
            aria-label="Window centre"
            type="time"
            min="00:15"
            max="23:44"
            value={time}
            onChange={(e) => when(e.target.value)}
          />
        </div>
        <small>
          Mean of{" "}
          {[-15, 0, 15].map((o) => clock((minute + o) * 60)).join(" · ")}{" "}
          CET/CEST
        </small>
        <div className="modes">
          {modes.map((name, i) => (
            <button
              key={name}
              aria-pressed={!!(mask & (1 << i))}
              onClick={() => toggle(mask ^ (1 << i))}
            >
              {name}
            </button>
          ))}
        </div>
        <small>
          {pick
            ? "Click the map to place the pin"
            : status || "Walking included · Click shading for nearby journeys"}
        </small>
      </main>
      <footer>
        <div className="row">
          <b>Mean travel time</b>
          <span>Up to {limit} min</span>
        </div>
        <div
          className="row"
          style={{
            background: `linear-gradient(to right, ${colors.join(",")}) top / 100% 7px no-repeat`,
            paddingTop: 7,
          }}
        >
          {limits.map((l) => (
            <button
              title={"Show up to " + l + " minutes"}
              key={l}
              style={{
                opacity: l > limit ? 0.4 : 1,
              }}
              onClick={() => threshold(l)}
            >
              {l}
            </button>
          ))}
        </div>
      </footer>
      {point !== null && (
        <aside>
          <button style={{ float: "right" }} onClick={() => inspect(null)}>
            Close
          </button>
          <b>Scheduled journeys</b>
          {!samples.length && <p>Loading…</p>}
          {samples.map((s, i) => (
            <details key={s.time} open={i === 1}>
              <summary>
                {reverse ? "By" : "From"} {clock(s.time)} · {mins(s.seconds)}
              </summary>
              {s.legs?.map((leg, j) =>
                "wait" in leg ? (
                  <p key={j}>Wait / schedule slack · {mins(leg.wait)}</p>
                ) : "walk" in leg ? (
                  <p key={j}>Walk / buffer · {mins(leg.walk)}</p>
                ) : (
                  <p key={j}>
                    <b>
                      {leg.line} · {clock(leg.dep)}–{clock(leg.arr)}
                    </b>
                    <br />
                    {leg.start} → {leg.end}
                  </p>
                ),
              )}
            </details>
          ))}
          <small>Includes waiting and schedule slack.</small>
        </aside>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
