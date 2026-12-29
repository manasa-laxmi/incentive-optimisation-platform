import { C, all, find, get, move, offer, page, pct, query, redraw, sharp, signed, small, whole } from "./core.js";

const KINDS = [["Worth contacting", (w, u) => u >= 0.08 && w < 0.7], ["Would buy anyway", (w, u) => w >= 0.85 && u < 0.03], ["Unlikely either way", (w, u) => w + u <= 0.28 && u < 0.03], ["Anyone", () => true]];

export default async function customers(here) {
  const d = await get("/api/map?" + new URLSearchParams([...query()].filter(([k]) => k !== "budget")));
  if (!here()) return;
  page.innerHTML = `<div class="people"><section class="card map"><h2>The likeliest buyers are rarely the ones to contact</h2><p class="soft">Each dot is a customer. The higher it is, the more the offer changes their chance of buying. Click any dot.</p>
      <div class="dots"><canvas id="map" role="img" aria-label="4,000 customers by their chance of buying without the offer and how much the offer adds"></canvas></div>
      <ul class="key"><li class="k0"><i></i><span>Worth contacting with your current offer</span></li><li class="k2"><i></i><span>Left out</span></li></ul></section>
      <section class="card profile"><div class="kinds" role="group" aria-label="Show a customer from">${KINDS.map((k, i) => `<button type="button" data-n="${i}">${k[0]}</button>`).join("")}</div><div id="person" aria-live="polite"></div></section></div>
    <p class="foot">These are predictions, not facts about one person. Nobody can see the same customer both with and without the offer, so predictions can only be checked for groups. A few customers above +30 are drawn at the top edge.</p>`;
  const canvas = find("#map"), top = 0.3; let W, H, L, x, y, chosen = null, ground, stop = () => {};
  const spot = (id) => { const i = d.id.indexOf(id); return [x(d.without[i]), y(d.uplift[i])]; };
  const size = () => {
    W = canvas.parentElement.clientWidth; H = Math.min(560, Math.max(380, W * 0.8)); L = 50;
    const B = 52, T = 12, R = 14; x = (w) => L + Math.max(0, w) * (W - L - R); y = (u) => T + (1 - (Math.min(top, u) + 0.02) / (top + 0.02)) * (H - T - B);
    ground = document.createElement("canvas"); const g = sharp(ground, W, H), font = getComputedStyle(document.body).fontFamily;
    g.font = `400 13px ${font}`; g.fillStyle = C.soft; g.textAlign = "right";
    for (const u of [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3]) { g.strokeStyle = u ? C.line : "#8f9bbd"; g.beginPath(); g.moveTo(L, y(u)); g.lineTo(W - R, y(u)); g.stroke(); g.fillText(u ? `+${Math.round(u * 100)}` : "0", L - 9, y(u) + 4); }
    for (const w of [0, 0.25, 0.5, 0.75, 1]) { g.textAlign = w === 1 ? "right" : "center"; g.fillText(pct(w), w === 1 ? W - R : x(w), H - 30); }
    g.textAlign = "center"; g.fillText("Chance they buy without the offer", x(0.5), H - 7); g.save(); g.translate(12, y(top / 2)); g.rotate(-Math.PI / 2); g.fillText("Points added by the offer", 0, 0); g.restore();
    for (const on of [0, 1]) { g.fillStyle = on ? C.coral : "#a3b4dc"; g.globalAlpha = 0.6; d.id.forEach((_, i) => { if (d.contact[i] === on) { g.beginPath(); g.arc(x(d.without[i]), y(d.uplift[i]), 2.7, 0, 7); g.fill(); } }); }
  };
  const paint = (px, py) => {
    const g = sharp(canvas, W, H); g.drawImage(ground, 0, 0, W, H);
    g.beginPath(); g.arc(px, py, 15, 0, 7); g.fillStyle = "rgba(47,91,224,.18)"; g.fill();
    g.beginPath(); g.arc(px, py, 7.5, 0, 7); g.fillStyle = C.blue; g.fill(); g.lineWidth = 2.5; g.strokeStyle = "#fff"; g.stroke();
  };
  const open = async (id) => {
    const from = chosen === null ? spot(id) : spot(chosen), to = spot(id); chosen = id; stop();
    stop = move((p) => paint(from[0] + (to[0] - from[0]) * p, from[1] + (to[1] - from[1]) * p), 420);
    const c = await get("/api/customer/" + id); if (here() && chosen === id) person(c);
  };
  const buttons = all(".kinds button"), press = (n) => buttons.forEach((b, i) => b.setAttribute("aria-pressed", i === n));
  const from = (n) => { const ok = d.id.filter((_, i) => KINDS[n][1](d.without[i], d.uplift[i])); press(n); return open(ok[Math.floor(Math.random() * ok.length)]); };
  buttons.forEach((b, i) => (b.onclick = () => from(i)));
  canvas.onclick = (e) => { const r = canvas.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top; let best = 1e9, id; d.id.forEach((n, i) => { const q = (x(d.without[i]) - px) ** 2 + (y(d.uplift[i]) - py) ** 2; if (q < best) [best, id] = [q, n]; }); press(-1); open(id); };
  size(); redraw(() => { size(); paint(...spot(chosen)); });
  await from(0);
}

