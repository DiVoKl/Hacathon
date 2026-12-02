// Simple linear projection of the Israel bounding box into a 0-100 square.
export const BOUNDS = { minLng: 34.1, maxLng: 35.8, minLat: 29.3, maxLat: 33.5 };

export function projectPoint(lat, lng) {
  const x = ((lng - BOUNDS.minLng) / (BOUNDS.maxLng - BOUNDS.minLng)) * 100;
  const y = ((BOUNDS.maxLat - lat) / (BOUNDS.maxLat - BOUNDS.minLat)) * 100;
  return { x: Math.max(2, Math.min(98, x)), y: Math.max(2, Math.min(98, y)) };
}

export const ISRAEL_OUTLINE = [
  [33.35, 35.05],
  [33.25, 35.57],
  [32.9, 35.55],
  [32.7, 35.55],
  [32.4, 35.57],
  [31.9, 35.6],
  [31.5, 35.48],
  [31.2, 35.42],
  [30.9, 35.35],
  [29.55, 35.0],
  [29.45, 34.85],
  [30.6, 34.5],
  [31.0, 34.3],
  [31.3, 34.2],
  [31.6, 34.4],
  [32.0, 34.75],
  [32.5, 34.88],
  [33.0, 34.9],
];

export const ISRAEL_PATH = ISRAEL_OUTLINE.map(([lat, lng], i) => {
  const { x, y } = projectPoint(lat, lng);
  return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
}).join(" ") + " Z";

export function distanceKm(a, b) {
  if (a?.lat == null || b?.lat == null) return Infinity;
  const R = 6371;
  const dLat = ((b.lat - a.lat) * Math.PI) / 180;
  const dLng = ((b.lng - a.lng) * Math.PI) / 180;
  const la1 = (a.lat * Math.PI) / 180;
  const la2 = (b.lat * Math.PI) / 180;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}