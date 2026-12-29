import { ART } from "./art.js";
import { person } from "./customers.js";
import { all, count, find, offer, page, pct, rupees, signed, small, whole } from "./core.js";

/* What to ask, with the range most real customers fall in and the largest value that can be typed. */
const ASK = [["days_since_visit", "Days since last visit", 0, 30, 1, 120], ["visits", "Visits in the last four months", 1, 90, 1, 300], ["visits_30d", "Visits in the last 30 days", 0, 30, 1, 150], ["spend_per_visit", "Spend per visit (roubles)", 0, 2000, 10, 20000],
  ["spend_30d", "Spent in the last 30 days (roubles)", 0, 14000, 50, 200000], ["points_spent", "Loyalty points used", 0, 600, 5, 50000], ["stores", "Different stores visited", 1, 10, 1, 50], ["age", "Age", 14, 90, 1, 100], ["card_age_days", "Days since they got the card", 0, 710, 5, 5000]];
let shopper = { days_since_visit: 9, visits: 9, visits_30d: 2, spend_per_visit: 420, spend_30d: 840, points_spent: 30, stores: 2, age: 38, card_age_days: 400, gender: "F" }, list = false;

export default async function score(here) {
  page.innerHTML = `<div class="pick ways" role="group" aria-label="What to score"><i></i><button type="button" data-way="one">One customer</button><button type="button" data-way="list">A list of customers</button></div><div id="way"></div>`;
  const show = () => { all("[data-way]").forEach((b) => b.setAttribute("aria-pressed", (b.dataset.way === "list") === list)); return (list ? many : one)(() => here() && list === way, find("#way")); };
  let way = list;
  all("[data-way]").forEach((b) => (b.onclick = () => { list = way = b.dataset.way === "list"; show(); }));
  await show();
}

/* ---------- One customer ---------- */
async function one(here, box) {
  box.innerHTML = `<div class="scoring">
    <form class="card shopper" onsubmit="return false"><h2>Enter their details</h2><p class="soft">Type a number or move a slider. The answer updates as you go.</p>
      ${ASK.map(([k, name, lo, hi, step, most]) => `<div class="field"><div class="row"><label for="${k}">${name}</label><input type="number" id="${k}" min="${Math.min(lo, k === "visits" || k === "stores" ? 1 : lo)}" max="${most}" inputmode="numeric" ${k === "age" ? `placeholder="Not known"` : ""}></div><input type="range" data-for="${k}" min="${lo}" max="${hi}" step="${step}" aria-label="${name}" tabindex="-1"></div>`).join("")}
      <div class="pick small three" role="group" aria-label="Gender"><i></i><button type="button" data-g="F">Woman</button><button type="button" data-g="M">Man</button><button type="button" data-g="">Not known</button></div>
      <button type="button" class="button plain" id="example">Fill in an example shopper</button></form>
    <section class="card live"><h2>What each model says</h2><p class="soft">Points the offer would add to their chance of buying</p><div class="views" id="views"></div><p class="note" id="time"></p></section>
    <section class="card result"><div id="new" aria-live="polite"></div></section></div>
    <p class="foot">The four saved models run each time you change something. The app asks for 10 details and estimates the rest from the 200 most similar customers, so treat the result as a guide.</p>`;
  const show = (typing) => {
    for (const [k] of ASK) {
      const slide = find(`[data-for=${k}]`), typed = find("#" + k);
      slide.value = shopper[k] ?? 45; slide.style.setProperty("--at", `${((slide.value - slide.min) / (slide.max - slide.min)) * 100}%`);
      if (typing !== k) { typed.value = shopper[k] ?? ""; typed.removeAttribute("aria-invalid"); }
    }
    all("[data-g]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.g === (shopper.gender || "")));
  };
  let asked = 0, waiting;
  const run = async () => {
    const me = ++asked;
    let a;
    try {
      const r = await fetch("/api/score", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(shopper) });
      if (!r.ok) throw new Error();
      a = await r.json();
    } catch { if (here() && me === asked) find("#time").textContent = "The models didn't answer. Check that the app is still running in Terminal."; return; }
    if (!here() || me !== asked) return;
    const rows = [...a.views, { name: "Average", points: a.average_view, whole: true }, { name: "Corrected", points: a.uplift * 100, last: true }], views = find("#views");
    if (!views.children.length) views.innerHTML = rows.map((r) => `<div class="view ${r.whole ? "whole" : r.last ? "last" : ""}"><span>${r.name}</span><span class="rail"><s></s></span><b></b></div>`).join("");
    const lo = -2, hi = Math.max(12, ...rows.map((r) => r.points)) * 1.04;
    all(".view", views).forEach((el, i) => { find("s", el).style.left = `${((Math.max(lo, rows[i].points) - lo) / (hi - lo)) * 100}%`; count(find("b", el), rows[i].points, (n) => signed(n)); });
    find("#time").textContent = `Four models answered in ${Math.max(1, Math.round(a.milliseconds))} milliseconds. The average is then corrected, because models tend to understate the largest effects.`;
    person(a, find("#new"));
  };
  const soon = (typing) => { show(typing); clearTimeout(waiting); waiting = setTimeout(run, 60); };
  const set = (k, v, typing) => {
    shopper[k] = v;
    if (k === "visits") shopper.visits_30d = Math.min(shopper.visits_30d, v);
    if (k === "visits_30d") shopper.visits = Math.max(shopper.visits, v);
    soon(typing);
  };
  for (const [k] of ASK) {
    find(`[data-for=${k}]`).oninput = (e) => set(k, +e.target.value);
    const typed = find("#" + k);
    typed.oninput = () => {
      if (k === "age" && typed.value === "") return set(k, null, k);
      const v = Math.round(+typed.value), ok = typed.value !== "" && v >= +typed.min && v <= +typed.max;
      typed.setAttribute("aria-invalid", !ok); if (ok) set(k, v, k);
    };
    typed.onblur = () => show();
  }
  all("[data-g]").forEach((b) => (b.onclick = () => { shopper.gender = b.dataset.g || null; soon(); }));
  find("#example").onclick = async () => { const r = await fetch("/api/example"); if (r.ok && here()) { shopper = await r.json(); soon(); } };
  show(); await run();
}

