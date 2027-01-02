// Photos side by side without cutting anything off: every photo keeps its own
// shape, and the way they are put together follows from those shapes. Nobody
// loses a head this way, whoever stands at the edge.

const photoRatio = (f) => (f.width > 0 && f.height > 0 ? f.width / f.height : 4 / 3);

const COLLAGE_GAP = 1.1; // in hundredths of the width

// A tree of photos: a number is one of them, {h: […]} stand beside each other,
// {v: […]} above each other. Its height for a width w is a·w + b.
function collageLine(node, ratios) {
  if (typeof node === "number") return [1 / ratios[node], 0];
  const parts = (node.h || node.v).map((x) => collageLine(x, ratios));
  const gaps = COLLAGE_GAP * (parts.length - 1);
  if (node.v) return [parts.reduce((n, [a]) => n + a, 0), parts.reduce((n, [, b]) => n + b, gaps)];
  const all = parts.reduce((n, [a]) => n + 1 / a, 0);
  return [1 / all, (parts.reduce((n, [a, b]) => n + b / a, 0) - gaps) / all];
}

function collagePlaces(node, ratios, x, y, w, out) {
  const [a, b] = collageLine(node, ratios);
  const h = a * w + b;
  if (typeof node === "number") out[node] = { x, y, w, h };
  else if (node.v) for (const part of node.v) y += collagePlaces(part, ratios, x, y, w, out) + COLLAGE_GAP;
  else for (const part of node.h) {
    const [pa, pb] = collageLine(part, ratios);
    const pw = (h - pb) / pa;
    collagePlaces(part, ratios, x, y, pw, out);
    x += pw + COLLAGE_GAP;
  }
  return h;
}

// Every way to put n photos into lines, in their order.
function collageLines(n) {
  const out = [];
  for (let cuts = 0; cuts < 2 ** (n - 1); cuts++) {
    const lines = [[0]];
    for (let i = 1; i < n; i++) cuts & (1 << (i - 1)) ? lines.push([i]) : lines.at(-1).push(i);
    out.push({ v: lines.map((l) => ({ h: l })) });
  }
  return out;
}

// The arrangement that comes closest to the wanted shape (width / height) and
// has no photo much smaller than the others. Up to five photos; the places are
// in hundredths of the width and of the height.
function collage(files, wanted = 1.4) {
  const ratios = files.map(photoRatio);
  const n = ratios.length;
  const ways = collageLines(n);
  const ids = [...Array(n).keys()];
  if (n > 2) ways.push({ h: [0, { v: ids.slice(1) }] }, { h: [{ v: ids.slice(0, -1) }, n - 1] });
  if (n > 3) ways.push({ v: [0, { h: ids.slice(1) }] }, { h: [{ v: [0, 1] }, { v: ids.slice(2) }] });
  let best = null;
  for (const way of ways) {
    const places = [];
    const h = collagePlaces(way, ratios, 0, 0, 100, places);
    if (places.some((p) => p.w <= 4 || p.h <= 4)) continue;
    const areas = places.map((p) => p.w * p.h);
    const score = Math.abs(Math.log(100 / h / wanted)) + 0.3 * Math.log(Math.max(...areas) / Math.min(...areas)) + (Math.min(...places.map((p) => p.w)) < 18 ? 0.6 : 0);
    if (!best || score < best.score) best = { score, h, places };
  }
  if (!best) { // shapes as no camera makes them: one above the other
    best = { places: [] };
    best.h = collagePlaces({ v: ids }, ratios, 0, 0, 100, best.places);
  }
  return { ratio: 100 / best.h, places: best.places.map((p) => ({ x: p.x, y: (p.y / best.h) * 100, w: p.w, h: (p.h / best.h) * 100 })) };
}

const collageSpot = (p) => `left:${p.x.toFixed(3)}%;top:${p.y.toFixed(3)}%;width:${p.w.toFixed(3)}%;height:${p.h.toFixed(3)}%`;

// 7 photos: 4 and 3, never one left over.
function collageChunks(list) {
  const out = [];
  for (let rest = list; rest.length; ) {
    const n = rest.length <= 5 ? rest.length : rest.length === 6 ? 3 : 4;
    out.push(rest.slice(0, n));
    rest = rest.slice(n);
  }
  return out;
}
