import type { LayerSpecification, StyleSpecification } from "maplibre-gl";

function line(
  kind: string,
  color: string,
  width: number,
  minzoom: number,
): LayerSpecification {
  return {
    id: kind,
    type: "line",
    source: "berlin",
    minzoom,
    filter: ["==", ["get", "kind"], kind],
    paint: {
      "line-color": color,
      "line-width": [
        "interpolate",
        ["exponential", 1.6],
        ["zoom"],
        9,
        width * 0.25,
        15,
        width * 3,
      ],
    },
  };
}

function labels(
  id: string,
  kinds: string[],
  minzoom: number,
  size: number,
  road = false,
): LayerSpecification {
  return {
    id,
    type: "symbol",
    source: "berlin",
    minzoom,
    filter: [
      "all",
      ["has", "name"],
      ["in", ["get", "kind"], ["literal", kinds]],
    ],
    layout: {
      "symbol-placement": road ? "line" : "point",
      "text-field": ["get", "name"],
      "text-font": ["sans-serif"],
      "text-size": size,
      "text-padding": road ? 5 : 14,
      "text-letter-spacing": 0.045,
    },
    paint: {
      "text-color": road ? "#637075" : "#384c54",
      "text-halo-color": "rgba(255,255,255,0.94)",
      "text-halo-width": 1.6,
    },
  };
}

export const berlinStyle: StyleSpecification = {
  version: 8,
  sources: {
    berlin: {
      type: "geojson",
      data: "/api/basemap",
      maxzoom: 14,
      attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · VBB',
    },
  },
  layers: [
    {
      id: "land",
      type: "background",
      paint: { "background-color": "#f2f1ed" },
    },
    {
      id: "parks",
      type: "fill",
      source: "berlin",
      filter: ["==", ["get", "kind"], "green"],
      paint: { "fill-color": "#dae6d9" },
    },
    {
      id: "water",
      type: "fill",
      source: "berlin",
      filter: ["==", ["get", "kind"], "water"],
      paint: { "fill-color": "#bad9e5" },
    },
    line("river", "#bad9e5", 3, 9),
    line("street", "#ffffff", 1.6, 10),
    line("rail", "#c2c5c3", 1, 9),
    line("major", "#ffffff", 3, 9),
    labels("road-names", ["major", "street"], 13, 11, true),
    labels("quarters", ["quarter", "neighbourhood", "village"], 11.5, 12),
    labels("districts", ["town", "suburb"], 9, 14),
  ],
};