/* ---------- A list ---------- */
const safe = (t) => t.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
function many(here, box) {
  box.innerHTML = `<div class="listing"><section class="card"><h2>Score your own customers</h2>
      <ol class="todo"><li><span>Download the example file. It has the right headings and three made-up customers.</span><a class="button plain" href="/api/template.csv" download>Download example file</a></li>
        <li><span>Open it in Excel or Google Sheets, replace the rows with your customers, and save it as a CSV file. Age and gender can be left empty.</span></li>
        <li><span>Add the file here, up to 500 customers.</span><label class="drop" id="drop"><input type="file" id="file" accept=".csv,text/csv"><b>Choose a CSV file</b><small>or drop it here</small></label></li></ol>
      <p class="soft small">The file is read by the app on this computer. It isn't sent anywhere or saved. Use codes, not real names.</p></section>
    <section class="card" id="out" aria-live="polite"><div class="empty">${ART.list}<h2>Your results will appear here</h2><p class="soft">Add a file to see who is worth contacting.</p></div></section></div>`;
  const out = find("#out"), drop = find("#drop"), file = find("#file");
  const read = async (f) => {
    if (!f) return;
    out.innerHTML = `<h2>Scoring your customers</h2><p class="soft">This takes a few seconds.</p>`;
    let d;
    try {
      const r = await fetch("/api/score-list", { method: "POST", headers: { "Content-Type": "text/csv" }, body: f });
      d = await r.json(); if (!r.ok) throw new Error(d.detail);
    } catch (e) { if (here()) { out.innerHTML = `<h2>The file couldn't be scored</h2><p></p>`; find("p", out).textContent = e.message === "Failed to fetch" ? "The app has stopped. Run bash start.sh in Terminal, then reload this page." : e.message; } return; } finally { file.value = ""; }
    if (!here()) return;
    const rows = d.customers.map((c) => ({ ...c, net: c.uplift * offer.value - c.with * offer.cashback - offer.message })).sort((a, b) => b.net - a.net), yes = rows.filter((r) => r.net > 0), total = yes.reduce((s, r) => s + r.net, 0);
    const money = (n) => `${n < 0 ? "−" : "+"}${small(Math.abs(n))}`;
    out.innerHTML = `<div class="head"><div><h2>Contact ${whole(yes.length)} of ${whole(rows.length)} customers</h2><p class="soft">${yes.length ? `Expected to earn ${total < 100 ? small(total) : rupees(total)} in all, with ${offer.cashback ? `${small(offer.cashback)} cashback` : "a message only"}` : "Nobody here is expected to bring in more than they cost"}</p></div><button type="button" class="button" id="save">Download results</button></div>
      ${d.problems.length ? `<div class="warn"><b>${d.problems.length} ${d.problems.length === 1 ? "row was" : "rows were"} skipped</b><ul>${d.problems.slice(0, 5).map((p) => `<li>${safe(p)}</li>`).join("")}</ul>${d.problems.length > 5 ? `<p>And ${d.problems.length - 5} more.</p>` : ""}</div>` : ""}
      <div class="scroll"><table><thead><tr><th>Customer</th><th>Without offer</th><th>With offer</th><th>Expected result</th><th>Decision</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${safe(r.name)}</td><td>${pct(r.without)}</td><td>${pct(r.with)}</td><td>${money(r.net)}</td><td><b class="${r.net > 0 ? "pass" : "skip"}">${r.net > 0 ? "Contact" : "Leave out"}</b></td></tr>`).join("")}</tbody></table></div>`;
    find("#save").onclick = () => {
      // A leading = + - or @ would run as a formula in a spreadsheet, so it is made plain text.
      const cell = (t) => `"${(/^[=+\-@\t]/.test(t) ? "'" + t : t).replace(/"/g, '""')}"`;
      const text = "customer,chance_without_offer,chance_with_offer,expected_result,decision\n" + rows.map((r) => [cell(r.name), r.without.toFixed(3), r.with.toFixed(3), r.net.toFixed(2), r.net > 0 ? "contact" : "leave out"].join(",")).join("\n") + "\n";
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" })); a.download = "scored_customers.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
  };
  file.onchange = () => read(file.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); read(e.dataTransfer.files[0]); };
}