/* One customer's prediction. Also used for new customers, who come without the last table. */
export function person(c, box = find("#person")) {
  const gain = c.uplift * offer.value, back = c.with * offer.cashback, net = gain - back - offer.message, go = net > 0, money = (n) => `${n < 0 ? "−" : "+"}${small(Math.abs(n))}`;
  const days = (n) => (n < 1 ? "Today" : `${Math.round(n)} day${Math.round(n) === 1 ? "" : "s"} ago`);
  const f = c.facts, t = c.typical, facts = f ? [["Last visit", days(f.days_since_visit), days(t.days_since_visit)], ["Visits in the last 30 days", whole(f.visits_30d), whole(t.visits_30d)], ["Spent in the last 30 days", `${whole(f.spend_30d)} roubles`, `${whole(t.spend_30d)} roubles`], ["Loyalty points used", whole(f.points_spent), whole(t.points_spent)], ["Age", f.age === null ? "Not known" : whole(f.age), whole(t.age)]] : [];
  const why = [...c.why].sort((a, b) => Math.abs(b.points) - Math.abs(a.points)), most = Math.max(4, ...why.map((w) => Math.abs(w.points)));
  const words = c.uplift < 0.0005 ? "The offer isn't expected to help this customer." : `The offer adds about <b>${(c.uplift * 100).toFixed(1)} points</b>. ${c.rank < 0.005 ? "Hardly anyone reacts more." : c.rank > 0.5 ? "Most customers react more than this." : `That is more than ${pct(1 - c.rank)} of customers.`}`;
  if (!box.children.length) box.innerHTML = `<div class="verdict"><h2></h2><b></b></div><div class="meters"><div><span>Without the offer</span><div class="rail"><i class="a"></i></div><b></b></div><div><span>With the offer</span><div class="rail"><i class="o"></i><i class="a"></i></div><b></b></div><p></p></div><div class="sum"></div>
    <div><h3>Why this prediction?</h3><p class="soft">Points each part adds to or takes from the average of <span class="avg"></span>, according to the X-learner, one of the four models</p><div class="push">${why.map(() => `<div><span></span><span class="rail"><i></i><u></u></span><b></b></div>`).join("")}</div></div><div class="facts"></div>`;
  const q = (s) => find(s, box), v = q(".verdict"); box.offsetWidth;
  v.className = `verdict ${go ? "yes" : ""}`; find("h2", v).textContent = go ? "Contact this customer" : "Leave this customer out"; find("b", v).textContent = `${money(net)} expected`;
  const m = all(".meters>div", box); find(".a", m[0]).style.width = pct(c.without, 1); find(".a", m[1]).style.width = pct(Math.min(c.without, c.with), 1); find(".o", m[1]).style.width = pct(c.with, 1);
  find("b", m[0]).textContent = pct(c.without); find("b", m[1]).textContent = pct(c.with); q(".meters p").innerHTML = words;
  q(".sum").innerHTML = `<h3>Is it worth the money?</h3><table><tbody><tr><td>Extra profit: ${(c.uplift * 100).toFixed(1)}% × ${small(offer.value)}</td><td>${money(gain)}</td></tr>${offer.cashback ? `<tr><td>Cashback if they buy: ${pct(c.with)} × ${small(offer.cashback)}</td><td>−${small(back)}</td></tr>` : ""}<tr><td>Message</td><td>−${small(offer.message)}</td></tr><tr class="total"><td>Expected result</td><td>${money(net)}</td></tr></tbody></table>`;
  q(".avg").textContent = `+${c.average.toFixed(1)}`;
  all(".push>div", box).forEach((row, i) => { const w = why[i], s = (Math.abs(w.points) / most) * 50, bar = find("i", row); find("span", row).textContent = w.name; find("b", row).textContent = Math.abs(w.points) < 0.05 ? "0" : signed(w.points); bar.className = w.points < 0 ? "down" : ""; bar.style.width = s + "%"; bar.style.left = (w.points < 0 ? 50 - s : 50) + "%"; });
  q(".facts").innerHTML = !f ? "" : `<h3>About them</h3><table><thead><tr><th></th><th>This customer</th><th>Typical</th></tr></thead><tbody>${facts.map((r) => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join("")}</tbody></table>`;
}
