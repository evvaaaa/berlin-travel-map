import { MercatorCoordinate } from "maplibre-gl";

export type Cell = [number, number, number, number];
export const limits = [15, 30, 45, 60, 90, 120];
export const colors = [
  "#008980",
  "#52ba85",
  "#e3ce37",
  "#ff8434",
  "#df3866",
  "#8445bd",
];
const rgb = colors.map((hex) =>
  [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)),
);

// Project into the same plane as MapLibre. One pixel is about 55 m in Berlin.
const width = 900,
  height = 800;
const origin = MercatorCoordinate.fromLngLat([13.06, 52.71]);
const scale =
  width / (MercatorCoordinate.fromLngLat([13.8, 52.71]).x - origin.x);
function project(lng: number, lat: number) {
  const p = MercatorCoordinate.fromLngLat([lng, lat]);
  return [(p.x - origin.x) * scale, (p.y - origin.y) * scale];
}
function corner(x: number, y: number) {
  return new MercatorCoordinate(origin.x + x / scale, origin.y + y / scale)
    .toLngLat()
    .toArray();
}
export const corners = [
  corner(0, 0),
  corner(width, 0),
  corner(width, height),
  corner(0, height),
] as const;

export function surface(cells: Cell[], limit: number) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d")!;
  const pixels = ctx.createImageData(width, height);
  const weights = new Float32Array(width * height);
  const sums = new Float32Array(width * height);
  const distances = new Float32Array(width * height).fill(Infinity);
  const nearest = new Int32Array(width * height).fill(-1);

  // Normalize the kernel so denser street coverage doesn't change the colour.
  cells.forEach(([lng, lat, seconds], index) => {
    const [cx, cy] = project(lng, lat);
    for (
      let y = Math.max(0, Math.floor(cy) - 20);
      y <= Math.min(height - 1, cy + 20);
      y++
    ) {
      for (
        let x = Math.max(0, Math.floor(cx) - 20);
        x <= Math.min(width - 1, cx + 20);
        x++
      ) {
        const d2 = (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2;
        const i = y * width + x;
        const weight = Math.exp(-d2 / 85);
        sums[i] += weight * seconds;
        weights[i] += weight;
        if (d2 < distances[i]) {
          distances[i] = d2;
          nearest[i] = index;
        }
      }
    }
  });
  for (let i = 0; i < nearest.length; i++) {
    const sample = cells[nearest[i]];
    if (!sample || sample[2] > limit * 60 || distances[i] >= 144) continue;
    const minutes = sums[i] / weights[i] / 60;
    let hi = 1;
    while (hi < limits.length - 1 && minutes > limits[hi]) hi++;
    const t = Math.max(
      0,
      (minutes - limits[hi - 1]) / (limits[hi] - limits[hi - 1]),
    );
    for (let c = 0; c < 3; c++)
      pixels.data[4 * i + c] = rgb[hi - 1][c] * (1 - t) + rgb[hi][c] * t;
    pixels.data[4 * i + 3] =
      255 * Math.min(1, (12 - Math.sqrt(distances[i])) / 5);
  }
  ctx.putImageData(pixels, 0, 0);
  return {
    canvas,
    hit(lng: number, lat: number) {
      const [x, y] = project(lng, lat);
      if (x < 0 || x >= width || y < 0 || y >= height) return;
      const i = Math.floor(y) * width + Math.floor(x);
      if (pixels.data[i * 4 + 3]) return cells[nearest[i]];
    },
  };
}
