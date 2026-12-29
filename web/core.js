/* Shared pieces: numbers, the current offer, movement and the small box that follows the pointer. */
export const page = document.querySelector("#page");
export const C = Object.fromEntries(["ink", "soft", "line", "deep", "blue", "sky", "pale", "coral", "idle"].map((n) => [n, getComputedStyle(document.documentElement).getPropertyValue("--" + n).trim()]));
export const find = (q, from = page) => from.querySelector(q);
export const all = (q, from = page) => [...from.querySelectorAll(q)];

export const whole = (n) => Math.round(n).toLocaleString("en-IN");
export const rupees = (n) => `${n < -0.5 ? "−" : ""}₹${whole(Math.abs(n))}`;
export const small = (n) => `₹${n.toFixed(2).replace(/\.00$/, "")}`;
export const pct = (n, d = 0) => `${(n * 100).toFixed(d)}%`;
export const signed = (n, d = 1) => `${n < 0 ? "−" : "+"}${Math.abs(n).toFixed(d)}`;
export const short = (n) => (Math.abs(n) >= 1e5 ? `${n < 0 ? "−" : ""}₹${+(Math.abs(n) / 1e5).toFixed(1)} lakh` : Math.abs(n) >= 1000 ? `${n < 0 ? "−" : ""}₹${+(Math.abs(n) / 1000).toFixed(1)}k` : rupees(n));

/* The offer is kept in the browser, so the app opens where you left it. */
const USUAL = { value: 150, cashback: 10, message: 0.25, budget: null };
export const offer = { ...USUAL };
try {
  const saved = JSON.parse(localStorage.getItem("offer") || "{}");
  for (const k in USUAL) if (Number.isFinite(saved[k]) && saved[k] >= 0) offer[k] = saved[k];
} catch {}
export function keep() { try { localStorage.setItem("offer", JSON.stringify(offer)); } catch {} }
export const query = () => new URLSearchParams({ value: offer.value, cashback: offer.cashback, message: offer.message, ...(offer.budget === null ? {} : { budget: offer.budget }) });

const kept = new Map();
export async function get(path) {
  if (kept.has(path)) return kept.get(path);
  let r;
  try { r = await fetch(path); } catch { throw new Error("The app has stopped. Run bash start.sh in Terminal, then reload this page."); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Something went wrong. Reload the page to try again.");
  const d = await r.json();
  if (kept.size > 60) kept.clear();
  kept.set(path, d);
  return d;
}

const still = matchMedia("(prefers-reduced-motion: reduce)");
/* Calls step(0 to 1) until done. Returns a function that stops it. */
export function move(step, ms = 480) {
  if (still.matches || document.hidden) { step(1); return () => {}; }
  let id; const start = performance.now();
  const turn = (now) => { const p = Math.min(1, Math.max(0, (now - start) / ms)); step(1 - (1 - p) ** 3); if (p < 1) id = requestAnimationFrame(turn); };
  step(0); id = requestAnimationFrame(turn);
  return () => cancelAnimationFrame(id);
}
/* Counts a number up or down to its new value. */
export function count(el, to, write = whole) {
  const from = el.now ?? 0; el.stop?.(); el.now = to;
  el.stop = move((p) => (el.textContent = write(from + (to - from) * p)));
}

const tip = document.querySelector("#tip");
export function say(event, html) {
  tip.innerHTML = html; tip.hidden = false;
  const b = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(innerWidth - b.width - 8, event.clientX + 14)) + "px";
  tip.style.top = Math.max(8, event.clientY - b.height - 12) + "px";
}
export const quiet = () => (tip.hidden = true);
export const hints = (box) => all("[data-tip]", box).forEach((b) => { b.onpointermove = (e) => say(e, b.dataset.tip); b.onpointerleave = quiet; });

/* Charts are drawn at their real size, so they are drawn again when the window changes. */
const charts = new Set();
export const redraw = (f) => charts.add(f);
export const forget = () => charts.clear();
let last = innerWidth, waiting;
addEventListener("resize", () => { if (innerWidth === last) return; last = innerWidth; clearTimeout(waiting); waiting = setTimeout(() => charts.forEach((f) => f()), 120); });
export const sharp = (canvas, w, h) => {
  const d = Math.min(devicePixelRatio || 1, 2);
  canvas.width = w * d; canvas.height = h * d; canvas.style.height = h + "px";
  const g = canvas.getContext("2d"); g.scale(d, d); return g;
};
