import { crowd, groups, lines, planBars } from "./charts.js";
import { C, all, count, find, get, keep, offer, page, pct, query, rupees, short, small, whole } from "./core.js";

export default async function plan(here) {
  page.innerHTML = `<div class="studio">
    <form class="card controls" onsubmit="return false">
      <div class="pick" role="group" aria-label="Kind of offer"><i></i><button type="button" data-kind="message">Message only</button><button type="button" data-kind="cashback">Cashback</button></div>
      <div class="field" id="f-cashback"><div class="row"><label for="cashback">Cashback per buyer</label><output id="o-cashback"></output></div><input type="range" id="cashback" min="1" max="50"><p class="soft">Paid to every contacted customer who buys, even if they would have bought anyway.</p></div>
      <div class="field"><div class="row"><label for="value">Profit from an extra purchase</label><output id="o-value"></output></div><input type="range" id="value" min="25" max="400" step="5"></div>
      <div class="field"><div class="row"><label for="message">Cost of one message</label><output id="o-message"></output></div><input type="range" id="message" min="0" max="3" step="0.05"></div>
      <div class="field budget"><label class="switch"><span>Set a budget</span><input type="checkbox" role="switch" id="capped"><i></i></label><div id="f-budget" hidden><div class="row"><label for="budget">Most you will spend</label><output id="o-budget"></output></div><input type="range" id="budget" min="0" max="100"></div></div>
    </form>
    <div class="grid">
      <section class="card answer"><div aria-live="polite"><h2 id="headline">Working it out</h2><p id="explain"></p></div>
        <div class="dots"><canvas id="crowd" role="img"></canvas></div><ul class="key" id="key">${["Buy because of the offer", "Would buy anyway", "Contacted, still don't buy", "Not contacted"].map((n, i) => `<li class="k${i}"><i></i><b>0</b><span>${n}</span></li>`).join("")}</ul><p class="soft small">Each dot stands for 40 customers.</p></section>
      <section class="card half"><h2>Would another plan earn more?</h2><p class="soft">Profit measured on customers the model never saw</p><div class="bars" id="bars"></div></section>
      <section class="card half"><h2>When should you stop?</h2><p class="soft">Profit as you contact more people, best first</p><div id="curve"></div></section>
      <p class="foot">The list is 40,008 real shoppers from a grocery chain. Their purchases are real, from an experiment that sent a text message to half of them at random. The rupee amounts are yours to choose, and cashback is assumed to work as well as that message did.</p>
    </div></div>`;
  let shown = null, asked = 0, curve = null, last = offer.cashback || 10;
  const dots = crowd(find("#crowd"), [C.coral, C.blue, "#b4c3e8", "#e6ebf7"]), numbers = all("#key b");

  const fill = (el) => el.style.setProperty("--at", `${((el.value - el.min) / (el.max - el.min)) * 100}%`);
  function settings(sliding) {
    find("#value").value = offer.value; find("#message").value = offer.message; if (offer.cashback) find("#cashback").value = offer.cashback;
    for (const k of ["value", "message", "cashback"]) find("#o-" + k).textContent = small(offer[k]);
    find("#f-cashback").classList.toggle("shut", !offer.cashback); find("#cashback").disabled = !offer.cashback;
    all("[data-kind]").forEach((b) => b.setAttribute("aria-pressed", (b.dataset.kind === "cashback") === offer.cashback > 0));
    find("#capped").checked = offer.budget !== null; find("#f-budget").hidden = offer.budget === null;
    if (offer.budget !== null) { find("#o-budget").textContent = rupees(offer.budget); if (!sliding) find("#budget").value = shown?.most_useful_budget ? (offer.budget / shown.most_useful_budget) * 100 : 50; }
    all("input[type=range]").forEach(fill);
  }
  async function refresh(sliding = false) {
    settings(sliding); keep(); document.dispatchEvent(new Event("offer"));
    const me = ++asked;
    let d;
    try { d = await get("/api/plan?" + query()); } catch (e) { if (here() && me === asked) find("#headline").textContent = e.message; return; }
    if (me !== asked || !here()) return;
    shown = d; settings(sliding);
    const ours = d.options[0].profit, everyone = d.options[3].profit, share = d.contacted / d.customers, money = (n) => `<b>${rupees(Math.abs(n))}</b>`;
    find("#headline").textContent = d.contacted === 0 ? "Don't send this offer" : share > 0.97 ? "Send it to almost everyone" : `Contact ${whole(d.contacted)} of ${whole(d.customers)} customers`;
    find("#explain").innerHTML = d.contacted === 0 ? "Nobody on the list is expected to bring in more than they cost. Lower the cashback, or check what an extra purchase is worth."
      : `It costs about ${rupees(d.cost)} and ${ours.value < 0 ? "loses" : "earns"} about ${money(ours.value)} (likely between ${rupees(ours.low)} and ${rupees(ours.high)}). Contacting everyone would ${everyone.value < 0 ? "lose" : "earn"} ${money(everyone.value)}.`;
    const g = groups(d);
    g.forEach((x, i) => count(numbers[i], x[1])); dots(g.map((x) => x[1] / d.customers));
    find("#crowd").setAttribute("aria-label", g.map((x) => `${x[0]}: ${whole(x[1])}`).join(". "));
    planBars(find("#bars"), d);
    const o = { height: 262, series: [{ name: "Profit", values: d.curve.map((p) => p.profit), colour: C.blue, area: true, wide: 2.6 }], stop: share, stopWords: d.contacted ? `Our plan stops at ${pct(share)}` : "Our plan contacts nobody", write: short, tell: rupees, label: `Measured profit by share of customers contacted. The plan stops at ${pct(share)}.` };
    curve ? curve(o) : (curve = lines(find("#curve"), o));
    const link = document.querySelector("#download"); link.setAttribute("aria-disabled", d.contacted === 0);
  }
  all("[data-kind]").forEach((b) => (b.onclick = () => { if (offer.cashback) last = offer.cashback; offer.cashback = b.dataset.kind === "cashback" ? last : 0; refresh(); }));
  for (const k of ["cashback", "value", "message"]) find("#" + k).oninput = (e) => { offer[k] = +e.target.value; refresh(); };
  find("#capped").oninput = (e) => { offer.budget = e.target.checked ? Math.round((shown?.most_useful_budget || 10000) / 2) : null; refresh(); };
  find("#budget").oninput = (e) => { offer.budget = Math.round((e.target.value / 100) * (shown?.most_useful_budget || 0)); refresh(true); };
  await refresh();
}
