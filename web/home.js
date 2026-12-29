import { ART } from "./art.js";
import { bars, crowd, groups, lines } from "./charts.js";
import { C, all, count, find, get, offer, page, pct, query, rupees, short, whole } from "./core.js";

const VISITS = ["1 to 7 visits", "8 to 12", "13 to 19", "20 to 30", "31 or more"];
const TABS = {
  profit: { name: "Profit", colour: "blue", write: short, tell: rupees, label: "Profit by share of customers contacted" },
  extra: { name: "Extra purchases", colour: "coral", write: whole, tell: whole, label: "Extra purchases by share of customers contacted" },
  cost: { name: "Cost", colour: "deep", write: short, tell: rupees, label: "Cost by share of customers contacted" },
};
let tab = "profit";

export default async function home(here) {
  const [d, e] = await Promise.all([get("/api/plan?" + query()), get("/api/evidence")]);
  if (!here()) return;
  const ours = d.options[0].profit, everyone = d.options[3].profit, value = { profit: ours.value, extra: d.extra.value, cost: d.cost }, share = d.contacted / d.customers;
  const passed = Object.values(e.final.answers).filter((a) => a[1] > 0).length, buyers = d.anyway + groups(d)[0][1], back = d.cost ? (ours.value + d.cost) / d.cost : 0;
  const under = { profit: d.contacted ? `Likely ${rupees(ours.low)} to ${rupees(ours.high)}` : "Nobody is worth contacting", extra: `Likely ${whole(d.extra.low)} to ${whole(d.extra.high)}`, cost: d.contacted ? `${rupees(d.cost / d.contacted)} per customer contacted` : "Nothing to spend" };
  page.innerHTML = `<div class="grid">
    <section class="card main"><div class="tabs" role="tablist" aria-label="Chart">${Object.entries(TABS).map(([k, t]) => `<button role="tab" data-tab="${k}"><span>${t.name}</span><b>0</b><small>${under[k]}</small></button>`).join("")}</div>
      <div class="chart" id="chart"></div></section>
    <section class="card who"><h2>Who to contact</h2><p class="big"><b id="who">0</b><span>of ${whole(d.customers)} customers</span></p><div class="dots"><canvas id="dots" role="img"></canvas></div>
      <ul class="key">${groups(d).map(([name, n], i) => `<li class="k${i}"><i></i><span>${name}</span><b>${whole(n)}</b></li>`).join("")}</ul><a class="button light" href="#plan">Change the offer</a></section>
    <section class="notes" aria-label="What stands out">
      <div><p>${buyers ? `<b>${pct(d.anyway / buyers)} of the buyers you contact would have bought anyway.</b> ${offer.cashback ? "Their cashback is money spent without changing anything." : "With no cashback to pay, that costs you very little."}` : `<b>This offer costs more than it brings in.</b> Try a lower cashback.`}</p></div>
      <div><p>${everyone.value > ours.value ? `<b>Contacting everyone would earn ${rupees(everyone.value)}.</b> When an offer is this cheap, choosing customers adds little.` : `<b>Contacting everyone would ${everyone.value < 0 ? "lose" : "earn only"} ${rupees(Math.abs(everyone.value))}.</b> Most people wouldn't change what they do.`}</p></div>
      <div><p>${back ? `<b>Every ₹1 spent brings back about ₹${back.toFixed(2)}.</b> That is extra profit, before taking off the cost.` : `<b>Nothing is spent.</b> The plan says not to send this offer.`}</p></div>
    </section>
    <section class="card visits"><h2>Occasional shoppers react most</h2><p class="soft">Extra buyers per 100 contacted, by visits in the last four months</p><div class="bars" id="visits"></div></section>
    <section class="card trust"><div class="pic">${ART.lock}</div><h2>${passed} of ${Object.keys(e.final.answers).length} final checks passed</h2><p>The model was tested once on ${whole(e.final.customers)} customers it had never seen. The questions were written down first.</p><p class="soft">Extra purchases per 1,000 when contacting 20%</p><div class="bars" id="unseen"></div><a class="link" href="#models">See the model results</a></section>
  </div>`;

  const settings = (k) => ({ height: () => (innerWidth > 1240 ? 425 : 290), series: [{ name: TABS[k].name, values: d.curve.map((p) => p[k]), colour: C[TABS[k].colour], area: true, wide: 2.6 }], stop: share, stopWords: d.contacted ? `Our plan stops at ${pct(share)}` : "Our plan contacts nobody", write: TABS[k].write, tell: TABS[k].tell, label: TABS[k].label });
  const draw = lines(find("#chart"), settings(tab)), buttons = all("[data-tab]");
  const choose = (k) => { tab = k; buttons.forEach((b) => { b.setAttribute("aria-selected", b.dataset.tab === k); b.tabIndex = b.dataset.tab === k ? 0 : -1; }); };
  buttons.forEach((b, i) => {
    count(find("b", b), value[b.dataset.tab], b.dataset.tab === "extra" ? whole : rupees);
    b.onclick = () => { choose(b.dataset.tab); draw(settings(tab)); };
    b.onkeydown = (ev) => { const n = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (n) { const next = buttons[(i + n + buttons.length) % buttons.length]; next.focus(); next.click(); } };
  });
  choose(tab);
  count(find("#who"), d.contacted); document.querySelector("#download").setAttribute("aria-disabled", d.contacted === 0);
  find("#dots").setAttribute("aria-label", groups(d).map((g) => `${g[0]}: ${whole(g[1])}`).join(". "));
  crowd(find("#dots"), [C.coral, "#a9c1ff", "#5f79d8", "#2c3f96"], { dots: 500, wide: 25, narrow: 25 })(groups(d).map((g) => g[1] / d.customers));
  const t = e.final.top_20;
  bars(find("#unseen"), [["Our model", t.ours, C.coral], ["Random", t.random, C.idle], ["Likely buyers", t.likely_buyers, C.blue]].map(([name, value, colour]) => ({ name, value, colour, text: value.toFixed(1) })));
  bars(find("#visits"), e.visits.map((v, i) => ({ name: VISITS[i], value: v.effect * 100, most: 5, text: (v.effect * 100).toFixed(1), colour: C.coral, tip: `${pct(v.bought_if_not)} of them buy without the offer` })));
}
