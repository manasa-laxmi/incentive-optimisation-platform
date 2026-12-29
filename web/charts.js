import { C, all, hints, move, pct, quiet, redraw, rupees, say, sharp, whole } from "./core.js";

function ticks(lo, hi, n = 4) {
  const raw = (hi - lo) / n || 1, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].find((m) => m * p >= raw) * p, out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-6; v += step) out.push(Math.abs(v) < step * 1e-6 ? 0 : v);
  return out;
}

/* Lines over the share of customers contacted. Calling the returned function with new settings moves the lines to their new place. */
export function lines(box, first) {
  let now, shown, stop = () => {};
  const paint = (o, values, lo, hi, mark) => {
    const W = Math.max(260, box.clientWidth), H = (typeof o.height === "function" ? o.height() : o.height) || 280, L = o.left || 58, R = o.right || 14, T = 26, B = 44, n = values[0].length - 1;
    const pad = (hi - lo) * 0.07, x = (s) => L + s * (W - L - R), y = (v) => T + ((hi + pad - v) / (hi - lo + (lo < 0 ? 2 : 1) * pad)) * (H - T - B);
    const path = (v) => v.map((q, i) => `${i ? "L" : "M"}${x(i / n).toFixed(1)} ${y(q).toFixed(1)}`).join("");
    const right = mark > 0.6;
    box.querySelector(".plot").innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${o.label}">
      ${ticks(lo, hi).map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? C.line : "#8f9bbd"}"/><text x="${L - 9}" y="${y(v) + 4}" text-anchor="end">${o.write(v)}</text>`).join("")}
      ${[0, 0.25, 0.5, 0.75, 1].map((s) => `<text x="${x(s)}" y="${H - 23}" text-anchor="${s === 1 ? "end" : "middle"}">${pct(s)}</text>`).join("")}<text x="${x(0.5)}" y="${H - 4}" text-anchor="middle">${o.under || "Share of customers contacted"}</text>
      ${o.series.map((s, i) => (s.area ? `<path d="${values[i].slice(0, Math.round((mark ?? 1) * n) + 1).map((q, k) => `${k ? "L" : "M"}${x(k / n)} ${y(q)}`).join("")}L${x(Math.round((mark ?? 1) * n) / n)} ${y(0)}L${x(0)} ${y(0)}Z" fill="${s.colour}" opacity=".12"/>` : "")).join("")}
      ${o.series.map((s, i) => `<path d="${path(values[i])}" fill="none" stroke="${s.colour}" stroke-width="${s.wide || 2.2}" stroke-dasharray="${s.dash || ""}" stroke-linejoin="round" stroke-linecap="round"/>`).join("")}
      ${o.series.map((s, i) => { if (!s.name || !s.at) return ""; const [at, dx, dy, side] = s.at, k = Math.round(at * n); return `<text class="strong" paint-order="stroke" stroke="#fff" stroke-width="4" x="${x(at) + dx}" y="${y(values[i][k]) + dy}" text-anchor="${side}">${s.name}</text>`; }).join("")}
      ${mark === undefined ? "" : `<line x1="${x(mark)}" x2="${x(mark)}" y1="${T - 6}" y2="${H - B}" stroke="${C.ink}" stroke-dasharray="3 4"/><circle cx="${x(mark)}" cy="${y(values[0][Math.min(n, Math.round(mark * n))])}" r="5.5" fill="${o.series[0].colour}" stroke="#fff" stroke-width="2.5"/>${o.stopWords ? `<text class="strong" x="${x(mark) + (right ? -8 : 8)}" y="${T - 9}" text-anchor="${right ? "end" : "start"}">${o.stopWords}</text>` : ""}`}
      <line class="hover" y1="${T}" y2="${H - B}" stroke="${C.ink}" opacity="0"/></svg>`;
    shown = { values, lo, hi, mark }; now = { ...o, W, L, R, n, x };
  };
  const range = (o) => { const v = o.series.flatMap((s) => s.values); return [Math.min(0, ...v), Math.max(o.most || 0, ...v) || 1]; };
  const update = (o, moving = true) => {
    stop(); const values = o.series.map((s) => s.values), [lo, hi] = range(o), a = shown;
    const same = a && a.values.length === values.length && a.values[0].length === values[0].length;
    const from = same ? a : { values: values.map((v) => v.map(() => 0)), lo, hi, mark: o.stop };
    const mix = (p, q, e) => p + (q - p) * e;
    stop = moving ? move((e) => paint(o, values.map((v, i) => v.map((q, k) => mix(from.values[i][k], q, e))), mix(from.lo, lo, e), mix(from.hi, hi, e), o.stop === undefined ? undefined : mix(from.mark ?? o.stop, o.stop, e))) : (paint(o, values, lo, hi, o.stop), () => {});
  };
  box.innerHTML = `<div class="plot"></div>`;
  box.onpointermove = (e) => {
    const r = box.getBoundingClientRect(), i = Math.max(0, Math.min(now.n, Math.round(((e.clientX - r.left - now.L) / (now.W - now.L - now.R)) * now.n))), l = box.querySelector(".hover");
    l.setAttribute("x1", now.x(i / now.n)); l.setAttribute("x2", now.x(i / now.n)); l.setAttribute("opacity", ".35");
    say(e, `<b>${now.moment || "Contact"} ${pct(i / now.n)}</b>` + now.series.filter((s) => s.name).map((s) => `<br><i style="background:${s.colour}"></i>${s.name}: ${(now.tell || now.write)(s.values[i])}`).join(""));
  };
  box.onpointerleave = () => { box.querySelector(".hover")?.setAttribute("opacity", "0"); quiet(); };
  let latest = first; update(first); redraw(() => update(latest, false));
  const again = (o) => { latest = o; update(o); };
  again.at = (stop) => { latest = { ...latest, stop }; update(latest, false); };        // moves only the marker
  return again;
}

/* Rows with a bar each. Drawn once, then only moved. */
export function bars(box, rows) {
  if (box.children.length !== rows.length) {
    box.innerHTML = rows.map(() => `<div class="bar"><span></span><b></b><div class="track"><i></i><u></u></div></div>`).join("");
    box.offsetWidth;
  }
  const lo = Math.min(0, ...rows.map((r) => r.value)), hi = Math.max(0, ...rows.map((r) => r.most ?? r.value)), at = (v) => ((v - lo) / (hi - lo || 1)) * 100;
  all(".bar", box).forEach((el, i) => {
    const r = rows[i], fill = el.querySelector("i"), zero = el.querySelector("u");
    el.classList.toggle("first", !!r.strong); el.querySelector("span").textContent = r.name; el.querySelector("b").textContent = r.text;
    requestAnimationFrame(() => { fill.style.left = at(Math.min(0, r.value)) + "%"; fill.style.width = Math.max(0.5, Math.abs(at(r.value) - at(0))) + "%"; zero.style.left = at(0) + "%"; });
    fill.style.background = r.colour; fill.className = r.value < 0 ? "below" : ""; zero.hidden = lo === 0;
    if (r.tip) el.dataset.tip = r.tip;
  });
  hints(box);
}
export const planBars = (box, d) => bars(box, d.options.map((o, i) => ({ name: ["Our plan", "Same number, at random", "Same number, likeliest buyers", "Contact everyone"][i], value: o.profit.value, text: rupees(o.profit.value), colour: i ? C.idle : C.blue, strong: !i,
  tip: `<b>${o.name}</b><br>Contacts ${whole(o.contacted)}<br>Extra purchases ${whole(o.extra)}<br>Likely ${rupees(o.profit.low)} to ${rupees(o.profit.high)}` })));

/* Dots that stand for customers. Contacted ones gather on the left in their groups. */
export function crowd(canvas, colours, { dots = 1000, wide = 50, narrow = 40 } = {}) {
  let was = null, last = null, stop = () => {};
  const rgb = colours.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
  const draw = (shares, moving = true) => {
    stop(); last = shares;
    const W = canvas.parentElement.clientWidth, cols = W < 520 ? narrow : wide, rows = dots / cols, step = W / cols, H = Math.round(rows * step);
    const n = shares.map((s) => Math.round(s * dots)); n[3] = dots - n[0] - n[1] - n[2];
    if (shares[0] > 0 && !n[0]) { n[0] = 1; n[3]--; }
    const kind = n.flatMap((v, k) => Array(Math.max(0, v)).fill(k)).slice(0, dots), from = was || kind.map(() => 3), g = sharp(canvas, W, H);
    const paint = (e) => {
      g.clearRect(0, 0, W, H);
      for (let i = 0; i < dots; i++) {
        const c = Math.floor(i / rows), a = rgb[from[i]], b = rgb[kind[i]], late = Math.max(0, Math.min(1, e * 1.7 - (c / cols) * 0.7)), size = step * (kind[i] === 3 ? 0.3 - 0.06 * late : 0.24 + 0.1 * late);
        g.beginPath(); g.arc((c + 0.5) * step, ((i % rows) + 0.5) * step, size, 0, 7); g.fillStyle = `rgb(${a.map((v, j) => Math.round(v + (b[j] - v) * late))})`; g.fill();
      }
    };
    stop = moving ? move(paint, 620) : (paint(1), () => {}); was = kind;
  };
  redraw(() => last && draw(last, false));
  return draw;
}
export const groups = (d) => {
  const extra = Math.max(0, Math.min(d.extra.value, d.contacted - d.anyway));
  return [["Buy because of the offer", extra], ["Would buy anyway", d.anyway], ["Contacted, still don't buy", d.contacted - d.anyway - extra], ["Not contacted", d.customers - d.contacted]];
};

/* Ten groups of customers: what the models predicted against what was measured. */
export function check(box, tenths) {
  const draw = (e = 1) => {
    const W = Math.max(260, box.clientWidth), H = 280, L = 44, R = 8, T = 14, B = 44, hi = Math.ceil(Math.max(...tenths.map((t) => t.measured + t.error)) / 5) * 5, lo = Math.min(0, Math.floor(Math.min(...tenths.map((t) => t.measured - t.error)) / 5) * 5), step = (W - L - R) / 10, y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B), w = Math.min(34, step * 0.56);
    box.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Predicted and measured extra buyers in ten groups of customers">
      ${ticks(lo, hi, 4).map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="${v ? C.line : "#8f9bbd"}"/><text x="${L - 9}" y="${y(v) + 4}" text-anchor="end">${v < 0 ? "−" : ""}${Math.abs(v)}</text>`).join("")}
      ${tenths.map((t, i) => { const x = L + (i + 0.5) * step, m = t.measured * e, a = y(Math.max(0, m)), b = y(Math.min(0, m)); return `<g data-tip="<b>${i ? `Group ${i + 1} of 10` : "Reacts most"}</b><br>Predicted ${t.predicted.toFixed(1)} per 100<br>Measured ${t.measured.toFixed(1)} (${(t.measured - t.error).toFixed(1)} to ${(t.measured + t.error).toFixed(1)})"><rect x="${x - step / 2}" y="${T}" width="${step}" height="${H - T - B}" fill="transparent"/><rect x="${x - w / 2}" y="${a}" width="${w}" height="${Math.max(1, b - a)}" rx="3" fill="${C.pale}"/>
        <line x1="${x}" x2="${x}" y1="${y(t.measured + t.error)}" y2="${y(t.measured - t.error)}" stroke="${C.blue}" stroke-width="1.6" opacity="${e}"/><circle cx="${x}" cy="${y(t.predicted * e)}" r="5" fill="${C.coral}" stroke="#fff" stroke-width="2"/></g>`; }).join("")}
      <text x="${L}" y="${H - 14}">Expected to react most</text><text x="${W - R}" y="${H - 14}" text-anchor="end">Least</text></svg>`;
    if (e === 1) hints(box);
  };
  move(draw); redraw(() => draw());
}
